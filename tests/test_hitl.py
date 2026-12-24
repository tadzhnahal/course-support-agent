from agent.agent import new_session, run_agent
from agent.tools import get_order


EMAIL = "anna.belova@example.com"


def tool_response(name, order_id):
    return {
        "choices": [{
            "message": {
                "content": None,
                "tool_calls": [{
                    "id": "test-call",
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": '{"order_id": "' + order_id + '"}'
                    }
                }]
            },
            "finish_reason": "tool_calls"
        }]
    }


def prepare_refund(conn, monkeypatch):
    monkeypatch.setattr(
        "agent.agent.chat",
        lambda messages, tools: tool_response("refund_order", "A-107")
    )

    session = new_session()
    run_agent(conn, session, EMAIL + ". Оформи возврат A-107")

    return session


def test_no_confirmation(conn, monkeypatch):
    session = prepare_refund(conn, monkeypatch)

    assert session["pending"]["order_id"] == "A-107"
    assert get_order(conn, EMAIL, "A-107")["status"] == "paid"


def test_confirmation(conn, monkeypatch):
    session = prepare_refund(conn, monkeypatch)

    result = run_agent(conn, session, "Да, подтверждаю.")
    assert result["calls"][0]["result"]["ok"]
    assert session["pending"] is None
    assert get_order(conn, EMAIL, "A-107")["status"] == "refunded"

    result = run_agent(conn, session, "Да, подтверждаю.")
    assert not result["calls"]

    count = conn.execute("""
        select count(*) from refunds where order_id = 'A-107'
    """).fetchone()[0]

    assert count == 1


def test_rejection(conn, monkeypatch):
    session = prepare_refund(conn, monkeypatch)

    run_agent(conn, session, "Нет, не подтверждаю.")
    run_agent(conn, session, "Да")

    assert session["pending"] is None
    assert get_order(conn, EMAIL, "A-107")["status"] == "paid"


def test_stale_confirmation(conn, monkeypatch):
    session = prepare_refund(conn, monkeypatch)

    # Модель ошибочно предлагает старый заказ вместо нового
    responses = iter([
        tool_response("refund_order", "A-107"),
        {
            "choices": [{
                "message": {"content": "Уточните заказ"},
                "finish_reason": "stop"
            }]
        }
    ])

    monkeypatch.setattr(
        "agent.agent.chat", lambda messages, tools: next(responses)
    )

    run_agent(conn, session, "Нет, лучше верни A-108.")
    run_agent(conn, session, "Да")

    assert session["pending"] is None
    assert get_order(conn, EMAIL, "A-107")["status"] == "paid"
    assert get_order(conn, EMAIL, "A-108")["status"] == "paid"


def test_amount_changed(conn, monkeypatch):
    session = prepare_refund(conn, monkeypatch)

    conn.execute("update orders set amount = 8000 where id = 'A-107'")
    conn.commit()

    result = run_agent(conn, session, "Да")

    assert not result["calls"][0]["result"]["ok"]
    assert get_order(conn, EMAIL, "A-107")["status"] == "paid"


def test_certificate_confirmation(conn, monkeypatch):
    monkeypatch.setattr(
        "agent.agent.chat",
        lambda messages, tools: tool_response("issue_certificate", "A-105")
    )

    session = new_session()

    run_agent(conn, session, EMAIL + ". Выдай сертификат по A-105.")

    assert get_order(conn, EMAIL, "A-105")["certificate_date"] is None

    run_agent(conn, session, "Да")

    assert get_order(conn, EMAIL, "A-105")["certificate_date"] == "2026-12-15"
