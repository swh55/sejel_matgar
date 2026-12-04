from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import create_store_payload, login


def test_create_store_and_audit(client: TestClient):
    headers = login(client, "manager")
    payload = create_store_payload(owner="محمد أحمد الخالد")
    response = client.post("/api/stores", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    store = response.json()["store"]
    assert store["store_number"] == 2001
    assert store["address"] == payload["address"]
    assert store["owner_norm"] == "محمد احمد الخالد"
    assert store["location_fingerprint"]
    assert store["row_version"] == 1

    from server.app import database, models
    db = database.SessionLocal()
    try:
        row = db.query(models.AuditLog).filter(
            models.AuditLog.action == "insert",
            models.AuditLog.store_number == "2001",
        ).first()
        assert row is not None
        assert row.employee_name == "مدير السجل أحمد الإبراهيم"
    finally:
        db.close()


def test_duplicate_store_number_blocked_and_logged(client: TestClient):
    headers = login(client, "manager")
    assert client.post("/api/stores", headers=headers, json=create_store_payload()).status_code == 200
    response = client.post("/api/stores", headers=headers, json=create_store_payload(address="عنوان آخر مختلف تمامًا"))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "duplicate_store_number"

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.AuditLog).filter(
            models.AuditLog.action == "blocked_duplicate",
            models.AuditLog.store_number == "2001",
        ).count() >= 1
    finally:
        db.close()


def test_duplicate_fingerprint_blocked(client: TestClient):
    headers = login(client, "manager")
    assert client.post("/api/stores", headers=headers, json=create_store_payload()).status_code == 200
    response = client.post("/api/stores", headers=headers, json=create_store_payload(
        store_number="2002",
        address="حلب - الشهباء - شارع آخر - بناء آخر",
    ))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "duplicate_fingerprint"


def test_partial_match_requires_override_reason(client: TestClient):
    headers = login(client, "manager")
    assert client.post("/api/stores", headers=headers, json=create_store_payload()).status_code == 200
    payload = create_store_payload(store_number="2003", plot="56", shop_number="2", address="حلب - الشهباء - شارع تشرين - بناء السلام - محل 2")
    response = client.post("/api/stores", headers=headers, json=payload)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "partial_match"

    entry_headers = login(client, "entry")
    denied = client.post("/api/stores", headers=entry_headers, json={**payload, "override_reason": "لأن العقار مختلف"})
    assert denied.status_code == 403

    approved = client.post("/api/stores", headers=headers, json={**payload, "override_reason": "العقار مختلف في القطعة والحانوت"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["store"]["store_number"] == 2003


def test_update_two_fields_logs_two_rows(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/stores", headers=headers, json=create_store_payload()).json()["store"]
    response = client.put(f"/api/stores/{created['id']}", headers=headers, json={
        "expected_row_version": created["row_version"],
        "owner": "مالك جديد",
        "seizure": "حجز جديد",
        "reason": "تحديث بيانات",
    })
    assert response.status_code == 200, response.text
    assert len(response.json()["changes"]) == 2
    assert response.json()["store"]["row_version"] == 2

    from server.app import database, models
    db = database.SessionLocal()
    try:
        rows = db.query(models.AuditLog).filter(
            models.AuditLog.action == "update",
            models.AuditLog.store_id == created["id"],
        ).all()
        fields = sorted(x.field for x in rows)
        assert fields == ["owner", "seizure"]
        for row in rows:
            assert row.old_value is not None
            assert row.new_value is not None
    finally:
        db.close()


def test_row_version_conflict(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/stores", headers=headers, json=create_store_payload()).json()["store"]
    first = client.put(f"/api/stores/{created['id']}", headers=headers, json={
        "expected_row_version": 1, "owner": "مالك أول",
    })
    assert first.status_code == 200
    second = client.put(f"/api/stores/{created['id']}", headers=headers, json={
        "expected_row_version": 1, "owner": "مالك ثانٍ",
    })
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "version_conflict"
    assert "موظف آخر" in second.json()["detail"]["message"]


def test_identity_edit_attempt_is_blocked_and_logged(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/stores", headers=headers, json=create_store_payload()).json()["store"]
    response = client.put(f"/api/stores/{created['id']}", headers=headers, json={
        "expected_row_version": 1,
        "address": "عنوان معدل",
        "owner": "مالك جديد",
    })
    assert response.status_code == 403

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.AuditLog).filter(
            models.AuditLog.action == "blocked_identity_edit",
            models.AuditLog.store_id == created["id"],
        ).count() == 1
    finally:
        db.close()


def test_deactivate_and_no_delete(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/stores", headers=headers, json=create_store_payload()).json()["store"]

    viewer_headers = login(client, "viewer")
    assert client.post(f"/api/stores/{created['id']}/deactivate", headers=viewer_headers, json={"reason": "سبب"}).status_code == 403

    response = client.post(f"/api/stores/{created['id']}/deactivate", headers=headers, json={"reason": "سجل خطأ مكرر"})
    assert response.status_code == 200
    assert response.json()["store"]["is_active"] is False

    deleted = client.delete(f"/api/stores/{created['id']}", headers=headers)
    assert deleted.status_code == 403
    assert "يمنع حذف" in deleted.json()["detail"]

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.AuditLog).filter(
            models.AuditLog.action == "blocked_delete",
            models.AuditLog.store_id == created["id"],
        ).count() == 1
        assert db.query(models.Store).filter(models.Store.id == created["id"]).first() is not None
    finally:
        db.close()


def test_search_returns_active_only_by_default(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/stores", headers=headers, json=create_store_payload(owner="Search Owner")).json()["store"]
    response = client.get("/api/stores", headers=headers, params={"owner": "search owner"})
    assert response.status_code == 200
    assert response.json()["total"] == 1

    client.post(f"/api/stores/{created['id']}/deactivate", headers=headers, json={"reason": "إبطال للتجربة"})
    response = client.get("/api/stores", headers=headers, params={"owner": "search owner"})
    assert response.json()["total"] == 0
    response = client.get("/api/stores", headers=headers, params={"owner": "search owner", "status": "all"})
    assert response.json()["total"] == 1
