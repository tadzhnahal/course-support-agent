import os
import json
import urllib.request
import time

from urllib.error import HTTPError
from email.utils import parsedate_to_datetime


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

    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return json.load(response)

        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise

            delay = 15 * (attempt + 1)
            retry_after = error.headers.get("Retry-After") if error.headers else None

            if retry_after:
                try:
                    wait = int(retry_after)
                except ValueError:
                    try:
                        wait = parsedate_to_datetime(retry_after).timestamp() - time.time()
                    except (ValueError, TypeError, OverflowError, OSError):
                        wait = 0

                delay = max(delay, wait)

            # Не зависаем надолго, если сервер просит слишком большую паузу
            if delay > 60:
                raise

            time.sleep(delay)
