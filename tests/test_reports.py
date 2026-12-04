from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import login


def test_reports_summary(client: TestClient):
    headers = login(client, "viewer")
    response = client.get("/api/reports/summary", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total_stores"] >= 3
    assert body["active_stores"] >= 3
    assert body["flags"]["seizure"] >= 1
    assert body["pending_corrections"] == 0


def test_employee_activity_report(client: TestClient):
    headers = login(client, "manager")
    response = client.get("/api/reports/employee-activity", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json()["items"], list)


def test_login_log_requires_manager(client: TestClient):
    viewer = login(client, "viewer")
    assert client.get("/api/reports/login-log", headers=viewer).status_code == 403
    manager = login(client, "manager")
    assert client.get("/api/reports/login-log", headers=manager).status_code == 200


def test_search_export_is_logged(client: TestClient):
    headers = login(client, "manager")
    response = client.get("/api/stores/export", headers=headers)
    assert response.status_code == 200
    assert response.content[:2] == b"PK"

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.AuditLog).filter(models.AuditLog.action == "export").count() >= 1
        assert db.query(models.AccessLog).filter(models.AccessLog.action == "export_search").count() >= 1
    finally:
        db.close()


def test_employee_activity_endpoint(client: TestClient):
    headers = login(client, "manager")
    employees = client.get("/api/employees", headers=headers).json()["items"]
    target = next(x for x in employees if x["username"] == "entry")
    response = client.get(f"/api/employees/{target['id']}/activity", headers=headers)
    assert response.status_code == 200
    assert "failed_login_count" in response.json()
