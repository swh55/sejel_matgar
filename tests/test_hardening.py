"""اختبارات التحصين الجديد: الترويسات، الضغط، تحديد المعدل، الصحة، سياسة كلمات المرور، النسخ الاحتياطي."""
from __future__ import annotations

import io
import json

import pytest

from common.db import Database
from common.seed import seed_demo
from common.service import Service
from common.validators import validate_password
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
    application = create_app(
        {"db_path": str(db_path), "secret_key": "test-secret", "log_file": ""},
        testing=True,
    )
    application.config["CSRF_ENABLED"] = False
    return application


def login(client, username="manager", password=None):
    return client.post(
        "/login",
        data={"username": username, "password": password or PASSWORDS[username]},
        follow_redirects=False,
    )


# --------------------------------------------------------------- ترويسات الحماية
def test_security_headers_on_public_pages(app):
    client = app.test_client()
    response = client.get("/login")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    assert "noindex" in response.headers["X-Robots-Tag"]
    assert "Content-Security-Policy" in response.headers
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]


def test_csp_blocks_inline_scripts(app):
    client = app.test_client()
    response = client.get("/login")
    csp = response.headers["Content-Security-Policy"]
    assert "script-src 'self'" in csp
    assert "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]


def test_robots_txt_disallows_all(app):
    client = app.test_client()
    response = client.get("/robots.txt")
    assert response.status_code == 200
    assert "Disallow: /" in response.get_data(as_text=True)


def test_health_endpoint(app):
    client = app.test_client()
    response = client.get("/api/health")
    assert response.status_code == 200
    data = json.loads(response.get_data(as_text=True))
    assert data["ok"] is True
    assert data["status"] == "ok"
    assert data["version"]
    # لا معلومات حساسة في نقطة الصحة العامة
    assert "db_path" not in data


# ---------------------------------------------------------------------- الضغط
def test_gzip_compression(app):
    client = app.test_client()
    response = client.get("/login", headers={"Accept-Encoding": "gzip"})
    assert response.headers.get("Content-Encoding") == "gzip"
    assert "Accept-Encoding" in response.headers.get("Vary", "")
    body = response.get_data()
    import gzip as gzip_lib

    decompressed = gzip_lib.decompress(body)
    assert "تسجيل الدخول".encode() in decompressed


def test_gzip_skipped_without_acceptance(app):
    client = app.test_client()
    response = client.get("/login", headers={"Accept-Encoding": "identity"})
    assert response.headers.get("Content-Encoding") != "gzip"


# ------------------------------------------------------------- تحديد معدل الدخول
def test_login_rate_limit(app):
    app.extensions["login_limiter"].max_attempts = 3
    app.extensions["login_limiter"].window_seconds = 60
    client = app.test_client()
    for _ in range(3):
        response = client.post("/login", data={"username": "manager", "password": "wrong"})
        assert response.status_code == 200
    blocked = client.post("/login", data={"username": "manager", "password": "wrong"})
    assert blocked.status_code == 429
    assert "محاولات دخول كثيرة" in blocked.get_data(as_text=True)


def test_login_rate_limit_resets_after_success(app):
    """الدخول الناجح يصفّر عدّاد الـ IP حتى مع تكرار المحاولات بعده."""
    limiter = app.extensions["login_limiter"]
    limiter.max_attempts = 5
    limiter.window_seconds = 120
    client = app.test_client()
    client.post("/login", data={"username": "manager", "password": "wrong"})
    assert login(client, "manager").status_code == 302
    client.post("/logout")
    # أربع محاولات خاطئة بعد التصفير: لولا التصفير لبلغ المجموع 6 وتجاوز حد 5
    for _ in range(4):
        response = client.post(
            "/login", data={"username": "manager", "password": "wrong"}
        )
        assert response.status_code == 200, "يجب ألا يُحظر الـ IP بعد تصفير العدّاد"


# ------------------------------------------------------------------ كلمات المرور
def test_password_rejects_username_inside():
    errors = validate_password("manager@2026x", username="manager")
    assert any("اسم المستخدم" in message for message in errors)


def test_password_rejects_first_name_inside():
    errors = validate_password("Ahmad@2026x", full_name="أحمد محمد الخالد")
    assert not any("اسمك الأول" in message for message in errors)  # الاسم عربي وكلمة المرور لاتينية
    errors = validate_password("أحمد2026x", full_name="أحمد محمد الخالد")
    assert any("اسمك الأول" in message for message in errors)


def test_password_rejects_common_passwords():
    for weak in ("password1", "qwerty123", "123456789"):
        errors = validate_password(weak)
        assert any("شائعة" in message for message in errors), weak


def test_password_accepts_strong_password():
    assert validate_password("Zujah#2026q", username="manager") == []


# --------------------------------------------------------------------- المرفقات
def test_attachment_rejects_fake_pdf(app):
    client = app.test_client()
    login(client)
    data = {"files": (io.BytesIO("ملف نصي ليس PDF".encode()), "عقد.pdf")}
    response = client.post(
        "/stores/1/attachments", data=data, content_type="multipart/form-data"
    )
    assert response.status_code == 200
    assert "لا يطابق امتداده" in response.get_data(as_text=True)


