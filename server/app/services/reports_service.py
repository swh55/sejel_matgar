"""تقارير إحصائية مباشرة من قاعدة البيانات."""
from __future__ import annotations

from sqlalchemy import func

from .. import models
from .. import database


def summary() -> dict:
    if database.SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    db = database.SessionLocal()
    try:
        total = db.query(func.count(models.Store.id)).scalar() or 0
        active = db.query(func.count(models.Store.id)).filter(models.Store.is_active == 1).scalar() or 0
        inactive = total - active

        by_type_rows = (
            db.query(models.Store.store_type, func.count(models.Store.id))
            .group_by(models.Store.store_type)
            .all()
        )
        by_type = {row[0] or "غير محدد": row[1] for row in by_type_rows}

        def flag_count(field: str) -> int:
            return db.query(func.count(models.Store.id)).filter(getattr(models.Store, field) != "").scalar() or 0

        none_flags = db.query(func.count(models.Store.id)).filter(
            models.Store.insurance_norm == "",
            models.Store.benefit_norm == "",
            models.Store.seizure_norm == "",
            models.Store.lawsuit_indicators_norm == "",
            models.Store.other_flags_norm == "",
        ).scalar() or 0

        employees = db.query(func.count(models.Employee.id)).scalar() or 0
        pending_corrections = (
            db.query(func.count(models.CorrectionRequest.id))
            .filter(models.CorrectionRequest.status == "pending")
            .scalar() or 0
        )
        return {
            "total_stores": total,
            "active_stores": active,
            "inactive_stores": inactive,
            "by_store_type": by_type,
            "flags": {
                "seizure": flag_count("seizure"),
                "insurance": flag_count("insurance"),
                "benefit": flag_count("benefit"),
                "lawsuit": flag_count("lawsuit_indicators"),
                "other": flag_count("other_flags"),
                "none": none_flags,
            },
            "employees": employees,
            "pending_corrections": pending_corrections,
        }
    finally:
        db.close()


def created_in_period(date_from: str, date_to: str) -> int:
    if database.SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    db = database.SessionLocal()
    try:
        end = date_to + " 23:59:59" if len(date_to) == 10 else date_to
        return db.query(func.count(models.Store.id)).filter(
            models.Store.created_at >= date_from,
            models.Store.created_at <= end,
        ).scalar() or 0
    finally:
        db.close()


def employee_activity() -> list[dict]:
    if database.SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    db = database.SessionLocal()
    try:
        rows = (
            db.query(
                models.AuditLog.employee_name,
                models.AuditLog.action,
                func.count(models.AuditLog.id),
            )
            .group_by(models.AuditLog.employee_name, models.AuditLog.action)
            .order_by(models.AuditLog.employee_name.asc())
            .all()
        )
        return [
            {"employee_name": r[0], "action": r[1], "count": r[2]}
            for r in rows
        ]
    finally:
        db.close()


def login_log(limit: int = 500) -> list[dict]:
    if database.SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    db = database.SessionLocal()
    try:
        rows = (
            db.query(models.AuditLog)
            .filter(models.AuditLog.action.in_(("login", "login_failed", "logout")))
            .order_by(models.AuditLog.id.desc())
            .limit(limit)
            .all()
        )
        from .audit_service import serialize
        return [serialize(x) for x in rows]
    finally:
        db.close()


def rejected_attempts(limit: int = 500) -> list[dict]:
    if database.SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    db = database.SessionLocal()
    try:
        rows = (
            db.query(models.AuditLog)
            .filter(models.AuditLog.action.in_((
                "blocked_delete", "blocked_identity_edit", "blocked_duplicate",
                "permission_denied", "login_failed",
            )))
            .order_by(models.AuditLog.id.desc())
            .limit(limit)
            .all()
        )
        from .audit_service import serialize
        return [serialize(x) for x in rows]
    finally:
        db.close()
