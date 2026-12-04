"""سجل التغييرات وسجل الوصول — كتابة append-only واستعلام."""
from __future__ import annotations

import json

from .security import now_str


def log(
    conn,
    employee,
    action: str,
    *,
    table_name: str = "",
    store_id=None,
    store_number=None,
    registry_id=None,
    field=None,
    old_value=None,
    new_value=None,
    reason=None,
    machine: str = "",
    app: str = "",
    details: dict | None = None,
) -> None:
    """كتابة سطر في سجل التغييرات — يُستدعى داخل معاملة أو مع commit لاحق."""
    conn.execute(
        """INSERT INTO audit_log
           (occurred_at, employee_id, employee_name, action, table_name, store_id,
            store_number, registry_id, field, old_value, new_value, reason,
            machine_name, app_name, details_json)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            now_str(),
            (employee or {}).get("id"),
            (employee or {}).get("full_name", "") or "",
            action,
            table_name,
            store_id,
            str(store_number) if store_number is not None else None,
            registry_id,
            field,
            "" if old_value is None else str(old_value),
            "" if new_value is None else str(new_value),
            reason,
            machine or None,
            app or None,
            json.dumps(details, ensure_ascii=False) if details else None,
        ),
    )


def log_access(
    conn,
    employee,
    action: str,
    *,
    target_type: str = "",
    target_id=None,
    store_number=None,
    registry_id=None,
    query: dict | None = None,
    machine: str = "",
    app: str = "",
) -> None:
    """كتابة سطر في سجل الوصول."""
    conn.execute(
        """INSERT INTO access_log
           (occurred_at, employee_id, employee_name, action, target_type, target_id,
            store_number, registry_id, query_json, machine_name, app_name)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            now_str(),
            (employee or {}).get("id"),
            (employee or {}).get("full_name", "") or "",
            action,
            target_type,
            target_id,
            str(store_number) if store_number is not None else None,
            registry_id,
            json.dumps(query, ensure_ascii=False) if query else None,
            machine or None,
            app or None,
        ),
    )


def audit_scope(role: str | None) -> str:
    """نطاق سجل التغييرات: all / own / none."""
    if role in ("manager", "supervisor"):
        return "all"
    if role == "entry":
        return "own"
    return "none"


def build_filters(filters: dict) -> tuple[list[str], list]:
    """شروط فلترة سجل التغييرات."""
    where: list[str] = []
    params: list = []
    if filters.get("date_from"):
        where.append("occurred_at >= ?")
        params.append(filters["date_from"])
    if filters.get("date_to"):
        end = filters["date_to"] + " 23:59:59" if len(filters["date_to"]) == 10 else filters["date_to"]
        where.append("occurred_at <= ?")
        params.append(end)
    if filters.get("employee_id"):
        where.append("employee_id = ?")
        params.append(int(filters["employee_id"]))
    if filters.get("employee_name"):
        where.append("employee_name LIKE ?")
        params.append(f"%{filters['employee_name']}%")
    if filters.get("store_id"):
        where.append("store_id = ?")
        params.append(int(filters["store_id"]))
    if filters.get("store_number"):
        where.append("store_number LIKE ?")
        params.append(f"%{filters['store_number']}%")
    if filters.get("action"):
        where.append("action = ?")
        params.append(filters["action"])
    if filters.get("field"):
        where.append("field = ?")
        params.append(filters["field"])
    if filters.get("old_value"):
        where.append("old_value LIKE ?")
        params.append(f"%{filters['old_value']}%")
    if filters.get("new_value"):
        where.append("new_value LIKE ?")
        params.append(f"%{filters['new_value']}%")
    if filters.get("reason"):
        where.append("reason LIKE ?")
        params.append(f"%{filters['reason']}%")
    return where, params
