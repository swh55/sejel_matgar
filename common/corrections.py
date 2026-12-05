"""مسار تصحيح الهوية المعتمد: طلب، اعتماد برمنح لمرة واحدة، رفض."""
from __future__ import annotations

import sqlite3

from .audit import log
from .config import GRANT_MINUTES
from .errors import ServiceError
from .fingerprint import compute_fingerprint
from .permissions import ensure
from .security import future_timestamp, now_str
from .stores import IDENTITY_FIELDS

CORRECTABLE_FIELDS = tuple(f for f in IDENTITY_FIELDS if f != "store_number")


def _public(row: dict) -> dict:
    data = dict(row)
    return data


def create_request(svc, payload: dict) -> dict:
    ensure(svc, "request_correction")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (payload.get("store_id"),))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")

    field_name = payload.get("field_name") or "address"
    if field_name not in CORRECTABLE_FIELDS:
        raise ServiceError(422, "هذا الحقل غير قابل للتصحيح عبر هذا المسار")
    proposed = str(payload.get("proposed_value") or "")
    reason = str(payload.get("reason") or "").strip()
    if not proposed.strip():
        raise ServiceError(422, "القيمة المقترحة إلزامية")
    if len(reason) < 3:
        raise ServiceError(422, "سبب التصحيح إلزامي")
    old_value = str(store[field_name] or "")
    if proposed == old_value:
        raise ServiceError(422, "القيمة المقترحة مطابقة للقيمة الحالية")

    with svc.db.write() as conn:
        cursor = conn.execute(
            """INSERT INTO correction_requests
               (store_id, store_number, registry_id, field_name, old_value_snapshot,
                proposed_value, reason, requested_by, requested_at, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')""",
            (store["id"], str(store["store_number"]), store["registry_id"], field_name,
             old_value, proposed, reason, svc.employee["id"], now_str()),
        )
        request_id = cursor.lastrowid
        log(conn, svc.employee, "correction_request_created", table_name="correction_requests",
            store_id=store["id"], store_number=store["store_number"], registry_id=store["registry_id"],
            field=field_name, old_value=old_value, new_value=proposed, reason=reason,
            machine=svc.machine_name, app=svc.app_name, details={"request_id": request_id})

    row = svc.db.one("SELECT * FROM correction_requests WHERE id = ?", (request_id,))
    return {"request": _public(row)}


def for_store(svc, store_id: int) -> dict:
    """طلبات التصحيح الخاصة بمتجر واحد — لصفحة المتجر."""
    rows = svc.db.query(
        """SELECT cr.*, e.full_name AS requested_by_name, r.full_name AS reviewed_by_name
           FROM correction_requests cr
           LEFT JOIN employees e ON e.id = cr.requested_by
           LEFT JOIN employees r ON r.id = cr.reviewed_by
           WHERE cr.store_id = ? ORDER BY cr.id DESC LIMIT 200""",
        (store_id,),
    )
    return {"items": rows}


def list_requests(svc, status: str = "pending") -> dict:
    ensure(svc, "review_correction")
    rows = svc.db.query(
        """SELECT cr.*, e.full_name AS requested_by_name, r.full_name AS reviewed_by_name
           FROM correction_requests cr
           LEFT JOIN employees e ON e.id = cr.requested_by
           LEFT JOIN employees r ON r.id = cr.reviewed_by
           WHERE cr.status = ? ORDER BY cr.id DESC LIMIT 500""",
        (status,),
    )
    return {"items": rows}


