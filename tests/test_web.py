"""اختبارات واجهة الويب: الدخول، الصلاحيات، المتاجر، التصحيح، الموظفون، التصدير."""
from __future__ import annotations

import pytest

from common.db import Database
from common.seed import seed_demo
from webapp import create_app

PASSWORDS = {
    "manager": "Manager@123",
    "supervisor": "Supervisor@123",
    "entry": "Entry@123",
    "viewer": "Viewer@123",
}


@pytest.fixture()
def app(tmp_path):
    db_path = tmp_path / "web.db"
    db = Database(db_path)
    db.open(create=True)
    seed_demo(db)
    db.close()
    application = create_app({"db_path": str(db_path), "secret_key": "test-secret"}, testing=True)
    application.config["CSRF_ENABLED"] = False
    return application


def login(client, username: str, password: str | None = None):
    return client.post(
        "/login",
        data={"username": username, "password": password or PASSWORDS[username]},
        follow_redirects=False,
    )


def test_login_page_renders(app):
    client = app.test_client()
    response = client.get("/login")
    assert response.status_code == 200
    assert "تسجيل الدخول" in response.get_data(as_text=True)


def test_login_requires_correct_password(app):
    client = app.test_client()
    response = client.post("/login", data={"username": "manager", "password": "wrong"})
    assert response.status_code == 200
    assert "غير صحيحة" in response.get_data(as_text=True)


def test_login_redirects_to_dashboard(app):
    client = app.test_client()
    response = login(client, "manager")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    page = client.get("/")
    assert page.status_code == 200
    assert "1007" in page.get_data(as_text=True)


def test_anonymous_is_redirected(app):
    client = app.test_client()
    response = client.get("/stores")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_search_page(app):
    client = app.test_client()
    login(client, "manager")
    response = client.get("/stores")
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert "1007" in text
    assert "نتائج البحث" in text


def test_search_filter_by_number(app):
    client = app.test_client()
    login(client, "manager")
    response = client.get("/stores?store_number=1009")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "1009" in text


def test_create_store_page_and_submit(app):
    client = app.test_client()
    login(client, "manager")
    assert client.get("/stores/new").status_code == 200
    response = client.post(
        "/stores/new",
        data={
            "store_number": "3001",
            "address": "حلب - الشهباء - شارع تشرين - بناء السلام - محل 1",
            "owner": "عمرو Test السالم",
            "store_type": "متجر نهائي",
            "governorate": "حلب",
        },
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "/stores/" in response.headers["Location"]


def test_viewer_cannot_open_create_store(app):
    client = app.test_client()
    login(client, "viewer")
    response = client.get("/stores/new", follow_redirects=False)
    assert response.status_code == 302


def test_store_detail_and_print(app):
    client = app.test_client()
    login(client, "manager")
    store_id = client.get("/stores").get_data(as_text=True)
    assert "1007" in store_id
    response = client.get("/stores/1")
    assert response.status_code == 200
    assert "الهوية والعنوان" in response.get_data(as_text=True)
    printed = client.get("/stores/1/print")
    assert printed.status_code == 200
    assert "صحيفة متجر" in printed.get_data(as_text=True)


def test_correction_request_and_approval(app):
    client = app.test_client()
    login(client, "entry")
    response = client.post(
        "/api/stores/1/corrections",
        json={"field_name": "address", "proposed_value": "عنوان جديد مصحح", "reason": "خطأ إملائي"},
    )
    assert response.status_code == 200
    assert response.get_json()["ok"] is True

    manager = app.test_client()
    login(manager, "manager")
    listing = manager.get("/corrections?status=pending")
    assert listing.status_code == 200
    assert "عنوان جديد مصحح" in listing.get_data(as_text=True)
    request_id = listing.get_data(as_text=True).split("data-correction-approve=\"")[1].split('"')[0]
    approved = manager.post(f"/api/corrections/{request_id}/approve", json={"note": "تم التحقق"})
    assert approved.status_code == 200
    assert approved.get_json()["request"]["status"] == "approved"


def test_employees_page_and_api(app):
    client = app.test_client()
    login(client, "manager")
    assert client.get("/employees").status_code == 200
    created = client.post(
        "/api/employees",
        json={"full_name": "موظف اختبار", "username": "tester", "role": "entry", "password": "Test@12345"},
    )
    assert created.status_code == 200
    assert created.get_json()["ok"] is True


def test_viewer_cannot_manage_employees(app):
    client = app.test_client()
    login(client, "viewer")
    response = client.post("/api/employees", json={"full_name": "x", "username": "x", "role": "entry"})
    assert response.status_code == 403


def test_audit_page_and_export(app):
    client = app.test_client()
    login(client, "manager")
    assert client.get("/audit").status_code == 200
    exported = client.get("/audit/export.xlsx")
    assert exported.status_code == 200
    assert exported.mimetype.endswith("sheet")


def test_reports_page(app):
    client = app.test_client()
    login(client, "manager")
    response = client.get("/reports")
    assert response.status_code == 200
    assert "توزيع المتاجر" in response.get_data(as_text=True)


def test_import_template(app):
    client = app.test_client()
    login(client, "manager")
    response = client.get("/import/template.xlsx")
    assert response.status_code == 200
    assert response.data[:2] == b"PK"


def test_backup_page(app):
    client = app.test_client()
    login(client, "manager")
    assert client.get("/system/backup").status_code == 200


def test_csrf_protection_enabled(app):
    app.config["CSRF_ENABLED"] = True
    client = app.test_client()
    response = client.post("/login", data={"username": "manager", "password": PASSWORDS["manager"]})
    assert response.status_code == 400
