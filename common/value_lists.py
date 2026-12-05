"""قوائم القيم القابلة للتعديل: قراءة، إضافة، تعديل، تعطيل."""
from __future__ import annotations

from .audit import log
from .errors import ServiceError
from .migrations import LIST_TITLES
from .permissions import ensure


def _public(row: dict) -> dict:
    return {
        "id": row["id"],
        "list_key": row["list_key"],
        "value": row["value"],
        "label": row["label"] or row["value"],
        "sort_order": row["sort_order"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


def values(db, key: str, active_only: bool = True) -> list[dict]:
    sql = "SELECT * FROM value_lists WHERE list_key = ?"
    params: list = [key]
    if active_only:
        sql += " AND is_active = 1"
    sql += " ORDER BY sort_order ASC, value ASC"
    return [_public(row) for row in db.query(sql, params)]


def value_names(db, key: str) -> list[str]:
    return [item["value"] for item in values(db, key)]


def ensure_value(db, key: str, value: str, actor: dict | None = None,
                 machine: str = "", app: str = "") -> None:
    """إضافة قيمة جديدة إلى القائمة إذا لم تكن موجودة (للحقول القابلة للإضافة)."""
    value = (value or "").strip()
    if not value:
        return
    if db.one("SELECT id FROM value_lists WHERE list_key = ? AND value = ?", (key, value)):
        return
    row = db.one("SELECT COALESCE(MAX(sort_order), -1) + 1 AS next FROM value_lists WHERE list_key = ?", (key,))
    order = row["next"] if row else 0
    db.conn.execute(
        "INSERT INTO value_lists (list_key, value, label, sort_order) VALUES (?, ?, ?, ?)",
        (key, value, value, order),
    )
    log(db.conn, actor, "insert", table_name="value_lists",
        reason=f"إضافة قيمة جديدة إلى قائمة {LIST_TITLES.get(key, key)}: {value}",
        machine=machine, app=app, details={"list_key": key, "value": value})
    db.commit()


def list_values(svc, key: str) -> list[dict]:
    return values(svc.db, key)


def lists_summary(db) -> list[dict]:
    rows = db.query(
        """SELECT list_key, COUNT(*) AS total, SUM(is_active) AS active
           FROM value_lists GROUP BY list_key ORDER BY list_key ASC"""
    )
    return [
        {
            "key": row["list_key"],
            "title": LIST_TITLES.get(row["list_key"], row["list_key"]),
            "total": row["total"],
            "active": row["active"] or 0,
        }
        for row in rows
    ]


def create_value(svc, key: str, value: str, label: str = "") -> dict:
    ensure(svc, "manage_lists")
    value = (value or "").strip()
    label = (label or value).strip()
    if not value:
        raise ServiceError(422, "القيمة إلزامية")
    if key not in LIST_TITLES:
        raise ServiceError(422, "القائمة غير معروفة")
    if svc.db.one("SELECT id FROM value_lists WHERE list_key = ? AND value = ?", (key, value)):
        raise ServiceError(409, "القيمة موجودة مسبقًا في هذه القائمة")
    row = svc.db.one(
        "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next FROM value_lists WHERE list_key = ?", (key,)
    )
    order = row["next"] if row else 0
    with svc.db.write() as conn:
        cursor = conn.execute(
            "INSERT INTO value_lists (list_key, value, label, sort_order) VALUES (?, ?, ?, ?)",
            (key, value, label, order),
        )
        new_id = cursor.lastrowid
        log(conn, svc.employee, "insert", table_name="value_lists",
            reason=f"إضافة قيمة إلى {LIST_TITLES.get(key, key)}: {value}",
            machine=svc.machine_name, app=svc.app_name,
            details={"list_key": key, "value": value, "value_id": new_id})
    return _public(svc.db.one("SELECT * FROM value_lists WHERE id = ?", (new_id,)))


def update_value(svc, value_id: int, value: str | None = None, label: str | None = None,
                 sort_order: int | None = None, is_active: bool | None = None) -> dict:
    ensure(svc, "manage_lists")
    row = svc.db.one("SELECT * FROM value_lists WHERE id = ?", (value_id,))
    if row is None:
        raise ServiceError(404, "القيمة غير موجودة")
    new_value = (value or "").strip() if value is not None else row["value"]
    new_label = (label or "").strip() if label is not None else row["label"]
    if not new_value:
        raise ServiceError(422, "القيمة إلزامية")
    duplicate = svc.db.one(
        "SELECT id FROM value_lists WHERE list_key = ? AND value = ? AND id != ?",
        (row["list_key"], new_value, value_id),
    )
    if duplicate:
        raise ServiceError(409, "القيمة موجودة مسبقًا في هذه القائمة")
    with svc.db.write() as conn:
        conn.execute(
            """UPDATE value_lists SET value = ?, label = ?, sort_order = ?, is_active = ?
               WHERE id = ?""",
            (
                new_value,
                new_label or new_value,
                row["sort_order"] if sort_order is None else int(sort_order),
                row["is_active"] if is_active is None else (1 if is_active else 0),
                value_id,
            ),
        )
        log(conn, svc.employee, "update", table_name="value_lists",
            reason=f"تعديل قيمة في {LIST_TITLES.get(row['list_key'], row['list_key'])}",
            machine=svc.machine_name, app=svc.app_name,
            details={"value_id": value_id, "old": row["value"], "new": new_value})
    return _public(svc.db.one("SELECT * FROM value_lists WHERE id = ?", (value_id,)))


def deactivate_value(svc, value_id: int) -> dict:
    ensure(svc, "manage_lists")
    row = svc.db.one("SELECT * FROM value_lists WHERE id = ?", (value_id,))
    if row is None:
        raise ServiceError(404, "القيمة غير موجودة")
    with svc.db.write() as conn:
        conn.execute("UPDATE value_lists SET is_active = 0 WHERE id = ?", (value_id,))
        log(conn, svc.employee, "deactivate", table_name="value_lists",
            reason=f"تعطيل قيمة من {LIST_TITLES.get(row['list_key'], row['list_key'])}: {row['value']}",
            machine=svc.machine_name, app=svc.app_name, details={"value_id": value_id})
    return _public(svc.db.one("SELECT * FROM value_lists WHERE id = ?", (value_id,)))
