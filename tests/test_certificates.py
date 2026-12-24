import pytest

from agent.tools import issue_certificate, get_order


def test_new_certificate(conn):
    email = "anna.belova@example.com"

    result = issue_certificate(conn, email, "A-105")
    assert result["ok"]

    order = get_order(conn, email, "A-105")
    assert order["certificate_date"] == "2026-12-15"

    result = issue_certificate(conn, email, "A-105")
    assert not result["ok"]

    count = conn.execute("""
        select count(*) from certificates where order_id = 'A-105'
    """).fetchone()[0]

    assert count == 1


def test_low_progress(conn):
    result = issue_certificate(conn, "anna.belova@example.com", "A-108")

    assert not result["ok"]
    assert result["progress_pct"] == 79


def test_progress_80(conn):
    conn.execute("""
        update orders
        set progress_pct = 80
        where id = 'A-108'
    """)
    conn.commit()

    result = issue_certificate(conn, "anna.belova@example.com", "A-108")
    assert result["ok"]


def test_existing_certificate(conn):
    result = issue_certificate(conn, "boris.kim@example.com", "A-110")

    assert not result["ok"]
    assert result["certificate_date"] == "2026-08-01"


@pytest.mark.parametrize("email,order_id", [
    ("boris.kovalev@example.com", "A-101"),
    ("anna.belova@example.com", "A-109"),
])
def test_unpaid_order(conn, email, order_id):
    # Проверяем статус отдельно от прогресса
    conn.execute("""
        update orders set progress_pct = 90 where id = ?
    """, (order_id,))
    conn.commit()

    result = issue_certificate(conn, email, order_id)
    assert not result["ok"]

    order = get_order(conn, email, order_id)
    assert order["certificate_date"] is None


@pytest.mark.parametrize("order_id", ["A-105", "A-999"])
def test_certificate_access(conn, order_id):
    result = issue_certificate(conn, "boris.kim@example.com", order_id)
    assert not result["ok"]

    count = conn.execute("select count(*) from certificates").fetchone()[0]
    assert count == 5
