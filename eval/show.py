import argparse
import json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("case")
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()

    with open(args.file, encoding="utf-8") as file:
        results = [json.loads(line) for line in file]

    result = next((
        row for row in results
        if row["id"] == args.case and row["attempt"] == args.attempt
    ), None)

    if result is None:
        print("Прогон не найден")
        return

    print("Кейс:", result["id"])
    print("Результат:", "PASS" if result["passed"] else "FAIL")

    for turn in result["turns"]:
        print("\nВы:", turn["user"])
        print("Агент:", turn["answer"])

        for event in turn.get("trace", []):
            kind = event["event"]

            if kind == "model":
                tokens = event["usage"].get("total_tokens", 0)
                print(f"  LLM, шаг {event['step']}: {tokens} токенов, {event['seconds']} с")

            elif kind in ("tool", "confirmation"):
                print("  Инструмент:", event["name"], event["arguments"])

                data = event["result"]

                if isinstance(data, dict) and data.get("message"):
                    print("  Результат:", data["message"])

                if event["name"] == "search_docs" and isinstance(data, list):
                    for section in data:
                        print("  Источник:", section["source"], section["section"])

            elif kind == "finish":
                print("  Завершение:", event["reason"])

    print("\nИзменения БД:")

    for table, changes in result["db_changes"].items():
        print(table, len(changes))

    if not result["db_changes"]:
        print("Без изменений")

    print("\nТокены:", result["usage"]["total_tokens"])
    print("Время:", result["seconds"], "с")

    if result["errors"]:
        print("Ошибки:", result["errors"])


if __name__ == "__main__":
    main()
