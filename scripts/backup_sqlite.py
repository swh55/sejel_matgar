"""نسخ احتياطي آمن لقاعدة SQLite عبر Backup API."""
from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def backup(db_path: Path, backup_dir: Path, retention_days: int = 30) -> Path:
    if not db_path.exists():
        raise FileNotFoundError(f"قاعدة البيانات غير موجودة: {db_path}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"sejel_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    source = sqlite3.connect(str(db_path))
    destination = sqlite3.connect(str(target))
    try:
        source.backup(destination)
        check = destination.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            raise RuntimeError(f"فشل فحص سلامة النسخة: {check}")
    finally:
        destination.close()
        source.close()

    try:
        with open(backup_dir / "backup.log", "a", encoding="utf-8") as log:
            log.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\t{target}\t{target.stat().st_size} bytes\n")
    except OSError:
        pass

    cutoff = datetime.now() - timedelta(days=retention_days)
    for old in backup_dir.glob("sejel_*.db"):
        try:
            stamp = old.stem.replace("sejel_", "")
            created = datetime.strptime(stamp, "%Y%m%d_%H%M%S")
        except ValueError:
            continue
        if created < cutoff:
            old.unlink(missing_ok=True)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="نسخة احتياطية")
    parser.add_argument("--db", default=str(ROOT / "database" / "sejel.db"))
    parser.add_argument("--backup-dir", default=str(ROOT / "backups"))
    parser.add_argument("--retention-days", type=int, default=30)
    args = parser.parse_args()
    path = backup(Path(args.db), Path(args.backup_dir), args.retention_days)
    print("تم إنشاء النسخة الاحتياطية:", path)
    print("الاحتفاظ:", args.retention_days, "يومًا")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
