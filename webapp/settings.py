"""إعدادات واجهة الويب: مسار قاعدة البيانات، المنفذ، مفتاح الجلسة.

تُحفظ في ملف JSON واحد بجوار قاعدة البيانات عند التشغيل من المصدر،
وفي %APPDATA%\\SejelMatgar عند التشغيل من ملف EXE.
"""
from __future__ import annotations

import json
import os
import secrets
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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


def load_settings(overrides: dict | None = None) -> dict:
    """قراءة الإعدادات وإنشاء ما ينقصها (مفتاح جلسة عشوائي، منفذ، جهاز)."""
    path = settings_path()
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            data = {}
    data.setdefault("db_path", str(default_db_path()))
    data.setdefault("port", 5000)
    data.setdefault("machine_name", socket.gethostname() or "PC")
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
