from agent.rag import search_docs

from agent.tools import (
    get_customer, list_orders, get_order,
    check_refund, check_certificate
)


def make_tool(name, description, needs_order=False, needs_reason=False):
    properties = {}
    required = []

    if needs_order:
        properties["order_id"] = {
            "type": "string",
            "description": "Номер заказа"
        }
        required.append("order_id")

    if needs_reason:
        properties["reason"] = {
            "type": "string",
            "description": "Причина возврата, если покупатель её указал"
        }

    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False
            }
        }
    }


TOOLS = [
    make_tool("list_orders", "Получить заказы покупателя"),
    make_tool("get_order", "Получить информацию о заказе", True),
    make_tool("check_refund", "Проверить возможность возврата", True),
    make_tool("refund_order", "Подготовить возврат к подтверждению покупателем", True, True),
    make_tool("check_certificate", "Проверить возможность выдачи сертификата", True),
    make_tool("issue_certificate", "Подготовить выдачу сертификата к подтверждению", True)
]


TOOLS.append({
    "type": "function",
    "function": {
        "name": "search_docs",
        "description": "Найти информацию о курсах и правилах магазина",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string"}
            },
            "required": ["query"],
            "additionalProperties": False
        }
    }
})


def execute_tool(conn, email, name, args):
    if name == "search_docs":
        if not isinstance(args, dict) or set(args) != {"query"}:
            return {"ok": False, "message": "Некорректный запрос"}

        query = args["query"]

        if not isinstance(query, str) or not query.strip():
            return {"ok": False, "message": "Укажите поисковый запрос"}

        return search_docs(query)


    if not email:
        return {"ok": False, "message": "Сначала укажите email"}

    if not isinstance(args, dict):
        return {"ok": False, "message": "Некорректные аргументы"}

    if name == "list_orders":
        if args:
            return {"ok": False, "message": "Лишние аргументы"}

        customer = get_customer(conn, email)

        return {
            "customer_found": customer is not None,
            "orders": list_orders(conn, email)
        }

    actions = {
        "get_order": get_order,
        "check_refund": check_refund,
        "check_certificate": check_certificate,
        "refund_order": check_refund,
        "issue_certificate": check_certificate
    }

    if name not in actions:
        return {"ok": False, "message": "Неизвестный инструмент"}

    allowed_args = {"order_id"}

    if name == "refund_order":
        allowed_args.add("reason")

    # Email по-прежнему берём только из сессии
    if set(args) - allowed_args:
        return {"ok": False, "message": "Лишние аргументы"}

    order_id = args.get("order_id")

    if not isinstance(order_id, str) or not order_id.strip():
        return {"ok": False, "message": "Укажите номер заказа"}

    reason = args.get("reason")

    if reason is not None and not isinstance(reason, str):
        return {"ok": False, "message": "Некорректная причина возврата"}

    result = actions[name](conn, email, order_id)

    if name in ("refund_order", "issue_certificate"):
        if result["allowed"]:
            result["pending"] = True
            result["action"] = name
            result["reason"] = reason
            result["message"] = "Требуется подтверждение пользователя"

    return result
