"""مسارات المصادقة."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from .. import auth, config
from ..auth import get_current_employee
from ..database import write_session
from ..schemas import LoginRequest, PasswordChangeRequest

router = APIRouter(prefix="/api/auth", tags=["المصادقة"])


@router.post("/login")
def login(payload: LoginRequest, request: Request):
    with write_session() as db:
        result = auth.login(db, payload.username, payload.password, request)
    return result


@router.post("/change-password")
def change_password(payload: PasswordChangeRequest, request: Request, employee=Depends(get_current_employee)):
    from .. import models
    with write_session() as db:
        fresh = db.query(models.Employee).filter(models.Employee.id == employee.id).first()
        if fresh is None:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="الموظف غير موجود")
        token = auth.change_password(db, fresh, payload.current_password, payload.new_password, request)
    return {"token": token, "message": "تم تغيير كلمة المرور بنجاح"}


@router.post("/logout")
def logout(request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        auth.logout(db, employee, request)
    return {"message": "تم تسجيل الخروج"}


@router.get("/me")
def me(employee=Depends(get_current_employee)):
    return {
        "employee": auth.employee_public(employee),
        "registry": {"id": config.REGISTRY_ID, "name": config.REGISTRY_NAME},
        "server_time": auth.now_str(),
    }
