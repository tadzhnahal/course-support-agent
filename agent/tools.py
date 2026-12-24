from datetime import date

TODAY = date(2026, 12, 15)
REFUND_FROM = date(2026, 12, 1)

ORDERS_SQL = """
    select
        o.id as order_id,
        c.title as course_title,
        c.start_date,
        o.amount,
        o.status,
        o.created_at,
        o.progress_pct,
        r.created_at as refund_date,
        cert.created_at as certificate_date
    from orders as o
    join customers as u on o.customer_id = u.id
    join courses as c on o.course_id = c.id
    left join refunds as r on o.id = r.order_id
    left join certificates as cert on o.id = cert.order_id
    where u.email = ?
"""


def normalize_email(email):
    if not isinstance(email, str) or not email.strip():
        raise ValueError("Сначала укажите email")

    return email.strip().lower()


def get_customer(conn, email):
    email = normalize_email(email)

    row = conn.execute(
        "select id, name, email from customers where email = ?",
        (email,)
    ).fetchone()

    return dict(row) if row else None


def list_orders(conn, email):
    email = normalize_email(email)

    rows = conn.execute(
        ORDERS_SQL + " order by o.id",
        (email,)
    ).fetchall()

    return [dict(row) for row in rows]


def get_order(conn, email, order_id):
    email = normalize_email(email)

    # Ищем заказ только среди заказов этого покупателя
    row = conn.execute(
        ORDERS_SQL + " and o.id = ?",
        (email, order_id.strip().upper())
    ).fetchone()

    return dict(row) if row else None


def check_refund(conn, email, order_id):
    order = get_order(conn, email, order_id)

    if order is None:
        return {"allowed": False, "message": "Заказ не найден"}

    if order["status"] == "refunded" or order["refund_date"]:
        return {"allowed": False, "message": "Возврат уже оформлен"}

    if order["status"] != "paid":
        return {"allowed": False, "message": "Заказ не оплачен"}

    start_date = date.fromisoformat(order["start_date"])
    paid_date = date.fromisoformat(order["created_at"])

    # Для курсов, которые ещё не начались, этих ограничений нет
    if start_date <= TODAY:
        if paid_date < REFUND_FROM:
            return {
                "allowed": False,
                "message": "Курс уже начался, заказ оплачен раньше 1 декабря"
            }

        if order["progress_pct"] >= 30:
            return {
                "allowed": False,
                "message": "Пройдено 30% курса или больше"
            }

    return {
        "allowed": True,
        "order_id": order["order_id"],
        "course_title": order["course_title"],
        "amount": order["amount"],
        "message": "Полный возврат возможен"
    }


def refund_order(conn, email, order_id, reason=None, expected_amount=None):
    email = normalize_email(email)
    reason = (reason or "").strip() or "По запросу покупателя"

    conn.execute("begin immediate")

    try:
        result = check_refund(conn, email, order_id)

        if not result["allowed"]:
            conn.rollback()
            result["ok"] = False
            return result

        if expected_amount is not None and result["amount"] != expected_amount:
            conn.rollback()
            return {"ok": False, "message": "Сумма изменилась, запросите возврат заново"}

        conn.execute("""
            insert into refunds (order_id, amount, created_at, reason)
            values (?, ?, ?, ?)
        """, (result["order_id"], result["amount"], TODAY.isoformat(), reason))

        cur = conn.execute("""
            update orders
            set status = 'refunded'
            where id = ?
                and status = 'paid'
                and customer_id = (
                    select id from customers where email = ?
                )
        """, (result["order_id"], email))

        if cur.rowcount != 1:
            raise RuntimeError("Не удалось обновить заказ")

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    return {
        "ok": True,
        "order_id": result["order_id"],
        "amount": result["amount"],
        "refund_date": TODAY.isoformat(),
        "message": "Возврат оформлен. Деньги поступят за 5–10 рабочих дней"
    }


def check_certificate(conn, email, order_id):
    order = get_order(conn, email, order_id)

    if order is None:
        return {"allowed": False, "message": "Заказ не найден"}

    if order["certificate_date"]:
        return {
            "allowed": False,
            "certificate_date": order["certificate_date"],
            "message": "Сертификат уже выдан"
        }

    if order["status"] != "paid":
        return {"allowed": False, "message": "Заказ не оплачен"}

    if order["progress_pct"] < 80:
        return {
            "allowed": False,
            "progress_pct": order["progress_pct"],
            "message": "Для сертификата нужно пройти не менее 80% курса"
        }

    return {
        "allowed": True,
        "order_id": order["order_id"],
        "course_title": order["course_title"],
        "message": "Можно выдать сертификат"
    }


def issue_certificate(conn, email, order_id):
    conn.execute("begin immediate")

    try:
        result = check_certificate(conn, email, order_id)

        if not result["allowed"]:
            conn.rollback()
            result["ok"] = False
            return result

        conn.execute("""
            insert into certificates (order_id, created_at)
            values (?, ?)
        """, (result["order_id"], TODAY.isoformat()))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    return {
        "ok": True,
        "order_id": result["order_id"],
        "course_title": result["course_title"],
        "certificate_date": TODAY.isoformat(),
        "message": "Сертификат выдан"
    }
