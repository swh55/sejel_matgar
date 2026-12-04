from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import create_store_payload, login


def test_entry_sees_only_own_audit(client: TestClient):
    entry_headers = login(client, "entry")
    created = client.post("/api/stores", headers=entry_headers, json=create_store_payload()).json()["store"]
    client.put(f"/api/stores/{created['id']}", headers=entry_headers, json={
        "expected_row_version": 1, "owner": "مالك معدل",
    })

    manager_headers = login(client, "manager")
    client.post("/api/stores", headers=manager_headers, json=create_store_payload(
        store_number="2100", address="حلب - عنوان آخر مختلف",
        minutes_number="9002", plot="77", shop_number="9",
    ))

    own = client.get("/api/audit", headers=entry_headers)
    assert own.status_code == 200
    items = own.json()["items"]
    assert items
    assert all(x["employee_name"] == "موظف الإدخال ليلى محمد" for x in items)

    everything = client.get("/api/audit", headers=manager_headers)
    assert everything.status_code == 200
    names = {x["employee_name"] for x in everything.json()["items"]}
    assert "مدير السجل أحمد الإبراهيم" in names
    assert "موظف الإدخال ليلى محمد" in names


def test_viewer_cannot_view_audit(client: TestClient):
    headers = login(client, "viewer")
    assert client.get("/api/audit", headers=headers).status_code == 403


def test_export_audit_logs_export(client: TestClient):
    headers = login(client, "manager")
    response = client.get("/api/audit/export", headers=headers)
    assert response.status_code == 200
    assert response.content[:2] == b"PK"
    assert "spreadsheetml" in response.headers["content-type"]

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.AuditLog).filter(models.AuditLog.action == "export").count() >= 1
        assert db.query(models.AccessLog).filter(models.AccessLog.action == "export_audit").count() >= 1
    finally:
        db.close()


def test_search_and_view_are_logged_in_access_log(client: TestClient):
    headers = login(client, "viewer")
    client.get("/api/stores", headers=headers, params={"owner": "محمد"})
    client.get("/api/stores/1", headers=headers)

    from server.app import database, models
    db = database.SessionLocal()
    try:
        actions = {x.action for x in db.query(models.AccessLog).all()}
        assert "search_stores" in actions
        assert "view_store" in actions
    finally:
        db.close()


def test_store_timeline(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/stores", headers=headers, json=create_store_payload()).json()["store"]
    client.put(f"/api/stores/{created['id']}", headers=headers, json={
        "expected_row_version": 1, "notes": "ملاحظة جديدة",
    })
    response = client.get(f"/api/stores/{created['id']}/audit", headers=headers)
    assert response.status_code == 200
    actions = [x["action"] for x in response.json()["items"]]
    assert "insert" in actions
    assert "update" in actions
