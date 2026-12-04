"""مسارات التقارير."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from ..auth import get_current_employee
from ..permissions import ensure
from ..services import reports_service

router = APIRouter(prefix="/api/reports", tags=["التقارير"])


@router.get("/summary")
def summary(request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "view_reports", request.state.db, request)
    return reports_service.summary()


@router.get("/created")
def created(
    request: Request,
    employee=Depends(get_current_employee),
    date_from: str = Query(...),
    date_to: str = Query(...),
):
    ensure(employee, "view_reports", request.state.db, request)
    return {"count": reports_service.created_in_period(date_from, date_to)}


@router.get("/employee-activity")
def employee_activity(request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "view_reports", request.state.db, request)
    return {"items": reports_service.employee_activity()}


@router.get("/login-log")
def login_log(request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "manage_employees", request.state.db, request)
    return {"items": reports_service.login_log()}


@router.get("/rejected")
def rejected(request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "view_audit", request.state.db, request)
    return {"items": reports_service.rejected_attempts()}
