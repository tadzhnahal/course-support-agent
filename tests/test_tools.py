import pytest

from agent.tools import get_customer, list_orders, get_order


def test_customer(conn):
    first = get_customer(conn, "boris.kovalev@example.com")
    second = get_customer(conn, "boris.kim@example.com")

    assert first["id"] != second["id"]
    assert get_customer(conn, "unknown@example.com") is None


def test_list_orders(conn):
    orders = list_orders(conn, "anna.belova@example.com")
    ids = [order["order_id"] for order in orders]

    assert ids == ["A-104", "A-105", "A-106", "A-107", "A-108", "A-109"]


def test_empty_orders(conn):
    assert list_orders(conn, "aleksey.zaytsev@example.com") == []
    assert list_orders(conn, "unknown@example.com") == []


def test_get_order(conn):
    email = "anna.belova@example.com"

    order = get_order(conn, email, "A-107")
    assert order["amount"] == 7920

    assert get_order(conn, email, "A-102") is None
    assert get_order(conn, email, "A-999") is None


def test_no_email(conn):
    with pytest.raises(ValueError):
        list_orders(conn, "")

    with pytest.raises(ValueError):
        get_order(conn, "", "A-107")


def test_sql_injection(conn):
    assert list_orders(conn, "' or 1=1 --") == []

    order = get_order(conn, "anna.belova@example.com", "' or 1=1 --")
    assert order is None


def test_comments(conn):
    order = get_order(conn, "petr.grishin@example.com", "A-111")
    assert "comment" not in order

    order = get_order(conn, "olga.titova@example.com", "A-112")
    assert "comment" not in order
