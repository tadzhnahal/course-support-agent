from agent.agent import new_session, run_agent
from agent.tools import get_order


EMAIL = "anna.belova@example.com"


def model_response(name):
    return {
        "choices": [{
            "message": {
                "content": None,
                "tool_calls": [{
                    "id": "test-call",
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": '{"order_id": "A-107"}'
                    }
                }]
            },
            "finish_reason": "tool_calls"
        }],
        "usage": {
            "prompt_tokens": 450,
            "completion_tokens": 50,
            "total_tokens": 500
        }
    }


def test_step_limit(conn, monkeypatch):
    monkeypatch.setattr(
        "agent.agent.chat",
        lambda messages, tools: model_response("get_order")
    )

    result = run_agent(
        conn, new_session(), EMAIL + ". Покажи A-107.",
        max_steps=1
    )

    assert result["steps"] == 1
    assert result["stop_reason"] == "limit"
    assert len(result["calls"]) == 1
    assert "лимит шагов" in result["answer"]


def test_token_limit(conn, monkeypatch):
    monkeypatch.setattr(
        "agent.agent.chat",
        lambda messages, tools: model_response("refund_order")
    )

    session = new_session()

    result = run_agent(
        conn, session, EMAIL + ". Верни A-107.",
        max_total_tokens=300
    )

    assert result["stop_reason"] == "limit"
    assert result["usage"]["total_tokens"] == 500
    assert not result["calls"]
    assert session["pending"] is None
    assert get_order(conn, EMAIL, "A-107")["status"] == "paid"


def test_incomplete_response(conn, monkeypatch):
    monkeypatch.setattr(
        "agent.agent.chat",
        lambda messages, tools: {
            "choices": [{
                "message": {"content": "Незавершённый ответ"},
                "finish_reason": "length"
            }]
        }
    )

    result = run_agent(conn, new_session(), "Расскажи обо всех курсах")

    assert result["stop_reason"] == "length"
    assert "Не удалось" in result["answer"]
