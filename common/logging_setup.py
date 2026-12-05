"""إعداد سجل الأحداث: ملف دوّار بجوار قاعدة البيانات + خرج المعيار."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
LOG_DATEFMT = "%Y-%m-%d %H:%M:%S"
MAX_BYTES = 2_000_000
BACKUP_COUNT = 5


def setup_logging(log_path: str | Path | None = None, level: int = logging.INFO) -> Path | None:
    """تهيئة السجل الجذري: خرج المعيار + ملف دوّار اختياري.

    يعيد ضبط المعالجات السابقة حتى يمكن استدعاؤه عند كل تشغيل،
    ويخفض ضجيج مكتبة werkzeug إلى التحذيرات فقط.
    """
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    path: Path | None = None
    if log_path:
        path = Path(log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                path, maxBytes=MAX_BYTES, backupCount=BACKUP_COUNT, encoding="utf-8"
            )
        )
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        datefmt=LOG_DATEFMT,
        handlers=handlers,
        force=True,
    )
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    return path
