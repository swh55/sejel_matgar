from __future__ import annotations

import io
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from common.errors import ServiceError
from common.importer import TEMPLATE_COLUMNS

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


def _run_import(svc, rows):
    path = Path("/tmp/import_test.xlsx")
    path.write_bytes(_workbook_bytes(rows))
    return svc.import_xlsx(str(path))


def test_import_reports_errors_and_inserts_valid_rows(svc):
    login(svc, "manager")
    result = _run_import(svc, [
        _row(7001),
        _row(7002, address=""),
        _row(7001),  # رقم مكرر داخل الملف
        _row(7003, plot="7001", shop_number="7001", neighborhood="7001"),  # بصمة مكررة
    ])
    assert result["total_rows"] == 4
    assert result["inserted"] == 1
    assert result["rejected"] == 3
    assert result["batches"] == 1
    assert Path(result["report_path"]).exists()

    assert svc.db.one("SELECT * FROM stores WHERE store_number = 7001") is not None
    assert svc.db.one("SELECT * FROM stores WHERE store_number = 7002") is None
    assert svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'import'") == 1


def test_import_batch_of_500(svc):
    login(svc, "manager")
    result = _run_import(svc, [_row(8000 + i) for i in range(501)])
    assert result["inserted"] == 501
    assert result["rejected"] == 0
    assert result["batches"] == 2
    count = svc.db.scalar("SELECT COUNT(*) FROM stores WHERE store_number BETWEEN 8000 AND 8500")
    assert count == 501
    assert svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'import_batch'") == 2


def test_import_requires_manager(svc):
    login(svc, "entry")
    with pytest.raises(ServiceError) as exc:
        _run_import(svc, [_row(7100)])
    assert exc.value.status == 403


def test_template_creation(svc, tmp_path):
    from common.importer import create_template
    path = tmp_path / "import_template.xlsx"
    create_template(path)
    wb = load_workbook(path)
    headers_row = [c.value for c in wb.active[1]]
    assert "رقم المتجر" in headers_row
    assert "العنوان" in headers_row
