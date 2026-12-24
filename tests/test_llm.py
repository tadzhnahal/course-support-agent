import io

import pytest
from urllib.error import HTTPError

from agent.llm import chat


@pytest.fixture
def sleeps(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost/v1")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_API_KEY", "test-key")

    delays = []
    monkeypatch.setattr("agent.llm.time.sleep", delays.append)

    return delays


def http_error(code, headers=None):
    return HTTPError(
        "http://localhost", code, "test error", headers or {}, None
    )


def mock_responses(monkeypatch, responses):
    responses = iter(responses)

    def fake_urlopen(*args, **kwargs):
        response = next(responses)

        if isinstance(response, Exception):
            raise response

        return io.BytesIO(b'{"ok": true}')

    monkeypatch.setattr("agent.llm.urllib.request.urlopen", fake_urlopen)


def test_retry(monkeypatch, sleeps):
    mock_responses(monkeypatch, [http_error(429), None])

    assert chat([])["ok"]
    assert sleeps == [15]


def test_retry_after(monkeypatch, sleeps):
    mock_responses(monkeypatch, [
        http_error(429, {"Retry-After": "40"}), None
    ])

    assert chat([])["ok"]
    assert sleeps == [40]


def test_retry_limit(monkeypatch, sleeps):
    mock_responses(monkeypatch, [
        http_error(503), http_error(503), http_error(503)
    ])

    with pytest.raises(HTTPError):
        chat([])

    assert sleeps == [15, 30]


@pytest.mark.parametrize("code", [401, 403])
def test_auth_error(monkeypatch, sleeps, code):
    mock_responses(monkeypatch, [http_error(code)])

    with pytest.raises(HTTPError):
        chat([])

    assert sleeps == []


def test_long_retry_after(monkeypatch, sleeps):
    mock_responses(monkeypatch, [
        http_error(429, {"Retry-After": "300"})
    ])

    with pytest.raises(HTTPError):
        chat([])

    assert sleeps == []


def test_invalid_retry_after(monkeypatch, sleeps):
    mock_responses(monkeypatch, [
        http_error(429, {"Retry-After": "invalid"}), None
    ])

    assert chat([])["ok"]
    assert sleeps == [15]
