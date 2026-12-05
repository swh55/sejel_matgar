"""اختبارات قوائم القيم، المرفقات، الإجراءات القانونية، والإدخال المنظم."""
from __future__ import annotations

import io
from contextlib import contextmanager
from pathlib import Path

import pytest

from common.db import Database
from common.seed import seed_demo
from webapp import create_app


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


@contextmanager
def db_conn(path):
    db = Database(path)
    db.open()
    try:
        yield db
    finally:
        db.close()


def login(client, username="manager", password="Manager@123"):
    return client.post("/login", data={"username": username, "password": password})


def test_value_lists_page_and_add(app):
    client = app.test_client()
    login(client)
    assert client.get("/lists").status_code == 200
    response = client.post(
        "/lists/governorates/add",
        data={"value": "محافظة حماة", "label": "محافظة حماة"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "محافظة حماة" in client.get("/lists?key=governorates").get_data(as_text=True)


def test_value_lists_require_manager(app):
    client = app.test_client()
    login(client, "viewer", "Viewer@123")
    assert client.get("/lists", follow_redirects=False).status_code == 302


def test_auto_store_number(app):
    client = app.test_client()
    login(client)
    response = client.post(
        "/stores/new",
        data={
            "address": "",
            "governorate": "محافظة حلب",
            "neighborhood": "الحمدانية",
            "street": "شارع تشرين",
            "building": "بناية النور",
            "minutes_number": "9001",
            "real_estate_area": "الحمدانية",
            "owner": "مالك اختبار",
            "store_type": "متجر نهائي",
        },
        follow_redirects=False,
    )
    assert response.status_code == 302
    with db_conn(app.config["DATABASE_PATH"]) as db:
        number = db.scalar("SELECT MAX(store_number) FROM stores")
        address = db.scalar("SELECT address FROM stores WHERE store_number = ?", (number,))
    assert number == 912741  # آخر رقم تجريبي 912740
    assert "الحمدانية" in address
    assert "محضر 9001" in address


def test_structured_owner_and_investor(app):
    client = app.test_client()
    login(client)
    response = client.post(
        "/stores/new",
        data={
            "address": "حلب - الحمدانية - شارع تشرين",
            "owner_type": "شركة",
            "owner": "شركة النور",
            "owner_doc_type": "بيان قيد عقاري",
            "owner_doc_authority": "مديرية المصالح العقارية بحلب",
            "owner_doc_number": "4521",
            "owner_doc_date": "2020-03-01",
            "investor_is_owner": "1",
            "commercial_register_status": "مسجل",
            "commercial_register_number": "12345",
            "commercial_register_date": "2020-03-01",
            "store_type": "متجر نهائي",
            "override_reason": "اختبار آلي",
        },
        follow_redirects=False,
    )
    text = response.get_data(as_text=True)
    index = text.find("alert-error")
    detail = text[index:index + 500] if index != -1 else text[:300]
    assert response.status_code == 302, detail
    with db_conn(app.config["DATABASE_PATH"]) as db:
        row = db.one("SELECT * FROM stores ORDER BY id DESC LIMIT 1")
    assert row["owner_id_date"].startswith("بيان قيد عقاري رقم 4521")
    assert row["investors_id_date"] == "نفس معلومات المالك"
    assert row["investor_is_owner"] == 1


def test_legal_actions_and_summary(app):
    client = app.test_client()
    login(client)
    response = client.post(
        "/stores/1/legal-actions",
        data={
            "category": "seizure",
            "action_type": "وضع تنفيذي",
            "action_date": "2024-05-01",
            "basis_number": "123",
            "basis_year": "2026",
            "authority": "محكمة التنفيذ بحلب",
        },
    )
    assert response.status_code == 200
    assert "وضع تنفيذي" in response.get_data(as_text=True)
    with db_conn(app.config["DATABASE_PATH"]) as db:
        store = db.one("SELECT seizure FROM stores WHERE id = 1")
        action = db.one("SELECT * FROM store_legal_actions WHERE store_id = 1")
    assert "رقم أساس 123" in store["seizure"]
    assert action["category"] == "seizure"
    deleted = client.post(f"/stores/1/legal-actions/{action['id']}/delete")
    assert deleted.status_code == 200
    with db_conn(app.config["DATABASE_PATH"]) as db:
        assert db.scalar("SELECT COUNT(*) FROM store_legal_actions WHERE store_id = 1") == 0


def test_attachments_upload_download_delete(app, tmp_path):
    client = app.test_client()
    login(client)
    pdf_body = b"%PDF-1.4\nhello attachment"
    data = {"files": (io.BytesIO(pdf_body), "مرفق.pdf")}
    response = client.post(
        "/stores/1/attachments",
        data=data,
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "مرفق.pdf" in response.get_data(as_text=True)

    with db_conn(app.config["DATABASE_PATH"]) as db:
        attachment = db.one("SELECT * FROM store_attachments WHERE store_id = 1")
    folder = Path(app.config["DATABASE_PATH"]).parent / "attachments"
    files = list(folder.rglob("*"))
    assert any(f.is_file() for f in files)

    download = client.get(f"/attachments/{attachment['id']}")
    assert download.status_code == 200
    assert download.data == pdf_body

    deleted = client.post(f"/stores/1/attachments/{attachment['id']}/delete")
    assert deleted.status_code == 200
    with db_conn(app.config["DATABASE_PATH"]) as db:
        assert db.scalar("SELECT COUNT(*) FROM store_attachments WHERE id = ?", (attachment["id"],)) == 0
    assert not any(f.is_file() for f in folder.rglob("*"))


def test_folder_and_neighborhood_filters(app):
    client = app.test_client()
    login(client)
    response = client.get("/stores?neighborhood=الحمدانية")
    assert response.status_code == 200
    assert "الحمدانية" in response.get_data(as_text=True)
