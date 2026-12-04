"""تهيئة بيانات تجريبية للتدريب."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common.config import default_db_path  # noqa: E402
from common.db import Database  # noqa: E402
from common.seed import seed_demo  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="بيانات تجريبية")
    parser.add_argument("--db", default=str(default_db_path()))
    args = parser.parse_args()

    db = Database(args.db)
    db.open(create=True)
    try:
        result = seed_demo(db)
    finally:
        db.close()
    print("تمت التهيئة:", result)
    print("حسابات التجربة: manager / supervisor / entry / viewer")
    print("كلمات المرور: Manager@123 / Supervisor@123 / Entry@123 / Viewer@123")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
