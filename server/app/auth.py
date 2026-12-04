"""المصادقة والجلسات: دخول، قفل، تغيير كلمة مرور، إبطال جلسة."""
from __future__ import annotations

import math
from datetime import datetime

from fastapi import Depends, HTTPException, Request
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import config, models
from .database import get_db
from .permissions import ROLE_LABELS
from .services import audit_service
from .utils.security import (
    future_timestamp,
    generate_token,
    hash_password,
    hash_token,
    now_str,
    session_expiry,
    token_is_well_formed,
    verify_password,
)
from .utils.validators import validate_password


def _client_meta(request: Request | None) -> tuple[str | None, str | None]:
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


def _locked_minutes(employee: models.Employee) -> int:
    if not employee.locked_until:
        return 0
    try:
        until = datetime.strptime(employee.locked_until, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return 0
    delta = (until - datetime.now()).total_seconds()
    return max(0, math.ceil(delta / 60))


def employee_public(employee: models.Employee) -> dict:
    return {
        "id": employee.id,
        "username": employee.username,
        "full_name": employee.full_name,
        "role": employee.role,
        "role_label": ROLE_LABELS.get(employee.role, employee.role),
        "must_change": bool(employee.must_change),
        "is_active": bool(employee.is_active),
        "last_login_at": employee.last_login_at,
        "failed_attempts": employee.failed_attempts,
        "locked_until": employee.locked_until,
    }


def login(db: Session, username: str, password: str, request: Request | None = None) -> dict:
    """يعيد dict يحوي token أو error. يرفع HTTPException عند الفشل."""
    username = (username or "").strip()
    employee = (
        db.query(models.Employee)
        .filter(func.lower(models.Employee.username) == username.lower())
        .first()
    )
    if employee is None:
        audit_service.log(
            db, None, "login_failed", table_name="employees",
            reason=f"اسم مستخدم غير موجود: {username}", request=request,
        )
        db.commit()
        raise HTTPException(status_code=401, detail="اسم المستخدم أو كلمة المرور غير صحيحة")

    minutes = _locked_minutes(employee)
    if minutes > 0:
        audit_service.log(
            db, employee, "login_failed", table_name="employees",
            reason=f"محاولة دخول أثناء قفل الحساب ({minutes} دقيقة متبقية)", request=request,
        )
        db.commit()
        raise HTTPException(
            status_code=423,
            detail=f"الحساب مقفل مؤقتًا. يمكنك المحاولة بعد {minutes} دقيقة",
        )

    if not employee.is_active:
        audit_service.log(
            db, employee, "login_failed", table_name="employees",
            reason="الحساب معطّل", request=request,
        )
        db.commit()
        raise HTTPException(status_code=403, detail="الحساب معطّل — راجع المدير")

    if not verify_password(employee.password_hash, password or ""):
        employee.failed_attempts = (employee.failed_attempts or 0) + 1
        locked = False
        if employee.failed_attempts >= config.MAX_FAILED_ATTEMPTS:
            employee.locked_until = future_timestamp(config.LOCK_MINUTES)
            employee.failed_attempts = 0
            locked = True
        audit_service.log(
            db, employee, "login_failed", table_name="employees",
            reason="كلمة مرور خاطئة" + (" — تم قفل الحساب 15 دقيقة" if locked else ""),
            request=request,
        )
        db.commit()
        if locked:
            raise HTTPException(
                status_code=423,
                detail=f"تم قفل الحساب لمدة {config.LOCK_MINUTES} دقيقة بسبب تكرار محاولات الدخول الفاشلة",
            )
        remaining = config.MAX_FAILED_ATTEMPTS - employee.failed_attempts
        raise HTTPException(
            status_code=401,
            detail=f"كلمة المرور غير صحيحة. متبقٍ {remaining} محاولات قبل قفل الحساب",
        )

    # نجاح الدخول
    employee.failed_attempts = 0
    employee.locked_until = None
    employee.last_login_at = now_str()
    employee.updated_at = now_str()
    db.flush()

    token = generate_token()
    ip, ua = _client_meta(request)
    db.add(models.Session(
        token_hash=hash_token(token),
        employee_id=employee.id,
        created_at=now_str(),
        expires_at=session_expiry(),
        ip_address=ip,
        user_agent=ua,
    ))
    audit_service.log(
        db, employee, "login", table_name="employees",
        reason="تسجيل دخول ناجح", request=request,
    )
    db.flush()
    return {
        "token": token,
        "employee": employee_public(employee),
        "must_change": bool(employee.must_change),
        "registry": {"id": config.REGISTRY_ID, "name": config.REGISTRY_NAME},
    }


def logout(db: Session, employee: models.Employee, request: Request | None = None) -> None:
    auth = request.headers.get("authorization", "") if request else ""
    token = auth[7:] if auth.lower().startswith("bearer ") else ""
    if token:
        db.query(models.Session).filter(
            models.Session.token_hash == hash_token(token)
        ).update({models.Session.revoked_at: now_str()})
    audit_service.log(db, employee, "logout", table_name="employees", reason="تسجيل خروج", request=request)


def change_password(
    db: Session,
    employee: models.Employee,
    current_password: str,
    new_password: str,
    request: Request | None = None,
) -> str:
    if not verify_password(employee.password_hash, current_password):
        audit_service.log(
            db, employee, "permission_denied", table_name="employees",
            reason="محاولة تغيير كلمة مرور بكلمة مرور حالية خاطئة", request=request,
        )
        db.commit()
        raise HTTPException(status_code=400, detail="كلمة المرور الحالية غير صحيحة")

    errors = validate_password(new_password)
    if errors:
        raise HTTPException(status_code=400, detail=" ".join(errors))

    employee.password_hash = hash_password(new_password)
    employee.must_change = 0
    employee.updated_at = now_str()
    # إبطال كل الجلسات القديمة ثم إنشاء جلسة جديدة للطلب الحالي
    db.query(models.Session).filter(
        models.Session.employee_id == employee.id,
        models.Session.revoked_at.is_(None),
    ).update({models.Session.revoked_at: now_str()})

    token = generate_token()
    ip, ua = _client_meta(request)
    db.add(models.Session(
        token_hash=hash_token(token),
        employee_id=employee.id,
        created_at=now_str(),
        expires_at=session_expiry(),
        ip_address=ip,
        user_agent=ua,
    ))
    audit_service.log(
        db, employee, "password_change", table_name="employees",
        reason="تغيير كلمة المرور", request=request,
    )
    db.flush()
    return token


def get_current_employee(request: Request, db: Session = Depends(get_db)) -> models.Employee:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="يجب تسجيل الدخول أولًا")
    token = auth[7:].strip()
    if not token_is_well_formed(token):
        raise HTTPException(status_code=401, detail="جلسة غير صالحة")
    session = (
        db.query(models.Session)
        .filter(models.Session.token_hash == hash_token(token))
        .first()
    )
    if session is None or session.revoked_at is not None:
        raise HTTPException(status_code=401, detail="انتهت الجلسة — سجّل الدخول مجددًا")
    if session.expires_at <= now_str():
        raise HTTPException(status_code=401, detail="انتهت صلاحية الجلسة — سجّل الدخول مجددًا")
    employee = db.query(models.Employee).filter(models.Employee.id == session.employee_id).first()
    if employee is None or not employee.is_active:
        raise HTTPException(status_code=401, detail="الحساب غير متاح")
    request.state.session = session
    request.state.employee = employee
    request.state.db = db
    return employee
