"""إنشاء حساب مدير أول على قاعدة البيانات — يُشغّل مرة واحدة."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from common.config import default_db_path  # noqa: E402
from common.db import Database  # noqa: E402
from common.employees import create_employee_record  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="إنشاء مدير النظام")
    parser.add_argument("--db", default=str(default_db_path()))
    parser.add_argument("--username", default="admin")
    parser.add_argument("--full-name", default="مدير النظام")
    parser.add_argument("--password", default="")
    args = parser.parse_args()

    db = Database(args.db)
    db.open(create=True)
    try:
        result = create_employee_record(
            db,
            {"username": args.username, "full_name": args.full_name,
             "role": "manager", "password": args.password},
            actor=None, machine="script", app="سكربت الإنشاء",
        )
    finally:
        db.close()
    print("=" * 48)
    print("تم إنشاء حساب المدير:")
    print(f"قاعدة البيانات : {args.db}")
    print(f"اسم المستخدم   : {result['username']}")
    if result.get("temp_password"):
        print(f"كلمة المرور    : {result['temp_password']}")
    print("سيُطلب تغيير كلمة المرور عند أول دخول.")
    print("=" * 48)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
