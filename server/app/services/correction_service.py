"""مسار تصحيح الهوية المعتمد: طلب، اعتماد، رفض، منح لمرة واحدة."""
from __future__ import annotations

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from .. import config, models
from ..permissions import ensure
from ..utils.fingerprints import compute_fingerprint
from ..utils.security import future_timestamp, now_str
from . import audit_service
from .stores_service import IDENTITY_FIELDS, store_to_dict

CORRECTABLE_FIELDS = tuple(f for f in IDENTITY_FIELDS if f != "store_number")


def _serialize(req: models.CorrectionRequest) -> dict:
    return {
        "id": req.id,
        "store_id": req.store_id,
        "store_number": req.store_number,
        "registry_id": req.registry_id,
        "field_name": req.field_name,
        "old_value_snapshot": req.old_value_snapshot,
        "proposed_value": req.proposed_value,
        "reason": req.reason,
        "requested_by": req.requested_by,
        "requested_at": req.requested_at,
        "status": req.status,
        "reviewed_by": req.reviewed_by,
        "reviewed_at": req.reviewed_at,
        "review_note": req.review_note,
    }


def create_request(db: Session, employee, payload: dict, request: Request | None = None) -> dict:
    ensure(employee, "request_correction", db, request)
    store = db.query(models.Store).filter(models.Store.id == payload.get("store_id")).first()
    if store is None:
        raise HTTPException(status_code=404, detail="المتجر غير موجود")

    field_name = payload.get("field_name") or "address"
    if field_name not in CORRECTABLE_FIELDS:
        raise HTTPException(status_code=422, detail="هذا الحقل غير قابل للتصحيح عبر هذا المسار")
    proposed = str(payload.get("proposed_value") or "")
    reason = str(payload.get("reason") or "").strip()
    if not proposed.strip():
        raise HTTPException(status_code=422, detail="القيمة المقترحة إلزامية")
    if len(reason) < 3:
        raise HTTPException(status_code=422, detail="سبب التصحيح إلزامي")
    old_value = str(getattr(store, field_name) or "")
    if proposed == old_value:
        raise HTTPException(status_code=422, detail="القيمة المقترحة مطابقة للقيمة الحالية")

    req = models.CorrectionRequest(
        store_id=store.id,
        store_number=str(store.store_number),
        registry_id=store.registry_id,
        field_name=field_name,
        old_value_snapshot=old_value,
        proposed_value=proposed,
        reason=reason,
        requested_by=employee.id,
        requested_at=now_str(),
        status="pending",
    )
    db.add(req)
    db.flush()
    audit_service.log(
        db, employee, "correction_request_created", table_name="correction_requests",
        store_id=store.id, store_number=store.store_number, registry_id=store.registry_id,
        field=field_name, old_value=old_value, new_value=proposed, reason=reason,
        request=request, details={"request_id": req.id},
    )
    db.flush()
    return {"request": _serialize(req)}


def list_requests(db: Session, employee, status: str | None = None, store_id: int | None = None) -> list[dict]:
    if store_id is None:
        ensure(employee, "review_correction", db, None)
    stmt = db.query(models.CorrectionRequest)
    if status:
        stmt = stmt.filter(models.CorrectionRequest.status == status)
    if store_id:
        stmt = stmt.filter(models.CorrectionRequest.store_id == store_id)
    rows = stmt.order_by(models.CorrectionRequest.id.desc()).limit(500).all()
    return [_serialize(x) for x in rows]


def approve_request(db: Session, employee, request_id: int, note: str = "", request: Request | None = None) -> dict:
    ensure(employee, "review_correction", db, request)
    req = db.query(models.CorrectionRequest).filter(models.CorrectionRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="طلب التصحيح غير موجود")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail="تمت مراجعة الطلب مسبقًا")
    store = db.query(models.Store).filter(models.Store.id == req.store_id).first()
    if store is None:
        raise HTTPException(status_code=404, detail="المتجر غير موجود")

    current_value = str(getattr(store, req.field_name) or "")
    if current_value != req.old_value_snapshot:
        raise HTTPException(status_code=409, detail="قيمة الحقل تغيّرت بعد تقديم الطلب — يُرجى المراجعة")

    grant = models.IdentityCorrectionGrant(
        store_id=store.id,
        request_id=req.id,
        approved_by=employee.id,
        reason=req.reason,
        expires_at=future_timestamp(config.GRANT_MINUTES),
        used=0,
        created_at=now_str(),
    )
    db.add(grant)
    db.flush()

    old_value = current_value
    setattr(store, req.field_name, req.proposed_value)
    store.updated_at = now_str()
    store.row_version += 1
    if req.field_name != "address":
        store.location_fingerprint = compute_fingerprint(store_to_dict(store))
    try:
        db.flush()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="تعذّر تنفيذ التصحيح: القيمة الجديدة تتعارض مع قيد قاعدة البيانات (تكرار بصمة أو رقم)",
        ) from exc

    grant.used = 1
    req.status = "approved"
    req.reviewed_by = employee.id
    req.reviewed_at = now_str()
    req.review_note = note or ""
    db.flush()

    audit_service.log(
        db, employee, "correction", table_name="stores", store_id=store.id,
        store_number=store.store_number, registry_id=store.registry_id,
        field=req.field_name, old_value=old_value, new_value=req.proposed_value,
        reason=req.reason, request=request,
        details={
            "request_id": req.id,
            "requested_by": req.requested_by,
            "approved_by": employee.id,
            "grant_id": grant.id,
            "review_note": note or "",
        },
    )
    audit_service.log(
        db, employee, "correction_request_approved", table_name="correction_requests",
        store_id=store.id, store_number=store.store_number, field=req.field_name,
        old_value=old_value, new_value=req.proposed_value, reason=note or req.reason,
        request=request, details={"request_id": req.id},
    )
    db.flush()
    return {"request": _serialize(req), "store": store_to_dict(store)}


def reject_request(db: Session, employee, request_id: int, note: str = "", request: Request | None = None) -> dict:
    ensure(employee, "review_correction", db, request)
    req = db.query(models.CorrectionRequest).filter(models.CorrectionRequest.id == request_id).first()
    if req is None:
        raise HTTPException(status_code=404, detail="طلب التصحيح غير موجود")
    if req.status != "pending":
        raise HTTPException(status_code=400, detail="تمت مراجعة الطلب مسبقًا")
    req.status = "rejected"
    req.reviewed_by = employee.id
    req.reviewed_at = now_str()
    req.review_note = note or ""
    db.flush()
    audit_service.log(
        db, employee, "correction_request_rejected", table_name="correction_requests",
        store_id=req.store_id, store_number=req.store_number, field=req.field_name,
        old_value=req.old_value_snapshot, new_value=req.proposed_value,
        reason=note or req.reason, request=request, details={"request_id": req.id},
    )
    db.flush()
    return {"request": _serialize(req)}
