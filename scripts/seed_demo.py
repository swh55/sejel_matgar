"""تهيئة قاعدة البيانات وبيانات تجريبية عربية."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.app import database, seed  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="بيانات تجريبية")
    parser.add_argument("--db", default="")
    args = parser.parse_args()
    database.init_db(args.db or None)
    database.init_schema()
    with database.write_session() as db:
        result = seed.seed_demo(db)
    print("تمت التهيئة:", result)
    print("حسابات التجربة: manager / supervisor / entry / viewer")
    print("كلمات المرور: Manager@123 / Supervisor@123 / Entry@123 / Viewer@123")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
