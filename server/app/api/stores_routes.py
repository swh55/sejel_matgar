"""مسارات المتاجر."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request

from .. import auth
from ..auth import get_current_employee
from ..database import write_session
from ..permissions import ensure
from ..schemas import DeactivateRequest, StoreCreate, StoreUpdate
from ..services import audit_service, correction_service, stores_service

router = APIRouter(prefix="/api/stores", tags=["المتاجر"])


@router.get("")
def search(
    request: Request,
    employee=Depends(get_current_employee),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = "store_number",
    sort_dir: str = "asc",
    store_number: str = "",
    owner: str = "",
    investors: str = "",
    address: str = "",
    commercial_register_number: str = "",
    notes: str = "",
    flags: str = "",
    store_type: str = "",
    status: str = "active",
    date_from: str = "",
    date_to: str = "",
    real_estate_area: str = "",
    governorate: str = "",
):
    filters = {
        "page": page, "page_size": page_size, "sort_by": sort_by, "sort_dir": sort_dir,
        "store_number": store_number, "owner": owner, "investors": investors,
        "address": address, "commercial_register_number": commercial_register_number,
        "notes": notes, "flags": flags, "store_type": store_type, "status": status,
        "date_from": date_from, "date_to": date_to,
        "real_estate_area": real_estate_area, "governorate": governorate,
    }
    return stores_service.search_stores(request.state.db, employee, filters, request)


@router.post("/duplicate-check")
def duplicate_check(payload: StoreCreate, request: Request, employee=Depends(get_current_employee)):
    db = request.state.db
    ensure(employee, "create_store", db, request)
    return stores_service.duplicate_check(db, payload.model_dump())


@router.get("/export")
def export_search(
    request: Request,
    employee=Depends(get_current_employee),
    store_number: str = "",
    owner: str = "",
    investors: str = "",
    address: str = "",
    commercial_register_number: str = "",
    notes: str = "",
    flags: str = "",
    store_type: str = "",
    status: str = "active",
    date_from: str = "",
    date_to: str = "",
    real_estate_area: str = "",
    governorate: str = "",
):
    from fastapi.responses import Response

    from .. import config
    from ..services import export_service

    db = request.state.db
    ensure(employee, "export_search", db, request)
    filters = {
        "store_number": store_number, "owner": owner, "investors": investors,
        "address": address, "commercial_register_number": commercial_register_number,
        "notes": notes, "flags": flags, "store_type": store_type, "status": status,
        "date_from": date_from, "date_to": date_to,
        "real_estate_area": real_estate_area, "governorate": governorate,
    }
    stores = stores_service.list_for_export(db, employee, filters)
    content = export_service.build_stores_workbook(stores)
    audit_service.log(
        db, employee, "export", table_name="stores",
        reason=f"تصدير نتائج البحث ({len(stores)} سجلًا)", request=request,
    )
    audit_service.log_access(
        db, employee, "export_search", target_type="store",
        registry_id=config.REGISTRY_ID, request=request,
    )
    db.commit()
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{export_service.export_filename("stores_export", "xlsx")}"'},
    )


@router.post("")
def create(payload: StoreCreate, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return stores_service.create_store(db, employee, payload.model_dump(), request)


@router.get("/{store_id}")
def get_store(store_id: int, request: Request, employee=Depends(get_current_employee)):
    return stores_service.get_store(request.state.db, employee, store_id, request)


@router.put("/{store_id}")
def update(store_id: int, payload: StoreUpdate, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return stores_service.update_store(db, employee, store_id, payload.model_dump(), request)


@router.post("/{store_id}/deactivate")
def deactivate(store_id: int, payload: DeactivateRequest, request: Request, employee=Depends(get_current_employee)):
    with write_session() as db:
        return stores_service.deactivate_store(db, employee, store_id, payload.reason, request)


@router.get("/{store_id}/audit")
def store_audit(store_id: int, request: Request, employee=Depends(get_current_employee)):
    db = request.state.db
    ensure(employee, "view_store", db, request)
    stmt = audit_service.query_audit(db, employee, store_id=store_id)
    if stmt is None:
        return {"items": []}
    rows = stmt.limit(500).all()
    return {"items": [audit_service.serialize(x) for x in rows]}


@router.get("/{store_id}/correction-requests")
def store_corrections(store_id: int, request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "view_store", request.state.db, request)
    return {"items": correction_service.list_requests(request.state.db, employee, store_id=store_id)}
