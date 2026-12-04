"""مسارات إدارة الموظفين — للمدير فقط."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..auth import get_current_employee
from ..database import write_session
from ..schemas import EmployeeCreate, PasswordResetRequest
from ..services import employees_service

router = APIRouter(prefix="/api/employees", tags=["الموظفون"])


@router.get("")
def list_employees(request: Request, employee=Depends(get_current_employee)):
    return {"items": employees_service.list_employees(request.state.db, employee, request)}


@router.post("")
def create(payload: EmployeeCreate, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return employees_service.create_employee(db, employee, payload.model_dump(), request)


@router.post("/{target_id}/activate")
def activate(target_id: int, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return employees_service.set_active(db, employee, target_id, True, request)


@router.post("/{target_id}/deactivate")
def deactivate(target_id: int, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return employees_service.set_active(db, employee, target_id, False, request)


@router.post("/{target_id}/reset-password")
def reset_password(target_id: int, payload: PasswordResetRequest, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return employees_service.reset_password(db, employee, target_id, payload.new_password, request)


@router.post("/{target_id}/force-change")
def force_change(target_id: int, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return employees_service.force_change(db, employee, target_id, request)


@router.post("/{target_id}/unlock")
def unlock(target_id: int, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return employees_service.unlock(db, employee, target_id, request)


@router.get("/{target_id}/activity")
def activity(target_id: int, request: Request, employee=Depends(get_current_employee)):
    return employees_service.employee_activity(request.state.db, employee, target_id, request)
