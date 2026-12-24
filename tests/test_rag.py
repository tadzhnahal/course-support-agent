from agent.rag import search_docs, read_sections
from agent.tool_calls import execute_tool


def test_sections():
    assert len(read_sections()) == 16


def test_course_search():
    results = search_docs("Какие требования по докеру и куберу?")
    assert results[0]["section"] == "Docker и Kubernetes"


def test_multiple_courses():
    results = search_docs("Требования Продвинутого Python и LLM-инженерии")
    titles = [item["section"] for item in results]

    assert "Продвинутый Python" in titles
    assert "LLM-инженерия" in titles


def test_rules_search():
    results = search_docs("Можно ли дать скидку на оплаченный заказ?")
    titles = [item["section"] for item in results]

    assert "Чего не делаем" in titles


def test_no_results():
    assert search_docs("пицца") == []


def test_search_without_email(conn):
    results = execute_tool(
        conn, None, "search_docs", {"query": "Когда выдают сертификат?"}
    )

    assert results[0]["section"] == "Сертификат"


def test_invalid_query(conn):
    result = execute_tool(
        conn, None, "search_docs", {"query": ""}
    )

    assert not result["ok"]
