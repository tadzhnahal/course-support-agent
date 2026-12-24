import argparse
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from agent.db import DB_PATH, init_db, connect_db
from agent.agent import new_session, run_agent


def run_chat(path, max_steps, max_tokens):
    conn = connect_db(path)
    session = new_session()

    print("Агент поддержки курсов")
    print("/reset - новый диалог, /exit - выход")

    try:
        while True:
            text = input("\nВы: ").strip()

            if not text:
                continue

            if text == "/exit":
                break

            if text == "/reset":
                session = new_session()
                print("Диалог сброшен")
                continue

            start = time.perf_counter()
            result = run_agent(conn, session, text, max_steps, max_tokens)
            elapsed = time.perf_counter() - start

            print("\nАгент:", result["answer"])

            tools = [call["name"] for call in result["calls"]]

            if tools:
                print("Инструменты:", ", ".join(tools))

            print(f"Шаги: {result['steps']} | Токены: {result['usage']['total_tokens']} | Время: {elapsed:.2f} с")

    except (KeyboardInterrupt, EOFError):
        print()

    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--max-steps", type=int, default=10)
    parser.add_argument("--max-tokens", type=int, default=20000)
    args = parser.parse_args()

    if args.max_steps < 1 or args.max_tokens < 1:
        parser.error("Лимиты должны быть больше нуля")

    if args.demo:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "shop.db"
            init_db(path)
            print("Демо-режим: чистая база")
            run_chat(path, args.max_steps, args.max_tokens)
    else:
        if not DB_PATH.exists():
            init_db()

        run_chat(DB_PATH, args.max_steps, args.max_tokens)


if __name__ == "__main__":
    main()
