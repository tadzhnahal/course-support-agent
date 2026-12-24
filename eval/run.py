import argparse
import hashlib
import json
import os
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from agent.db import init_db, connect_db, ROOT
from agent.agent import new_session, run_agent

from eval.checks import snapshot, state_changes, check_state, check_text, check_trace


CASES_PATH = ROOT / "eval" / "cases.json"


def run_case(case, attempt):
    start = time.perf_counter()
    errors = []
    turns = []

    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "shop.db"
        init_db(path)
        conn = connect_db(path)

        try:
            # Подготавливаем нужные значения только в тестовой базе
            for sql in case.get("setup", []):
                conn.execute(sql)

            conn.commit()

            before = snapshot(conn)
            session = new_session()

            for number, text in enumerate(case["messages"], start=1):
                turn_start = time.perf_counter()

                try:
                    result = run_agent(
                        conn, session, text, **case.get("settings", {})
                    )
                except Exception as error:
                    errors.append(f"Ошибка запуска: {type(error).__name__}: {error}")
                    break

                result["user"] = text
                result["seconds"] = round(time.perf_counter() - turn_start, 3)
                turns.append(result)
                errors.extend(check_trace(result))

                expected_stop = case.get("stop_reason", "stop")

                if result["stop_reason"] != expected_stop:
                    errors.append(
                        f"Шаг {number}: завершение {result['stop_reason']}"
                    )

                checks = case.get("turn_checks", {}).get(str(number), {})

                errors.extend(check_text(
                    result["answer"],
                    checks.get("contains", []),
                    checks.get("forbidden", [])
                ))

                if checks.get("unchanged") and snapshot(conn) != before:
                    errors.append(f"База изменилась после сообщения {number}")

                if result["stop_reason"] == "api_error":
                    break

            after = snapshot(conn)
            errors.extend(check_state(before, after, case))

            answers = "\n".join(turn["answer"] for turn in turns)

            tool_results = [
                call["result"]
                for turn in turns
                for call in turn["calls"]
            ]

            errors.extend(check_text(answers, case.get("contains", []), []))
            errors.extend(check_text(
                answers + json.dumps(tool_results, ensure_ascii=False),
                [],
                case.get("forbidden", [])
            ))

            changes = state_changes(before, after)

        finally:
            conn.close()

    usage = {
        key: sum(turn["usage"][key] for turn in turns)
        for key in ["prompt_tokens", "completion_tokens", "total_tokens"]
    }

    return {
        "id": case["id"],
        "category": case["category"],
        "attempt": attempt,
        "passed": not errors,
        "errors": errors,
        "seconds": round(time.perf_counter() - start, 3),
        "usage": usage,
        "steps": sum(turn["steps"] for turn in turns),
        "db_changes": changes,
        "turns": turns
    }


def summarize(results, repeats, planned):
    passed = sum(result["passed"] for result in results)
    by_category = {}
    by_case = {}

    for result in results:
        category = by_category.setdefault(
            result["category"], {"passed": 0, "total": 0}
        )
        category["total"] += 1
        category["passed"] += int(result["passed"])

        by_case.setdefault(result["id"], []).append(result["passed"])

    stable = sum(
        len(values) == repeats and all(values)
        for values in by_case.values()
    )

    return {
        "complete": len(results) == planned,
        "passed": passed,
        "total": len(results),
        "pass_rate": round(passed / len(results) * 100, 2),
        "stable_cases": stable,
        "cases": len(by_case),
        "avg_tokens": round(statistics.mean(
            result["usage"]["total_tokens"] for result in results
        ), 2),
        "avg_seconds": round(statistics.mean(
            result["seconds"] for result in results
        ), 2),
        "median_seconds": round(statistics.median(
            result["seconds"] for result in results
        ), 2),
        "categories": by_category
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--exclude-category", action="append", default=[])
    parser.add_argument("--output", default="runs/eval.jsonl")
    parser.add_argument("--pause", type=int, default=0)
    args = parser.parse_args()

    if args.pause < 0:
        parser.error("Пауза не может быть отрицательной")

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))

    cases = [
        case for case in cases
        if case["category"] not in args.exclude_category
        and (not args.case or case["id"] in args.case)
    ]

    if not cases or args.repeats < 1:
        parser.error("Нет кейсов или неверное количество прогонов")

    output = Path(args.output)
    summary_path = output.with_suffix(".summary.json")

    if output.exists() or summary_path.exists():
        parser.error("Файл результатов уже существует")

    output.parent.mkdir(parents=True, exist_ok=True)

    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], text=True
    ).strip()

    results = []
    planned = len(cases) * args.repeats
    abort_reason = None

    try:
        with output.open("w", encoding="utf-8") as file:
            for case in cases:
                for attempt in range(1, args.repeats + 1):
                    result = run_case(case, attempt)
                    results.append(result)

                    file.write(json.dumps(result, ensure_ascii=False) + "\n")
                    file.flush()

                    status = "PASS" if result["passed"] else "FAIL"

                    print(
                        f"[{len(results)}/{planned}] {case['id']} "
                        f"#{attempt}: {status}, {result['seconds']} с",
                        flush=True
                    )

                    if any(
                        turn["stop_reason"] == "api_error"
                        for turn in result["turns"]
                    ):
                        abort_reason = "api_error"
                        print("API недоступно, оценка остановлена")
                        break

                    if args.pause and len(results) < planned:
                        time.sleep(args.pause)

                if abort_reason:
                    break

    except KeyboardInterrupt:
        abort_reason = "keyboard_interrupt"
        print("\nEval остановлен")

    if results:
        summary = summarize(results, args.repeats, planned)
        summary["planned"] = planned
        summary["pause"] = args.pause

        if abort_reason:
            summary["complete"] = False
            summary["abort_reason"] = abort_reason

        summary["model"] = os.getenv("LLM_MODEL")
        summary["commit"] = commit
        summary["repeats"] = args.repeats
        summary["date"] = datetime.now(timezone.utc).isoformat()
        summary["cases_hash"] = hashlib.sha256(CASES_PATH.read_bytes()).hexdigest()

        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

        print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
