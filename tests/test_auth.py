from __future__ import annotations

import pytest

from common.errors import ServiceError
from common.service import Service

from .conftest import DEMO_PASSWORDS, login


def test_login_success_and_audit(svc):
    result = login(svc, "manager")
    assert result["employee"]["role"] == "manager"
    row = svc.db.one("SELECT * FROM audit_log WHERE action = 'login' ORDER BY id DESC LIMIT 1")
    assert row["employee_name"] == "مدير السجل أحمد الإبراهيم"
    assert row["app_name"] == "اختبار"


def test_failed_login_locks_after_two_attempts(svc):
    for _ in range(2):
        with pytest.raises(ServiceError) as exc:
            svc.login("entry", "wrong")
        assert exc.value.status in (401, 423)
    with pytest.raises(ServiceError) as exc:
        svc.login("entry", DEMO_PASSWORDS["entry"])
    assert exc.value.status == 423
    assert "مقفل" in exc.value.message

    failures = svc.db.query("SELECT COUNT(*) AS c FROM audit_log WHERE action = 'login_failed'") [0]["c"]
    assert failures >= 2
    employee = svc.db.one("SELECT * FROM employees WHERE username = 'entry'")
    assert employee["locked_until"] is not None


def test_first_login_forces_password_change(svc):
    login(svc, "manager")
    created = svc.create_employee({
        "username": "newclerk",
        "full_name": "موظف جديد للتجربة",
        "role": "entry",
    })
    temp_password = created["temp_password"]

    fresh = Service(svc.db, "اختبار-موظف")
    result = fresh.login("newclerk", temp_password)
    assert result["must_change"] is True

    fresh.change_password(temp_password, "NewPass@123")
    assert fresh.me()["employee"]["must_change"] is False

    with pytest.raises(ServiceError):
        fresh.login("newclerk", temp_password)
    ok = fresh.login("newclerk", "NewPass@123")
    assert ok["must_change"] is False


def test_logout_blocks_operations(svc):
    login(svc, "supervisor")
    svc.logout()
    with pytest.raises(ServiceError) as exc:
        svc.search_stores({})
    assert exc.value.status == 401


def test_viewer_cannot_create_store(svc):
    login(svc, "viewer")
    with pytest.raises(ServiceError) as exc:
        svc.create_store({"store_number": "3001", "address": "حلب - عنوان تجريبي طويل"})
    assert exc.value.status == 403
    row = svc.db.one("SELECT * FROM audit_log WHERE action = 'permission_denied' ORDER BY id DESC")
    assert row is not None


def test_inactive_employee_cannot_login(svc):
    login(svc, "manager")
    viewer = svc.db.one("SELECT * FROM employees WHERE username = 'viewer'")
    svc.employee_action(viewer["id"], "deactivate")
    with pytest.raises(ServiceError) as exc:
        svc.login("viewer", DEMO_PASSWORDS["viewer"])
    assert exc.value.status == 403


def test_password_policy(svc):
    login(svc, "manager")
    with pytest.raises(ServiceError) as exc:
        svc.change_password(DEMO_PASSWORDS["manager"], "short")
    assert "8 أحرف" in exc.value.message


def test_wrong_current_password_logs_denied(svc):
    login(svc, "manager")
    with pytest.raises(ServiceError) as exc:
        svc.change_password("wrong-password", "NewPass@123")
    assert exc.value.status == 400
    row = svc.db.one("SELECT * FROM audit_log WHERE action = 'permission_denied' ORDER BY id DESC")
    assert "كلمة مرور" in row["reason"]
