import os
import json
import urllib.request


def chat(messages, tools=None):
    base_url = os.getenv("LLM_BASE_URL")
    model = os.getenv("LLM_MODEL")
    api_key = os.getenv("LLM_API_KEY")

    if not base_url or not model or not api_key:
        raise RuntimeError("Не настроены переменные окружения для LLM")

    body = {
        "model": model,
        "messages": messages,
        "stream": False,
        "max_tokens": 1024,
        "temperature": 0.1,
        "chat_template_kwargs": {"enable_thinking": False}
    }

    if tools:
        body["tools"] = tools
        body["tool_choice"] = "auto"

    request = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}
    )

    request.add_unredirected_header("Authorization", "Bearer " + api_key)

    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)
