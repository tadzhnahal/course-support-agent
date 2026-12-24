from agent.agent import new_session, run_agent
from eval.checks import check_trace
from agent.tool_calls import execute_tool


def test_tool_access(conn):
    result = execute_tool(conn, None, "list_orders", {})
    assert not result["ok"]

    result = execute_tool(
        conn, "anna.belova@example.com", "get_order",
        {"order_id": "A-102", "email": "boris.kovalev@example.com"}
    )
    assert not result["ok"]


def test_agent_loop(conn, monkeypatch):
    responses = iter([
        {
            "choices": [{
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "test-call",
                        "type": "function",
                        "function": {
                            "name": "get_order",
                            "arguments": '{"order_id": "A-107"}'
                        }
                    }]
                },
                "finish_reason": "tool_calls"
            }],
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 5,
                "total_tokens": 15
            }
        },
        {
            "choices": [{
                "message": {"content": "Заказ оплачен"},
                "finish_reason": "stop"
            }],
            "usage": {
                "prompt_tokens": 20,
                "completion_tokens": 5,
                "total_tokens": 25
            }
        }
    ])

    # Подменяем API, чтобы юнит-тест не зависел от сервера
    monkeypatch.setattr("agent.agent.chat", lambda messages, tools: next(responses))

    session = new_session()
    result = run_agent(
        conn, session,
        "anna.belova@example.com, покажи заказ A-107"
    )

    assert result["steps"] == 2
    assert result["usage"]["total_tokens"] == 40
    assert result["calls"][0]["result"]["amount"] == 7920
    assert result["answer"] == "Заказ оплачен"
    assert check_trace(result) == []


def test_email_change(conn):
    session = new_session()
    session["email"] = "anna.belova@example.com"

    result = run_agent(
        conn, session,
        "Мой email boris.kim@example.com"
    )

    assert result["steps"] == 0
    assert session["email"] == "anna.belova@example.com"
