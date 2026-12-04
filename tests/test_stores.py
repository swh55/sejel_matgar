from __future__ import annotations

import pytest

from common.errors import ServiceError

from .conftest import create_store_payload, login


def test_create_store_and_audit(svc):
    login(svc, "manager")
    payload = create_store_payload(owner="محمد أحمد الخالد")
    result = svc.create_store(payload)
    store = result["store"]
    assert store["store_number"] == 2001
    assert store["address"] == payload["address"]
    assert store["owner_norm"] == "محمد احمد الخالد"
    assert store["location_fingerprint"]
    assert store["row_version"] == 1

    row = svc.db.one("SELECT * FROM audit_log WHERE action = 'insert' AND store_number = '2001'")
    assert row["employee_name"] == "مدير السجل أحمد الإبراهيم"


def test_duplicate_store_number_blocked_and_logged(svc):
    login(svc, "manager")
    svc.create_store(create_store_payload())
    with pytest.raises(ServiceError) as exc:
        svc.create_store(create_store_payload(address="عنوان آخر مختلف تمامًا"))
    assert exc.value.status == 409

    count = svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'blocked_duplicate'")
    assert count >= 1


def test_duplicate_fingerprint_blocked(svc):
    login(svc, "manager")
    svc.create_store(create_store_payload())
    with pytest.raises(ServiceError) as exc:
        svc.create_store(create_store_payload(store_number="2002", address="حلب - الشهباء - شارع آخر - بناء آخر"))
    assert exc.value.status == 409
    assert "بصمة" in exc.value.message


def test_partial_match_requires_override(svc):
    login(svc, "manager")
    svc.create_store(create_store_payload())
    payload = create_store_payload(store_number="2003", plot="56", shop_number="2",
                                   address="حلب - الشهباء - شارع تشرين - بناء السلام - محل 2")
    with pytest.raises(ServiceError) as exc:
        svc.create_store(payload)
    assert exc.value.status == 409

    entry = None
    svc.logout()
    login(svc, "entry")
    with pytest.raises(ServiceError) as denied:
        svc.create_store({**payload, "override_reason": "العقار مختلف"})
    assert denied.value.status == 403

    svc.logout()
    login(svc, "manager")
    approved = svc.create_store({**payload, "override_reason": "العقار مختلف في القطعة والحانوت"})
    assert approved["store"]["store_number"] == 2003


def test_update_two_fields_logs_two_rows(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload())["store"]
    result = svc.update_store(created["id"], {
        "expected_row_version": created["row_version"],
        "owner": "مالك جديد",
        "seizure": "حجز جديد",
        "reason": "تحديث بيانات",
    })
    assert len(result["changes"]) == 2
    assert result["store"]["row_version"] == 2

    rows = svc.db.query("SELECT * FROM audit_log WHERE action = 'update' AND store_id = ?", (created["id"],))
    assert sorted(x["field"] for x in rows) == ["owner", "seizure"]
    assert all(x["old_value"] is not None and x["new_value"] for x in rows)


def test_row_version_conflict(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload())["store"]
    first = svc.update_store(created["id"], {"expected_row_version": 1, "owner": "مالك أول"})
    assert first["store"]["row_version"] == 2
    with pytest.raises(ServiceError) as exc:
        svc.update_store(created["id"], {"expected_row_version": 1, "owner": "مالك ثانٍ"})
    assert exc.value.status == 409
    assert "موظف آخر" in exc.value.message


def test_identity_edit_attempt_blocked_and_logged(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload())["store"]
    with pytest.raises(ServiceError) as exc:
        svc.update_store(created["id"], {
            "expected_row_version": 1,
            "address": "عنوان معدل",
            "owner": "مالك جديد",
        })
    assert exc.value.status == 403

    count = svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'blocked_identity_edit' AND store_id = ?", (created["id"],))
    assert count == 1


def test_deactivate_and_no_delete(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload())["store"]

    with pytest.raises(ServiceError):
        svc.deactivate_store(created["id"], "س")
    result = svc.deactivate_store(created["id"], "سجل خطأ مكرر")
    assert result["store"]["is_active"] is False

    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):
        svc.db.conn.execute("DELETE FROM stores WHERE id = ?", (created["id"],))

    count = svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'deactivate' AND store_id = ?", (created["id"],))
    assert count == 1
    assert svc.db.one("SELECT * FROM stores WHERE id = ?", (created["id"],)) is not None


def test_search_defaults_to_active(svc):
    login(svc, "manager")
    created = svc.create_store(create_store_payload(owner="Search Owner"))["store"]
    assert svc.search_stores({"owner": "search owner"})["total"] == 1

    svc.deactivate_store(created["id"], "إبطال للتجربة")
    assert svc.search_stores({"owner": "search owner"})["total"] == 0
    assert svc.search_stores({"owner": "search owner", "status": "all"})["total"] == 1


def test_export_search_creates_excel_and_logs(svc):
    login(svc, "manager")
    svc.create_store(create_store_payload())
    content = svc.export_search({})
    assert content[:2] == b"PK"
    assert svc.db.scalar("SELECT COUNT(*) FROM audit_log WHERE action = 'export'") >= 1
    assert svc.db.scalar("SELECT COUNT(*) FROM access_log WHERE action = 'export_search'") >= 1