def approve_request(svc, request_id: int, note: str = "") -> dict:
    ensure(svc, "review_correction")
    req = svc.db.one("SELECT * FROM correction_requests WHERE id = ?", (request_id,))
    if req is None:
        raise ServiceError(404, "طلب التصحيح غير موجود")
    if req["status"] != "pending":
        raise ServiceError(400, "تمت مراجعة الطلب مسبقًا")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (req["store_id"],))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")

    current_value = str(store[req["field_name"]] or "")
    if current_value != req["old_value_snapshot"]:
        raise ServiceError(409, "قيمة الحقل تغيّرت بعد تقديم الطلب — يُرجى المراجعة")

    new_fingerprint = store["location_fingerprint"]
    if req["field_name"] != "address":
        new_fingerprint = compute_fingerprint({**store, req["field_name"]: req["proposed_value"]})
    expires = future_timestamp(GRANT_MINUTES)

    try:
        with svc.db.write() as conn:
            cursor = conn.execute(
                """INSERT INTO identity_correction_grants
                   (store_id, request_id, approved_by, reason, expires_at, used, created_at)
                   VALUES (?, ?, ?, ?, ?, 0, ?)""",
                (store["id"], req["id"], svc.employee["id"], req["reason"], expires, now_str()),
            )
            grant_id = cursor.lastrowid
            conn.execute(
                """UPDATE stores SET {} = ?, location_fingerprint = ?, updated_at = ?,
                   row_version = row_version + 1 WHERE id = ?""".format(req["field_name"]),
                (req["proposed_value"], new_fingerprint, now_str(), store["id"]),
            )
            if req["field_name"] != "address":
                from .stores import compose_address

                new_address = compose_address({**store, req["field_name"]: req["proposed_value"]})
                if new_address and new_address != str(store["address"] or ""):
                    conn.execute("UPDATE stores SET address = ? WHERE id = ?", (new_address, store["id"]))
                    log(conn, svc.employee, "update", table_name="stores", store_id=store["id"],
                        store_number=store["store_number"], field="address",
                        old_value=store["address"], new_value=new_address,
                        reason="تحديث العنوان تبعًا لتصحيح حقل الهوية",
                        machine=svc.machine_name, app=svc.app_name)
            conn.execute("UPDATE identity_correction_grants SET used = 1 WHERE id = ?", (grant_id,))
            conn.execute(
                """UPDATE correction_requests SET status = 'approved', reviewed_by = ?,
                   reviewed_at = ?, review_note = ? WHERE id = ?""",
                (svc.employee["id"], now_str(), note or "", req["id"]),
            )
            log(conn, svc.employee, "correction", table_name="stores", store_id=store["id"],
                store_number=store["store_number"], registry_id=store["registry_id"],
                field=req["field_name"], old_value=current_value, new_value=req["proposed_value"],
                reason=req["reason"], machine=svc.machine_name, app=svc.app_name,
                details={
                    "request_id": req["id"],
                    "requested_by": req["requested_by"],
                    "approved_by": svc.employee["id"],
                    "grant_id": grant_id,
                    "review_note": note or "",
                })
            log(conn, svc.employee, "correction_request_approved", table_name="correction_requests",
                store_id=store["id"], store_number=store["store_number"], field=req["field_name"],
                old_value=current_value, new_value=req["proposed_value"], reason=note or req["reason"],
                machine=svc.machine_name, app=svc.app_name, details={"request_id": req["id"]})
    except sqlite3.IntegrityError as exc:
        raise ServiceError(409, "تعذّر تنفيذ التصحيح: القيمة الجديدة تتعارض مع قيد قاعدة البيانات (تكرار بصمة أو رقم)") from exc

    updated_req = svc.db.one("SELECT * FROM correction_requests WHERE id = ?", (request_id,))
    updated_store = svc.db.one("SELECT * FROM stores WHERE id = ?", (store["id"],))
    return {"request": _public(updated_req), "store": updated_store}


def reject_request(svc, request_id: int, note: str = "") -> dict:
    ensure(svc, "review_correction")
    req = svc.db.one("SELECT * FROM correction_requests WHERE id = ?", (request_id,))
    if req is None:
        raise ServiceError(404, "طلب التصحيح غير موجود")
    if req["status"] != "pending":
        raise ServiceError(400, "تمت مراجعة الطلب مسبقًا")

    with svc.db.write() as conn:
        conn.execute(
            """UPDATE correction_requests SET status = 'rejected', reviewed_by = ?,
               reviewed_at = ?, review_note = ? WHERE id = ?""",
            (svc.employee["id"], now_str(), note or "", request_id),
        )
        log(conn, svc.employee, "correction_request_rejected", table_name="correction_requests",
            store_id=req["store_id"], store_number=req["store_number"], field=req["field_name"],
            old_value=req["old_value_snapshot"], new_value=req["proposed_value"],
            reason=note or req["reason"], machine=svc.machine_name, app=svc.app_name,
            details={"request_id": request_id})

    row = svc.db.one("SELECT * FROM correction_requests WHERE id = ?", (request_id,))
    return {"request": _public(row)}
