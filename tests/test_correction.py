from __future__ import annotations

import sqlite3

import pytest

from common.errors import ServiceError

from .conftest import create_store_payload, login


def test_correction_request_and_approval(svc):
    login(svc, "entry")
    store = svc.create_store(create_store_payload(store_number="2201"))["store"]

    created = svc.create_correction({
        "store_id": store["id"],
        "field_name": "address",
        "proposed_value": "حلب - الشهباء - شارع تشرين - بناء السلام - محل 1 - عنوان مصحح",
        "reason": "خطأ إملائي في العنوان الأصلي",
    })
    request_id = created["request"]["id"]

    svc.logout()
    login(svc, "manager")
    pending = svc.correction_requests("pending")
    assert request_id in {x["id"] for x in pending["items"]}

    approved = svc.approve_correction(request_id, "تم التحقق من الثبوتية")
    assert approved["request"]["status"] == "approved"
    assert "عنوان مصحح" in approved["store"]["address"]

    correction = svc.db.one("SELECT * FROM audit_log WHERE action = 'correction' AND store_id = ?", (store["id"],))
    assert correction is not None
    assert "عنوان مصحح" in correction["new_value"]

    grant = svc.db.one("SELECT * FROM identity_correction_grants WHERE request_id = ?", (request_id,))
    assert grant["used"] == 1

    with pytest.raises(ServiceError) as exc:
        svc.approve_correction(request_id)
    assert exc.value.status == 400


def test_direct_identity_update_fails_after_grant_used(svc):
    login(svc, "entry")
    store = svc.create_store(create_store_payload(store_number="2202"))["store"]
    request_id = svc.create_correction({
        "store_id": store["id"], "proposed_value": "عنوان جديد بعد التصحيح", "reason": "تصحيح",
    })["request"]["id"]

    svc.logout()
    login(svc, "manager")
    svc.approve_correction(request_id)

    with pytest.raises(sqlite3.IntegrityError):
        svc.db.conn.execute("UPDATE stores SET address = 'تعديل ممنوع' WHERE id = ?", (store["id"],))


def test_reject_correction(svc):
    login(svc, "entry")
    store = svc.create_store(create_store_payload(store_number="2203"))["store"]
    request_id = svc.create_correction({
        "store_id": store["id"], "proposed_value": "عنوان مقترح", "reason": "طلب تجريبي",
    })["request"]["id"]

    svc.logout()
    login(svc, "manager")
    rejected = svc.reject_correction(request_id, "لا يوجد ما يثبت التصحيح")
    assert rejected["request"]["status"] == "rejected"
    assert svc.get_store(store["id"])["address"] == store["address"]


def test_entry_cannot_approve(svc):
    login(svc, "entry")
    store = svc.create_store(create_store_payload(store_number="2204"))["store"]
    request_id = svc.create_correction({
        "store_id": store["id"], "proposed_value": "عنوان جديد", "reason": "سبب",
    })["request"]["id"]
    with pytest.raises(ServiceError) as exc:
        svc.approve_correction(request_id)
    assert exc.value.status == 403


def test_viewer_cannot_request_correction(svc):
    login(svc, "viewer")
    store_id = svc.db.scalar("SELECT id FROM stores WHERE store_number = 1007")
    with pytest.raises(ServiceError) as exc:
        svc.create_correction({
            "store_id": store_id, "proposed_value": "عنوان", "reason": "سبب",
        })
    assert exc.value.status == 403
