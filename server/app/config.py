"""إعدادات الخادم المركزي — تُقرأ من متغيرات البيئة مع قيم افتراضية آمنة."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")
DATABASE_DIR = BASE_DIR / "database"
SAMPLE_DIR = BASE_DIR / "sample_data"
IMPORT_DIR = BASE_DIR / "imports"
BACKUP_DIR = BASE_DIR / "backups"

_db_path = Path(os.getenv("SEJEL_DB_PATH", str(DATABASE_DIR / "sejel.db")))
DB_PATH = _db_path if _db_path.is_absolute() else BASE_DIR / _db_path

# مفتاح توقيع الجلسات — يجب تغييره في الإنتاج
SECRET_KEY = os.getenv("SEJEL_SECRET_KEY", "change-this-secret-before-production-9f3a")

HOST = os.getenv("SEJEL_HOST", "0.0.0.0")
PORT = int(os.getenv("SEJEL_PORT", "8000"))

REGISTRY_ID = int(os.getenv("SEJEL_REGISTRY_ID", "1"))
REGISTRY_NAME = os.getenv("SEJEL_REGISTRY_NAME", "أمانة السجل التجاري بحلب")

SESSION_HOURS = int(os.getenv("SEJEL_SESSION_HOURS", "8"))
MAX_FAILED_ATTEMPTS = int(os.getenv("SEJEL_MAX_FAILED_ATTEMPTS", "2"))
LOCK_MINUTES = int(os.getenv("SEJEL_LOCK_MINUTES", "15"))
GRANT_MINUTES = int(os.getenv("SEJEL_GRANT_MINUTES", "10"))

LOG_SEARCH = os.getenv("SEJEL_LOG_SEARCH", "1") == "1"
BACKUP_RETENTION_DAYS = int(os.getenv("SEJEL_BACKUP_RETENTION_DAYS", "30"))

DEFAULT_PAGE_SIZE = int(os.getenv("SEJEL_DEFAULT_PAGE_SIZE", "20"))
MAX_PAGE_SIZE = int(os.getenv("SEJEL_MAX_PAGE_SIZE", "100"))
MAX_EXPORT_ROWS = int(os.getenv("SEJEL_MAX_EXPORT_ROWS", "50000"))

IMPORT_BATCH_SIZE = int(os.getenv("SEJEL_IMPORT_BATCH_SIZE", "500"))

APP_NAME = "نظام سجل المتجر — أمانة السجل التجاري بحلب"
APP_VERSION = "1.0.0"
