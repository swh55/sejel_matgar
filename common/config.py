"""إعدادات التطبيقين: مسار قاعدة البيانات واسم الجهاز."""
from __future__ import annotations

import json
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE_DIR = ROOT / "database"

APP_NAMES = {
    "admin": "تطبيق الإدارة",
    "user": "تطبيق المستخدمين",
}

REGISTRY_ID = 1
REGISTRY_NAME = "أمانة السجل التجاري بحلب"

# سياسات عامة
MAX_FAILED_ATTEMPTS = 2
LOCK_MINUTES = 15
GRANT_MINUTES = 10
PASSWORD_MIN_LENGTH = 8
MAX_EXPORT_ROWS = 50000
IMPORT_BATCH_SIZE = 500


def is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def default_db_path() -> Path:
    """المسار الافتراضي لقاعدة البيانات."""
    if is_frozen():
        return Path(sys.executable).parent / "database" / "sejel.db"
    return DATABASE_DIR / "sejel.db"


def config_path(app_kind: str) -> Path:
    if is_frozen():
        base = Path(os.getenv("APPDATA", str(Path.home()))) / "SejelMatgar"
        base.mkdir(parents=True, exist_ok=True)
        return base / f"{app_kind}_config.json"
    return DATABASE_DIR / f"{app_kind}_config.json"


def load_config(app_kind: str) -> dict:
    path = config_path(app_kind)
    config: dict = {}
    if path.exists():
        try:
            config = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            config = {}
    config.setdefault("db_path", str(default_db_path()))
    config.setdefault("device_name", socket.gethostname() or "PC")
    config.setdefault("remember_username", True)
    config.setdefault("last_username", "")
    return config


def save_config(app_kind: str, config: dict) -> None:
    path = config_path(app_kind)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
