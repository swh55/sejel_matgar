from __future__ import annotations

import pytest

from .conftest import login


def test_reports_summary(svc):
    login(svc, "viewer")
    summary = svc.report_summary()
    assert summary["total_stores"] >= 3
    assert summary["active_stores"] >= 3
    assert summary["flags"]["seizure"] >= 1
    assert summary["pending_corrections"] == 0
    assert svc.db.scalar("SELECT COUNT(*) FROM access_log WHERE action = 'view_report'") >= 1


def test_report_created_in_period(svc):
    login(svc, "manager")
    from common.security import now_str
    today = now_str()[:10]
    result = svc.report_created(today, today)
    assert result["count"] >= 3


def test_employee_activity_report(svc):
    login(svc, "manager")
    data = svc.report_employee_activity()
    assert isinstance(data["items"], list)
    assert any(x["action"] == "login" for x in data["items"])


def test_login_log_requires_manager(svc):
    login(svc, "viewer")
    from common.errors import ServiceError
    with pytest.raises(ServiceError) as exc:
        svc.report_login_log()
    assert exc.value.status == 403
    svc.logout()
    login(svc, "manager")
    data = svc.report_login_log()
    assert isinstance(data["items"], list)


def test_employee_activity_endpoint(svc):
    login(svc, "manager")
    target = svc.db.one("SELECT * FROM employees WHERE username = 'entry'")
    data = svc.employee_activity(target["id"])
    assert "failed_login_count" in data


def test_backup_creates_valid_copy(svc, tmp_path):
    import sqlite3
    login(svc, "manager")
    target = svc.backup(str(tmp_path))
    assert target.exists()
    conn = sqlite3.connect(str(target))
    try:
        assert conn.execute("SELECT COUNT(*) FROM stores").fetchone()[0] >= 3
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    finally:
        conn.close()
    assert (tmp_path / "backup.log").exists()
