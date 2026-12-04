from __future__ import annotations

import io

from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook

from server.app.services.import_service import TEMPLATE_COLUMNS
from .conftest import login


def _workbook_bytes(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.append([label for _, label in TEMPLATE_COLUMNS])
    for row in rows:
        ws.append([row.get(field, "") for field, _ in TEMPLATE_COLUMNS])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def _row(number, **overrides) -> dict:
    row = {
        "store_number": str(number),
        "address": f"حلب - الشهباء - شارع تشرين - بناء السلام - محل {number}",
        "real_estate_area": "الشهباء",
        "minutes_number": "9500",
        "subdivision_number": "2",
        "plot": str(number),
        "shop_number": str(number),
        "doors": "1",
        "building": "السلام",
        "neighborhood": f"حي {number}",
        "street": "تشرين",
        "owner": f"مالك {number}",
        "commercial_register_number": str(90000 + number),
        "store_type": "متجر نهائي",
        "governorate": "حلب",
    }
    row.update(overrides)
    return row


def _upload(client: TestClient, headers: dict, content: bytes, name: str = "import.xlsx"):
    return client.post(
        "/api/import/xlsx",
        headers=headers,
        files={"file": (name, content, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )


def test_import_reports_errors_and_inserts_valid_rows(client: TestClient, tmp_path):
    headers = login(client, "manager")
    rows = [
        _row(7001),
        _row(7002, address=""),
        _row(7001),  # رقم مكرر داخل الملف
        _row(7003, plot="7001", shop_number="7001", neighborhood="7001"),  # بصمة مكررة
    ]
    response = _upload(client, headers, _workbook_bytes(rows))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total_rows"] == 4
    assert body["inserted"] == 1
    assert body["rejected"] == 3
    assert body["batches"] == 1
    assert body["report_path"]
    from pathlib import Path
    assert Path(body["report_path"]).exists()

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.Store).filter(models.Store.store_number == 7001).first() is not None
        assert db.query(models.Store).filter(models.Store.store_number == 7002).first() is None
        assert db.query(models.AuditLog).filter(models.AuditLog.action == "import").count() == 1
    finally:
        db.close()


def test_import_batch_of_500(client: TestClient):
    headers = login(client, "manager")
    rows = [_row(8000 + i) for i in range(501)]
    response = _upload(client, headers, _workbook_bytes(rows))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["inserted"] == 501
    assert body["rejected"] == 0
    assert body["batches"] == 2

    from server.app import database, models
    db = database.SessionLocal()
    try:
        assert db.query(models.Store).filter(
            models.Store.store_number >= 8000,
            models.Store.store_number <= 8500,
        ).count() == 501
        assert db.query(models.AuditLog).filter(models.AuditLog.action == "import_batch").count() == 2
    finally:
        db.close()


def test_import_requires_manager(client: TestClient):
    headers = login(client, "entry")
    response = _upload(client, headers, _workbook_bytes([_row(7100)]))
    assert response.status_code == 403


def test_template_download(client: TestClient):
    headers = login(client, "manager")
    response = client.get("/api/import/template", headers=headers)
    assert response.status_code == 200
    assert response.content[:2] == b"PK"
    wb = load_workbook(io.BytesIO(response.content))
    ws = wb.active
    headers_row = [c.value for c in ws[1]]
    assert "رقم المتجر" in headers_row
    assert "العنوان" in headers_row
