from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from .conftest import create_store_payload, login
from server.app import database


def _create_store(client: TestClient, headers, **overrides) -> dict:
    response = client.post("/api/stores", headers=headers, json=create_store_payload(**overrides))
    assert response.status_code == 200, response.text
    return response.json()["store"]


def test_correction_request_and_approval(client: TestClient):
    entry_headers = login(client, "entry")
    store = _create_store(client, entry_headers, store_number="2201")

    created = client.post("/api/correction-requests", headers=entry_headers, json={
        "store_id": store["id"],
        "field_name": "address",
        "proposed_value": "حلب - الشهباء - شارع تشرين - بناء السلام - محل 1 - عنوان مصحح",
        "reason": "خطأ إملائي في العنوان الأصلي",
    })
    assert created.status_code == 200, created.text
    request_id = created.json()["request"]["id"]

    manager_headers = login(client, "manager")
    pending = client.get("/api/correction-requests", headers=manager_headers, params={"status": "pending"})
    assert pending.status_code == 200
    assert request_id in {x["id"] for x in pending.json()["items"]}

    approved = client.post(f"/api/correction-requests/{request_id}/approve", headers=manager_headers, json={"note": "تم التحقق من الثبوتية"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["request"]["status"] == "approved"
    assert "عنوان مصحح" in approved.json()["store"]["address"]

    from server.app import database, models
    db = database.SessionLocal()
    try:
        correction = db.query(models.AuditLog).filter(
            models.AuditLog.action == "correction",
            models.AuditLog.store_id == store["id"],
        ).first()
        assert correction is not None
        assert correction.old_value == store["address"]
        assert "عنوان مصحح" in correction.new_value
        grant = db.query(models.IdentityCorrectionGrant).filter(
            models.IdentityCorrectionGrant.request_id == request_id
        ).first()
        assert grant is not None and grant.used == 1
    finally:
        db.close()

    again = client.post(f"/api/correction-requests/{request_id}/approve", headers=manager_headers, json={})
    assert again.status_code == 400


def test_direct_identity_update_fails_after_grant_used(client: TestClient):
    entry_headers = login(client, "entry")
    store = _create_store(client, entry_headers, store_number="2202")
    request_id = client.post("/api/correction-requests", headers=entry_headers, json={
        "store_id": store["id"], "proposed_value": "عنوان جديد بعد التصحيح", "reason": "تصحيح",
    }).json()["request"]["id"]
    manager_headers = login(client, "manager")
    assert client.post(f"/api/correction-requests/{request_id}/approve", headers=manager_headers, json={}).status_code == 200

    with database.engine.begin() as conn:
        try:
            conn.execute(text("UPDATE stores SET address = 'تعديل ممنوع' WHERE id = :id"), {"id": store["id"]})
            raised = False
        except Exception:
            raised = True
    assert raised


def test_reject_correction(client: TestClient):
    entry_headers = login(client, "entry")
    store = _create_store(client, entry_headers, store_number="2203")
    request_id = client.post("/api/correction-requests", headers=entry_headers, json={
        "store_id": store["id"], "proposed_value": "عنوان مقترح", "reason": "طلب تجريبي",
    }).json()["request"]["id"]
    manager_headers = login(client, "manager")
    rejected = client.post(f"/api/correction-requests/{request_id}/reject", headers=manager_headers, json={"note": "لا يوجد ما يثبت التصحيح"})
    assert rejected.status_code == 200
    assert rejected.json()["request"]["status"] == "rejected"
    assert client.get(f"/api/stores/{store['id']}", headers=manager_headers).json()["address"] == store["address"]


def test_entry_cannot_approve(client: TestClient):
    entry_headers = login(client, "entry")
    store = _create_store(client, entry_headers, store_number="2204")
    request_id = client.post("/api/correction-requests", headers=entry_headers, json={
        "store_id": store["id"], "proposed_value": "عنوان جديد", "reason": "سبب",
    }).json()["request"]["id"]
    assert client.post(f"/api/correction-requests/{request_id}/approve", headers=entry_headers, json={}).status_code == 403
