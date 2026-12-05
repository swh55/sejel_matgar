"""إعدادات واجهة الويب: مسار قاعدة البيانات، المنفذ، مفتاح الجلسة.

تُحفظ في ملف JSON واحد بجوار قاعدة البيانات عند التشغيل من المصدر،
وفي %APPDATA%\\SejelMatgar عند التشغيل من ملف EXE.

يمكن تجاوز القيم بمتغيرات البيئة دون تعديل الملف:
  SEJEL_DB            مسار قاعدة البيانات
  SEJEL_PORT          منفذ الاستماع
  SEJEL_HOST          عنوان الاستماع (افتراضي 0.0.0.0)
  SEJEL_SECRET        مفتاح الجلسة
  SEJEL_SESSION_HOURS عمر الجلسة بالساعات
  SEJEL_COOKIE_SECURE إرسال كوكي الجلسة عبر HTTPS فقط (true/false)
  SEJEL_BACKUP_KEEP   عدد النسخ الاحتياطية المحفوظة
  SEJEL_LOG           مسار ملف سجل الأحداث
  SEJEL_IDLE_LOGOUT   دقائق الخمول قبل الخروج التلقائي (0 = معطَّل)
"""
from __future__ import annotations

import json
import os
import secrets
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DEFAULTS: dict = {
    "db_path": None,  # يُملأ لاحقًا وفق بيئة التشغيل
    "port": 5000,
    "host": "0.0.0.0",
    "machine_name": "",
    "session_hours": 12,
    "cookie_secure": False,
    "backup_keep": 20,
    "log_file": "",
    "login_rate_limit": "10/300",
    "idle_logout_minutes": 0,
}

ENV_MAP: dict[str, str] = {
    "db_path": "SEJEL_DB",
    "port": "SEJEL_PORT",
    "host": "SEJEL_HOST",
    "secret_key": "SEJEL_SECRET",
    "session_hours": "SEJEL_SESSION_HOURS",
    "cookie_secure": "SEJEL_COOKIE_SECURE",
    "backup_keep": "SEJEL_BACKUP_KEEP",
    "log_file": "SEJEL_LOG",
    "login_rate_limit": "SEJEL_RATE_LIMIT",
    "idle_logout_minutes": "SEJEL_IDLE_LOGOUT",
}


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def app_data_dir() -> Path:
    """مجلد البيانات: %APPDATA%\\SejelMatgar في النسخة المبنية، ومجلد database من المصدر."""
    if is_frozen():
        base = Path(os.getenv("APPDATA", str(Path.home()))) / "SejelMatgar"
    else:
        base = ROOT / "database"
    base.mkdir(parents=True, exist_ok=True)
    return base


def settings_path() -> Path:
    return app_data_dir() / "webapp_config.json"


def default_db_path() -> Path:
    if is_frozen():
        return app_data_dir() / "sejel.db"
    return ROOT / "database" / "sejel.db"


def default_backup_dir() -> Path:
    return Path(load_settings()["db_path"]).parent / "backups"


def new_secret_key() -> str:
    return secrets.token_hex(32)


def _env_value(key: str):
    """قراءة متغير البيئة المقابل للإعداد مع تحويل النوع."""
    env_name = ENV_MAP.get(key)
    if not env_name:
        return None
    raw = os.getenv(env_name)
    if raw is None or raw == "":
        return None
    if key == "port":
        try:
            return int(raw)
        except ValueError:
            return None
    if key == "session_hours":
        try:
            return max(1, int(raw))
        except ValueError:
            return None
    if key == "backup_keep":
        try:
            return max(1, int(raw))
        except ValueError:
            return None
    if key == "idle_logout_minutes":
        try:
            return max(0, int(raw))
        except ValueError:
            return None
    if key == "cookie_secure":
        return raw.strip().lower() in ("1", "true", "yes", "on")
    return raw


def load_settings(overrides: dict | None = None) -> dict:
    """قراءة الإعدادات: الملف ثم متغيرات البيئة ثم القيم الافتراضية."""
    path = settings_path()
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {}
    data.setdefault("db_path", str(default_db_path()))
    data.setdefault("machine_name", socket.gethostname() or "PC")
    for key, default in DEFAULTS.items():
        data.setdefault(key, default)
    data.setdefault("port", 5000)

    # متغيرات البيئة تتقدم على الملف (للنشر السريع دون تعديل الملفات)
    for key in ENV_MAP:
        value = _env_value(key)
        if value is not None:
            data[key] = value

    if not data.get("secret_key"):
        data["secret_key"] = new_secret_key()
    if not path.exists():
        save_settings(data)
    if overrides:
        data.update(overrides)
    return data


def save_settings(data: dict) -> None:
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def lan_ip() -> str:
    """أفضل عنوان محلي متاح للشبكة المحلية (بدون اتصال خارجي فعلي)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
    except OSError:
        ip = "127.0.0.1"
    finally:
        sock.close()
    return ip
