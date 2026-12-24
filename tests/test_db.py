import pytest

from agent.db import init_db, connect_db


def test_init_db(tmp_path):
    path = tmp_path / "shop.db"
    init_db(path)
    conn = connect_db(path)

    try:
        assert conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 50
        assert conn.execute("SELECT COUNT(*) FROM courses").fetchone()[0] == 10
        assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 120
        assert conn.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 17
        assert conn.execute("SELECT COUNT(*) FROM certificates").fetchone()[0] == 5

        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    finally:
        conn.close()


def test_existing_db(tmp_path):
    path = tmp_path / "shop.db"
    init_db(path)

    with pytest.raises(FileExistsError):
        init_db(path)


def test_missing_db(tmp_path):
    path = tmp_path / "missing.db"

    with pytest.raises(FileNotFoundError):
        connect_db(path)

    assert not path.exists()
