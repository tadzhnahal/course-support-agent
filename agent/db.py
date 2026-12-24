import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_PATH = ROOT / "shop" / "shop.sql"
DB_PATH = ROOT / "shop" / "shop.db"


def init_db(path=DB_PATH):
    path = Path(path)

    if path.exists():
        raise FileExistsError(f"База уже существует: {path}")

    conn = sqlite3.connect(path)

    try:
        # В дампе сертификаты загружаются раньше заказов
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.executescript(SQL_PATH.read_text(encoding="utf-8"))

        errors = conn.execute("PRAGMA foreign_key_check").fetchall()

        if errors:
            raise ValueError(f"Ошибки внешних ключей: {errors}")

    except Exception:
        conn.close()
        path.unlink(missing_ok=True)
        raise

    conn.close()


def connect_db(path=DB_PATH):
    if not Path(path).exists():
        raise FileNotFoundError(f"База не найдена: {path}")

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


if __name__ == "__main__":
    if DB_PATH.exists():
        print("База уже существует")
    else:
        init_db()
        print("База создана")
