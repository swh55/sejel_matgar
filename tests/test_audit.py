from __future__ import annotations

import pytest

from common.errors import ServiceError

from .conftest import create_store_payload, login


def test_entry_sees_only_own_audit(svc):
    entry_result = login(svc, "entry")
    created = svc.create_store(create_store_payload())["store"]
    svc.update_store(created["id"], {"expected_row_version": 1, "owner": "مالك معدل"})

    svc.logout()
    login(svc, "manager")
    svc.create_store(create_store_payload(
        store_number="2100", address="حلب - عنوان آخر مختلف",
        minutes_number="9002", plot="77", shop_number="9",
    ))

    svc.logout()
    login(svc, "entry")
    own = svc.audit({})
    assert own["items"]
    assert all(x["employee_name"] == "موظف الإدخال ليلى محمد" for x in own["items"])

    svc.logout()
    login(svc, "manager")
    everything = svc.audit({})
    names = {x["employee_name"] for x in everything["items"]}
    assert "مدير السجل أحمد الإبراهيم" in names
    assert "موظف الإدخال ليلى محمد" in names


def test_viewer_cannot_view_audit(svc):
    login(svc, "viewer")
    with pytest.raises(ServiceError) as exc:
        svc.audit({})
    assert exc.value.status == 403


def test_export_audit_logs(svc):
    login(svc, "manager")
    content = svc.export_audit({}, "xlsx")
    assert content[:2] == b"PK"
    csv_content = svc.export_audit({}, "csv")
    assert csv_content.startswith("\ufeff".encode())

    assert svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'export'") >= 1
    assert svc.db.scalar("SELECT COUNT(*) FROM access_log WHERE action = 'export_audit'") >= 1


def test_search_and_view_are_logged_in_access_log(svc):
    login(svc, "viewer")
    svc.search_stores({"owner": "محمد"})
    store_id = svc.db.scalar("SELECT id FROM stores WHERE store_number = 1007")
    svc.get_store(store_id)

    actions = {x["action"] for x in svc.db.query("SELECT action FROM access_log")}
    assert "search_stores" in actions
    assert "view_store" in actions


def test_store_timeline(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload())["store"]
    svc.update_store(created["id"], {"expected_row_version": 1, "notes": "ملاحظة جديدة"})
    timeline = svc.store_audit(created["id"])
    actions = [x["action"] for x in timeline["items"]]
    assert "insert" in actions
    assert "update" in actions
