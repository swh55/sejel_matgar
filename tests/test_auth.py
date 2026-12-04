from __future__ import annotations

from fastapi.testclient import TestClient

from .conftest import login


def test_login_success_logs_audit(client: TestClient):
    headers = login(client, "manager")
    response = client.get("/api/auth/me", headers=headers)
    assert response.status_code == 200
    assert response.json()["employee"]["role"] == "manager"

    from server.app import database
    from server.app import models
    db = database.SessionLocal()
    try:
        row = db.query(models.AuditLog).filter(
            models.AuditLog.action == "login",
            models.AuditLog.employee_name == "مدير السجل أحمد الإبراهيم",
        ).first()
        assert row is not None
    finally:
        db.close()


def test_failed_login_locks_after_two_attempts(client: TestClient):
    for _ in range(2):
        response = client.post("/api/auth/login", json={"username": "entry", "password": "wrong"})
        assert response.status_code in (401, 423)
    response = client.post("/api/auth/login", json={"username": "entry", "password": "Entry@123"})
    assert response.status_code == 423
    assert "مقفل" in response.json()["detail"]

    from server.app import database
    from server.app import models
    db = database.SessionLocal()
    try:
        failures = db.query(models.AuditLog).filter(
            models.AuditLog.action == "login_failed",
            models.AuditLog.employee_name == "موظف الإدخال ليلى محمد",
        ).count()
        assert failures >= 2
    finally:
        db.close()


def test_first_login_forces_password_change_and_revokes_old_session(client: TestClient):
    headers = login(client, "manager")
    created = client.post("/api/employees", headers=headers, json={
        "username": "newclerk",
        "full_name": "موظف جديد للتجربة",
        "role": "entry",
    })
    assert created.status_code == 200, created.text
    temp_password = created.json()["temp_password"]
    assert temp_password

    response = client.post("/api/auth/login", json={"username": "newclerk", "password": temp_password})
    assert response.status_code == 200
    body = response.json()
    assert body["must_change"] is True
    token = body["token"]

    changed = client.post(
        "/api/auth/change-password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": temp_password, "new_password": "NewPass@123"},
    )
    assert changed.status_code == 200, changed.text
    new_token = changed.json()["token"]

    old_session = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert old_session.status_code == 401
    new_session = client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert new_session.status_code == 200
    assert new_session.json()["employee"]["must_change"] is False

    relogin = client.post("/api/auth/login", json={"username": "newclerk", "password": "NewPass@123"})
    assert relogin.status_code == 200
    assert relogin.json()["must_change"] is False


def test_logout_revokes_session(client: TestClient):
    headers = login(client, "supervisor")
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401


def test_viewer_cannot_create_store(client: TestClient):
    headers = login(client, "viewer")
    response = client.post("/api/stores", headers=headers, json={
        "store_number": "3001", "address": "حلب - عنوان تجريبي طويل",
    })
    assert response.status_code == 403


def test_inactive_employee_cannot_login(client: TestClient):
    headers = login(client, "manager")
    employee_id = client.get("/api/employees", headers=headers).json()["items"][3]["id"]
    response = client.post(f"/api/employees/{employee_id}/deactivate", headers=headers)
    assert response.status_code == 200
    response = client.post("/api/auth/login", json={"username": "viewer", "password": "Viewer@123"})
    assert response.status_code == 403
