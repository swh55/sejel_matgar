"""مسارات سجل التغييرات وسجل الوصول."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from .. import config
from ..auth import get_current_employee
from ..permissions import ensure
from ..services import audit_service, export_service

router = APIRouter(prefix="/api", tags=["السجلات"])


@router.get("/audit")
def list_audit(
    request: Request,
    employee=Depends(get_current_employee),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    date_from: str = "",
    date_to: str = "",
    employee_id: int | None = None,
    employee_name: str = "",
    store_id: int | None = None,
    store_number: str = "",
    action: str = "",
    field: str = "",
    old_value: str = "",
    new_value: str = "",
    reason: str = "",
):
    db = request.state.db
    ensure(employee, "view_audit", db, request)
    stmt = audit_service.query_audit(
        db, employee,
        date_from=date_from or None, date_to=date_to or None,
        employee_id=employee_id, employee_name=employee_name or None, store_id=store_id,
        store_number=store_number or None, action=action or None,
        field=field or None, old_value=old_value or None,
        new_value=new_value or None, reason=reason or None,
    )
    if stmt is None:
        return {"items": [], "total": 0, "page": page, "page_size": page_size, "pages": 1}
    total = stmt.count()
    rows = stmt.offset((page - 1) * page_size).limit(page_size).all()
    audit_service.log_access(
        db, employee, "view_audit", target_type="audit",
        registry_id=config.REGISTRY_ID, request=request,
    )
    db.commit()
    return {
        "items": [audit_service.serialize(x) for x in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/audit/export")
def export_audit(
    request: Request,
    employee=Depends(get_current_employee),
    format: str = "xlsx",
    date_from: str = "",
    date_to: str = "",
    employee_id: int | None = None,
    employee_name: str = "",
    store_id: int | None = None,
    store_number: str = "",
    action: str = "",
    field: str = "",
    old_value: str = "",
    new_value: str = "",
    reason: str = "",
):
    db = request.state.db
    ensure(employee, "export_audit", db, request)
    stmt = audit_service.query_audit(
        db, employee,
        date_from=date_from or None, date_to=date_to or None,
        employee_id=employee_id, employee_name=employee_name or None, store_id=store_id,
        store_number=store_number or None, action=action or None,
        field=field or None, old_value=old_value or None,
        new_value=new_value or None, reason=reason or None,
    )
    rows = [] if stmt is None else [audit_service.serialize(x) for x in stmt.limit(config.MAX_EXPORT_ROWS).all()]
    if format.lower() == "csv":
        content = export_service.build_audit_csv(rows)
        media_type = "text/csv; charset=utf-8"
        filename = export_service.export_filename("audit_log", "csv")
    else:
        content = export_service.build_audit_workbook(rows)
        media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = export_service.export_filename("audit_log", "xlsx")

    audit_service.log(
        db, employee, "export", table_name="audit_log",
        reason=f"تصدير سجل التغييرات ({len(rows)} سطرًا)", request=request,
    )
    audit_service.log_access(
        db, employee, "export_audit", target_type="audit",
        registry_id=config.REGISTRY_ID, request=request,
    )
    db.commit()
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/access-log")
def list_access_log(
    request: Request,
    employee=Depends(get_current_employee),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    action: str = "",
):
    from .. import models
    db = request.state.db
    ensure(employee, "manage_employees", db, request)
    stmt = db.query(models.AccessLog)
    if action:
        stmt = stmt.filter(models.AccessLog.action == action)
    total = stmt.count()
    rows = stmt.order_by(models.AccessLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "items": [{
            "id": x.id, "occurred_at": x.occurred_at, "employee_name": x.employee_name,
            "action": x.action, "target_type": x.target_type, "target_id": x.target_id,
            "store_number": x.store_number, "query_json": x.query_json,
            "ip_address": x.ip_address, "user_agent": x.user_agent,
        } for x in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
