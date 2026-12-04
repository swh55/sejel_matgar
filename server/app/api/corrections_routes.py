"""مسارات طلبات تصحيح الهوية."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from ..auth import get_current_employee
from ..database import write_session
from ..schemas import CorrectionRequestCreate, CorrectionReviewRequest
from ..services import correction_service

router = APIRouter(prefix="/api/correction-requests", tags=["تصحيح الهوية"])


@router.get("")
def list_requests(
    request: Request,
    employee=Depends(get_current_employee),
    status: str = Query("pending"),
    store_id: int | None = None,
):
    return {"items": correction_service.list_requests(request.state.db, employee, status or None, store_id)}


@router.post("")
def create(payload: CorrectionRequestCreate, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return correction_service.create_request(db, employee, payload.model_dump(), request)


@router.post("/{request_id}/approve")
def approve(request_id: int, payload: CorrectionReviewRequest, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return correction_service.approve_request(db, employee, request_id, payload.note, request)


@router.post("/{request_id}/reject")
def reject(request_id: int, payload: CorrectionReviewRequest, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return correction_service.reject_request(db, employee, request_id, payload.note, request)
