"""إدارة الموظفين: إنشاء، تعطيل، إعادة تعيين كلمة مرور، فتح قفل."""
from __future__ import annotations

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from .. import models
from ..permissions import ROLE_LABELS, ROLES, ensure
from ..utils.security import generate_temp_password, hash_password, now_str
from ..utils.validators import validate_password
from . import audit_service


def _public(emp: models.Employee) -> dict:
    return {
        "id": emp.id,
        "username": emp.username,
        "full_name": emp.full_name,
        "role": emp.role,
        "role_label": ROLE_LABELS.get(emp.role, emp.role),
        "must_change": bool(emp.must_change),
        "is_active": bool(emp.is_active),
        "failed_attempts": emp.failed_attempts,
        "locked_until": emp.locked_until,
        "last_login_at": emp.last_login_at,
        "created_at": emp.created_at,
    }


def list_employees(db: Session, employee, request: Request | None = None) -> list[dict]:
    ensure(employee, "manage_employees", db, request)
    rows = db.query(models.Employee).order_by(models.Employee.id.asc()).all()
    return [_public(x) for x in rows]


def create_employee(db: Session, employee, payload: dict, request: Request | None = None) -> dict:
    ensure(employee, "manage_employees", db, request)
    username = str(payload.get("username") or "").strip()
    full_name = str(payload.get("full_name") or "").strip()
    role = str(payload.get("role") or "").strip()
    if len(username) < 3:
        raise HTTPException(status_code=422, detail="اسم الدخول يجب ألا يقل عن 3 أحرف")
    if len(full_name) < 3:
        raise HTTPException(status_code=422, detail="الاسم الثلاثي إلزامي")
    if role not in ROLES:
        raise HTTPException(status_code=422, detail="الدور غير صالح")
    if db.query(models.Employee).filter(models.Employee.username == username).first():
        raise HTTPException(status_code=409, detail="اسم الدخول مستخدم مسبقًا")

    password = str(payload.get("password") or "").strip()
    if password:
        errors = validate_password(password)
        if errors:
            raise HTTPException(status_code=422, detail=" ".join(errors))
        temp_password = None
    else:
        password = generate_temp_password()
        temp_password = password

    emp = models.Employee(
        username=username,
        full_name=full_name,
        role=role,
        password_hash=hash_password(password),
        must_change=1,
        is_active=1,
        created_at=now_str(),
        updated_at=now_str(),
    )
    db.add(emp)
    db.flush()
    audit_service.log(
        db, employee, "employee_create", table_name="employees", request=request,
        reason=f"إنشاء موظف {full_name} ({username}) بدور {ROLE_LABELS[role]}",
    )
    db.flush()
    result = _public(emp)
    result["temp_password"] = temp_password
    return result


def set_active(db: Session, employee, target_id: int, active: bool, request: Request | None = None) -> dict:
    ensure(employee, "manage_employees", db, request)
    target = db.query(models.Employee).filter(models.Employee.id == target_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="الموظف غير موجود")
    if target.id == employee.id and not active:
        raise HTTPException(status_code=400, detail="لا يمكن تعطيل حسابك الخاص")
    target.is_active = 1 if active else 0
    target.updated_at = now_str()
    if not active:
        # إبطال جلسات الموظف المعطّل
        db.query(models.Session).filter(
            models.Session.employee_id == target.id,
            models.Session.revoked_at.is_(None),
        ).update({models.Session.revoked_at: now_str()})
    db.flush()
    audit_service.log(
        db, employee, "employee_enable" if active else "employee_disable",
        table_name="employees", request=request,
        reason=f"{'تفعيل' if active else 'تعطيل'} الموظف {target.full_name} ({target.username})",
        details={"target_id": target.id},
    )
    db.flush()
    return _public(target)


def reset_password(db: Session, employee, target_id: int, new_password: str = "", request: Request | None = None) -> dict:
    ensure(employee, "manage_employees", db, request)
    target = db.query(models.Employee).filter(models.Employee.id == target_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="الموظف غير موجود")
    if new_password:
        errors = validate_password(new_password)
        if errors:
            raise HTTPException(status_code=422, detail=" ".join(errors))
        temp_password = None
    else:
        new_password = generate_temp_password()
        temp_password = new_password
    target.password_hash = hash_password(new_password)
    target.must_change = 1
    target.failed_attempts = 0
    target.locked_until = None
    target.updated_at = now_str()
    db.query(models.Session).filter(
        models.Session.employee_id == target.id,
        models.Session.revoked_at.is_(None),
    ).update({models.Session.revoked_at: now_str()})
    db.flush()
    audit_service.log(
        db, employee, "password_reset", table_name="employees", request=request,
        reason=f"إعادة تعيين كلمة مرور الموظف {target.full_name}",
        details={"target_id": target.id},
    )
    db.flush()
    result = _public(target)
    result["temp_password"] = temp_password
    return result


def force_change(db: Session, employee, target_id: int, request: Request | None = None) -> dict:
    ensure(employee, "manage_employees", db, request)
    target = db.query(models.Employee).filter(models.Employee.id == target_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="الموظف غير موجود")
    target.must_change = 1
    target.updated_at = now_str()
    db.query(models.Session).filter(
        models.Session.employee_id == target.id,
        models.Session.revoked_at.is_(None),
    ).update({models.Session.revoked_at: now_str()})
    db.flush()
    audit_service.log(
        db, employee, "password_reset", table_name="employees", request=request,
        reason=f"فرض تغيير كلمة المرور للموظف {target.full_name}",
        details={"target_id": target.id},
    )
    db.flush()
    return _public(target)


def unlock(db: Session, employee, target_id: int, request: Request | None = None) -> dict:
    ensure(employee, "manage_employees", db, request)
    target = db.query(models.Employee).filter(models.Employee.id == target_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="الموظف غير موجود")
    target.failed_attempts = 0
    target.locked_until = None
    target.updated_at = now_str()
    db.flush()
    audit_service.log(
        db, employee, "employee_enable", table_name="employees", request=request,
        reason=f"فتح قفل الحساب للموظف {target.full_name}",
        details={"target_id": target.id},
    )
    db.flush()
    return _public(target)


def employee_activity(db: Session, employee, target_id: int, request: Request | None = None) -> dict:
    ensure(employee, "manage_employees", db, request)
    target = db.query(models.Employee).filter(models.Employee.id == target_id).first()
    if target is None:
        raise HTTPException(status_code=404, detail="الموظف غير موجود")
    rows = (
        db.query(models.AuditLog)
        .filter(models.AuditLog.employee_id == target.id)
        .order_by(models.AuditLog.id.desc())
        .limit(200)
        .all()
    )
    failed = [x for x in rows if x.action == "login_failed"]
    return {
        "employee": _public(target),
        "audit": [audit_service.serialize(x) for x in rows],
        "failed_login_count": len(failed),
    }