def test_attachment_accepts_real_png(app):
    client = app.test_client()
    login(client)
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    data = {"files": (io.BytesIO(png), "صورة.png")}
    response = client.post(
        "/stores/1/attachments", data=data, content_type="multipart/form-data"
    )
    assert response.status_code == 200
    assert "لا يطابق امتداده" not in response.get_data(as_text=True)


# ------------------------------------------------------------- النسخ الاحتياطي
def test_backup_retention_removes_old_copies(tmp_path):
    db = Database(tmp_path / "svc.db")
    db.open(create=True)
    seed_demo(db)
    service = Service(db, "اختبار")
    service.login("manager", "Manager@123")
    folder = tmp_path / "backups"
    for _ in range(4):
        service.backup(str(folder), keep=2)
    remaining = sorted(folder.glob("sejel_*.db"))
    assert len(remaining) == 2
    log_text = (folder / "backup.log").read_text(encoding="utf-8")
    # النسختان الأخيرتان حذفتا الأقدم تدريجيًا
    assert log_text.count("removed_old=1") == 2
    db.close()


def test_backup_logs_backup_action(tmp_path):
    db = Database(tmp_path / "svc.db")
    db.open(create=True)
    seed_demo(db)
    service = Service(db, "اختبار")
    service.login("manager", "Manager@123")
    service.backup(str(tmp_path / "bk"))
    row = db.one("SELECT * FROM audit_log WHERE action = 'backup'")
    assert row is not None
    assert "نسخة احتياطية" in row["reason"]
    db.close()


def test_audit_migration_from_old_schema(tmp_path):
    """قاعدة قديمة بلا فعل backup تُرقَّى تلقائيًا مع الحفاظ على الأسطر."""
    db = Database(tmp_path / "old.db")
    db.open(create=True)
    seed_demo(db)
    # محاكاة القيد القديم: إسقاط الفعل backup من القيد
    conn = db.conn
    from common.audit import log

    log(conn, None, "login", reason="سطر تاريخي قبل الترقية")
    conn.commit()
    rows_before = db.scalar("SELECT COUNT(*) FROM audit_log")
    assert rows_before >= 1
    conn.execute("PRAGMA foreign_keys=OFF")
    conn.execute("BEGIN")
    conn.execute(
        """CREATE TABLE audit_log_old (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            occurred_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
            employee_id INTEGER, employee_name TEXT NOT NULL DEFAULT '',
            action TEXT NOT NULL CHECK (action IN ('insert','update','login','logout')),
            table_name TEXT NOT NULL DEFAULT '', store_id INTEGER, store_number TEXT,
            registry_id INTEGER, field TEXT, old_value TEXT, new_value TEXT,
            reason TEXT, machine_name TEXT, app_name TEXT, details_json TEXT)"""
    )
    conn.execute("INSERT INTO audit_log_old SELECT * FROM audit_log")
    conn.execute("DROP TABLE audit_log")
    conn.execute("ALTER TABLE audit_log_old RENAME TO audit_log")
    conn.execute("DROP TRIGGER IF EXISTS trg_audit_no_update")
    conn.execute("DROP TRIGGER IF EXISTS trg_audit_no_delete")
    conn.commit()
    conn.execute("PRAGMA foreign_keys=ON")

    from common.migrations import upgrade_audit_action_check

    assert upgrade_audit_action_check(db) is True
    assert getattr(db, "audit_supports_backup", False) is True
    # الأسطر القديمة محفوظة
    assert db.scalar("SELECT COUNT(*) FROM audit_log") == rows_before
    assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE reason='سطر تاريخي قبل الترقية'") == 1
    # الفعل الجديد مقبول الآن
    log(conn, None, "backup", reason="اختبار الترقية")
    conn.commit()
    assert db.scalar("SELECT COUNT(*) FROM audit_log WHERE action='backup'") == 1
    # مشغّلا الحماية أعيد إنشاؤهما
    triggers = {
        row["name"]
        for row in db.query("SELECT name FROM sqlite_master WHERE type='trigger'")
    }
    assert "trg_audit_no_update" in triggers
    assert "trg_audit_no_delete" in triggers
    db.close()


# ----------------------------------------------------------------- إعادة التجزئة
def test_needs_rehash_false_for_current_params():
    from common.security import hash_password, needs_rehash

    assert needs_rehash(hash_password("Zujah#2026q")) is False


# ------------------------------------------------------------- إحصاءات التقارير
def test_report_summary_monthly_series(tmp_path):
    db = Database(tmp_path / "svc.db")
    db.open(create=True)
    seed_demo(db)
    service = Service(db, "اختبار")
    service.login("manager", "Manager@123")
    summary = service.report_summary()
    assert "monthly" in summary
    assert "by_governorate" in summary
    assert summary["total_stores"] >= 3
    assert summary["active_stores"] >= 3
    db.close()
