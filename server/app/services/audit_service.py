"""سجل التغييرات وسجل الوصول — كتابة append-only واستعلام."""
from __future__ import annotations

import json

from sqlalchemy import String, cast
from sqlalchemy.orm import Session

from ..models import AccessLog, AuditLog
from ..utils.security import now_str


def _request_meta(request) -> tuple[str | None, str | None]:
    if request is None:
        return None, None
    ip = None
    client = getattr(request, "client", None)
    if client is not None:
        ip = client.host
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        ip = forwarded.split(",")[0].strip()
    return ip, request.headers.get("user-agent", "")[:500] or None


def log(
    db: Session,
    employee,
    action: str,
    table_name: str = "",
    store_id: int | None = None,
    store_number: str | None = None,
    registry_id: int | None = None,
    field: str | None = None,
    old_value=None,
    new_value=None,
    reason: str | None = None,
    request=None,
    details: dict | None = None,
) -> AuditLog:
    ip, ua = _request_meta(request)
    entry = AuditLog(
        occurred_at=now_str(),
        employee_id=getattr(employee, "id", None),
        employee_name=getattr(employee, "full_name", "") or "",
        action=action,
        table_name=table_name,
        store_id=store_id,
        store_number=str(store_number) if store_number is not None else None,
        registry_id=registry_id,
        field=field,
        old_value="" if old_value is None else str(old_value),
        new_value="" if new_value is None else str(new_value),
        reason=reason,
        ip_address=ip,
        user_agent=ua,
        details_json=json.dumps(details, ensure_ascii=False) if details else None,
    )
    db.add(entry)
    db.flush()
    return entry


def log_blocked(db: Session, employee, action: str, reason: str, request=None, **kwargs) -> AuditLog:
    return log(db, employee, action, reason=reason, request=request, **kwargs)


def log_access(
    db: Session,
    employee,
    action: str,
    target_type: str = "",
    target_id: int | None = None,
    store_number: str | None = None,
    registry_id: int | None = None,
    query: dict | None = None,
    request=None,
) -> AccessLog:
    ip, ua = _request_meta(request)
    entry = AccessLog(
        occurred_at=now_str(),
        employee_id=getattr(employee, "id", None),
        employee_name=getattr(employee, "full_name", "") or "",
        action=action,
        target_type=target_type,
        target_id=target_id,
        store_number=str(store_number) if store_number is not None else None,
        registry_id=registry_id,
        query_json=json.dumps(query, ensure_ascii=False) if query else None,
        ip_address=ip,
        user_agent=ua,
    )
    db.add(entry)
    db.flush()
    return entry


def serialize(row: AuditLog) -> dict:
    return {
        "id": row.id,
        "occurred_at": row.occurred_at,
        "employee_id": row.employee_id,
        "employee_name": row.employee_name,
        "action": row.action,
        "table_name": row.table_name,
        "store_id": row.store_id,
        "store_number": row.store_number,
        "registry_id": row.registry_id,
        "field": row.field,
        "old_value": row.old_value,
        "new_value": row.new_value,
        "reason": row.reason,
        "ip_address": row.ip_address,
        "user_agent": row.user_agent,
        "details_json": row.details_json,
    }


def query_audit(
    db: Session,
    employee,
    *,
    date_from: str | None = None,
    date_to: str | None = None,
    employee_id: int | None = None,
    employee_name: str | None = None,
    store_id: int | None = None,
    store_number: str | None = None,
    action: str | None = None,
    field: str | None = None,
    old_value: str | None = None,
    new_value: str | None = None,
    reason: str | None = None,
):
    from ..permissions import audit_scope

    stmt = db.query(AuditLog)
    scope = audit_scope(employee.role)
    if scope == "own":
        stmt = stmt.filter(AuditLog.employee_id == employee.id)
    elif scope == "none":
        return None

    if date_from:
        stmt = stmt.filter(AuditLog.occurred_at >= date_from)
    if date_to:
        end = date_to + " 23:59:59" if len(date_to) == 10 else date_to
        stmt = stmt.filter(AuditLog.occurred_at <= end)
    if employee_id:
        stmt = stmt.filter(AuditLog.employee_id == employee_id)
    if employee_name:
        stmt = stmt.filter(AuditLog.employee_name.like(f"%{employee_name}%"))
    if store_id:
        stmt = stmt.filter(AuditLog.store_id == store_id)
    if store_number:
        stmt = stmt.filter(cast(AuditLog.store_number, String).like(f"%{store_number}%"))
    if action:
        stmt = stmt.filter(AuditLog.action == action)
    if field:
        stmt = stmt.filter(AuditLog.field == field)
    if old_value:
        stmt = stmt.filter(AuditLog.old_value.like(f"%{old_value}%"))
    if new_value:
        stmt = stmt.filter(AuditLog.new_value.like(f"%{new_value}%"))
    if reason:
        stmt = stmt.filter(AuditLog.reason.like(f"%{reason}%"))
    return stmt.order_by(AuditLog.id.desc())
