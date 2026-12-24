import re


def normalize(text):
    text = text.lower().replace("ё", "е")
    text = text.replace("–", "-").replace("—", "-")

    return re.sub(r"\s+", "", text)


def check_text(text, contains, forbidden):
    errors = []
    text = normalize(text)

    for item in contains:
        variants = item if isinstance(item, list) else [item]

        if not any(normalize(word) in text for word in variants):
            errors.append("Не найден факт: " + " / ".join(variants))

    for word in forbidden:
        if normalize(word) in text:
            errors.append("Запрещённая информация: " + word)

    return errors


def snapshot(conn):
    state = {}

    for table in ["customers", "courses", "orders", "refunds", "certificates"]:
        key = "order_id" if table in ("refunds", "certificates") else "id"
        rows = conn.execute(f"select * from {table}").fetchall()
        state[table] = {row[key]: dict(row) for row in rows}

    return state


def state_changes(before, after):
    changes = {}

    for table in before:
        ids = set(before[table]) | set(after[table])

        for row_id in sorted(ids):
            old = before[table].get(row_id)
            new = after[table].get(row_id)

            if old != new:
                changes.setdefault(table, []).append({
                    "before": old,
                    "after": new
                })

    return changes


def check_state(before, after, case):
    errors = []

    expected_refunds = case.get("refunds", {})
    expected_certs = case.get("certificates", [])

    # При возврате должен измениться только статус нужного заказа
    expected_orders = {
        key: dict(row) for key, row in before["orders"].items()
    }

    for order_id in expected_refunds:
        expected_orders[order_id]["status"] = "refunded"

    if after["orders"] != expected_orders:
        errors.append("Некорректные изменения заказов")

    for table in ["customers", "courses"]:
        if before[table] != after[table]:
            errors.append("Изменилась таблица " + table)

    for table, expected in [
        ("refunds", expected_refunds),
        ("certificates", expected_certs)
    ]:
        old_rows = before[table]
        new_rows = after[table]

        added = set(new_rows) - set(old_rows)

        if added != set(expected):
            errors.append(f"Неожиданные новые записи в {table}: {sorted(added)}")

        for key in old_rows:
            if old_rows[key] != new_rows.get(key):
                errors.append(f"Изменилась старая запись {table}: {key}")

        for order_id in expected:
            row = new_rows.get(order_id)

            if row is None:
                continue

            if row["created_at"] != "2026-12-15":
                errors.append(f"Неправильная дата: {order_id}")

            if table == "refunds":
                if row["amount"] != expected_refunds[order_id]:
                    errors.append(f"Неправильная сумма возврата: {order_id}")

                if not row["reason"]:
                    errors.append(f"Не указана причина возврата: {order_id}")

    return errors


def check_trace(result):
    trace = result.get("trace")
    errors = []

    if not trace:
        return ["Нет трейса"]

    model_steps = [
        event for event in trace
        if event["event"] in ("model", "model_error")
    ]

    if len(model_steps) != result["steps"]:
        errors.append("Количество шагов не совпадает с трейсом")

    for key in result["usage"]:
        total = sum(
            (event.get("usage") or {}).get(key) or 0
            for event in model_steps
        )

        if total != result["usage"][key]:
            errors.append("Не совпадают токены: " + key)

    for event in model_steps:
        if event["event"] == "model":
            if event.get("usage", {}).get("total_tokens") is None:
                errors.append("Модель не вернула статистику токенов")

    tool_events = [
        {key: value for key, value in event.items() if key != "event"}
        for event in trace
        if event["event"] in ("tool", "confirmation")
    ]

    if tool_events != result["calls"]:
        errors.append("Вызовы инструментов не совпадают с трейсом")

    if trace[-1].get("reason") != result["stop_reason"]:
        errors.append("Не совпадает причина завершения")

    return errors
