import pytest

from agent.db import init_db, connect_db


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "shop.db"
    init_db(path)

    conn = connect_db(path)
    yield conn
    conn.close()
