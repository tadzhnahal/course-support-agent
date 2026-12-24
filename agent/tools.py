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
