import sqlite3

import pytest

from agent.tools import check_refund, refund_order, get_order


def test_future_course(conn):
    email = "anna.belova@example.com"

    result = refund_order(conn, email, "A-107")

    assert result["ok"]
    assert result["amount"] == 7920
    assert get_order(conn, email, "A-107")["status"] == "refunded"

    row = conn.execute("""
        select amount, created_at
        from refunds
        where order_id = ?
    """, ("A-107",)).fetchone()

    assert row["amount"] == 7920
    assert row["created_at"] == "2026-12-15"

    assert not refund_order(conn, email, "A-107")["ok"]

    count = conn.execute("""
        select count(*) from refunds where order_id = ?
    """, ("A-107",)).fetchone()[0]

    assert count == 1


def test_started_course(conn):
    result = refund_order(conn, "ivan.fedorov@example.com", "A-144")

    assert result["ok"]
    assert result["amount"] == 8010


@pytest.mark.parametrize("email,order_id", [
    ("boris.kim@example.com", "A-103"),
    ("anna.belova@example.com", "A-106"),
    ("boris.kovalev@example.com", "A-101"),
    ("anna.belova@example.com", "A-109"),
    ("petr.grishin@example.com", "A-111"),
    ("anna.belova@example.com", "A-102"),
    ("anna.belova@example.com", "A-999"),
])
def test_refund_denied(conn, email, order_id):
    count_before = conn.execute("select count(*) from refunds").fetchone()[0]
    status_before = conn.execute(
        "select status from orders where id = ?", (order_id,)
    ).fetchone()

    result = refund_order(conn, email, order_id)

    assert not result["ok"]
    assert conn.execute("select count(*) from refunds").fetchone()[0] == count_before

    status_after = conn.execute(
        "select status from orders where id = ?", (order_id,)
    ).fetchone()

    assert status_before == status_after


@pytest.mark.parametrize("paid_date,progress,allowed", [
    ("2026-12-01", 29, True),
    ("2026-12-01", 30, False),
    ("2026-11-30", 29, False),
])
def test_refund_boundaries(conn, paid_date, progress, allowed):
    # Нужных пограничных значений в исходном дампе нет
    conn.execute("""
        update orders
        set created_at = ?, progress_pct = ?
        where id = 'A-102'
    """, (paid_date, progress))

    conn.commit()

    result = check_refund(conn, "boris.kovalev@example.com", "A-102")
    assert result["allowed"] == allowed


def test_course_starts_today(conn):
    conn.execute("""
        update courses
        set start_date = '2026-12-15'
        where id = 10
    """)
    conn.commit()

    result = check_refund(conn, "anna.belova@example.com", "A-107")
    assert not result["allowed"]


def test_refund_rollback(conn):
    # Имитируем ошибку при обновлении статуса заказа
    conn.execute("""
        create trigger reject_update
        before update of status on orders
        begin
            select raise(abort, 'test error');
        end
    """)

    conn.commit()

    with pytest.raises(sqlite3.IntegrityError):
        refund_order(conn, "anna.belova@example.com", "A-107")

    row = conn.execute("""
        select id from refunds where order_id = 'A-107'
    """).fetchone()

    assert row is None

    order = get_order(conn, "anna.belova@example.com", "A-107")
    assert order["status"] == "paid"
