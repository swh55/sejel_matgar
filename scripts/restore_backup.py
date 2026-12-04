"""استعادة نسخة احتياطية إلى قاعدة البيانات (أوقف الخادم أولًا)."""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def restore(backup_path: Path, db_path: Path, force: bool = False) -> None:
    if not backup_path.exists():
        raise FileNotFoundError(f"النسخة الاحتياطية غير موجودة: {backup_path}")
    source = sqlite3.connect(str(backup_path))
    check = source.execute("PRAGMA integrity_check").fetchone()[0]
    if check != "ok":
        source.close()
        raise RuntimeError("النسخة الاحتياطية تالفة")
    if db_path.exists() and not force:
        source.close()
        raise RuntimeError("قاعدة البيانات موجودة. استخدم --force للاستبدال بعد إيقاف الخادم.")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    destination = sqlite3.connect(str(db_path))
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="استعادة نسخة احتياطية")
    parser.add_argument("backup", help="مسار ملف النسخة الاحتياطية")
    parser.add_argument("--db", default=str(ROOT / "database" / "sejel.db"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    restore(Path(args.backup), Path(args.db), args.force)
    print("تمت الاستعادة إلى:", args.db)
    print("أعد تشغيل الخادم الآن.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
