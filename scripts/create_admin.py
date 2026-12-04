"""إنشاء حساب مدير أول — يُشغّل مرة واحدة على الخادم."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.app import database, models  # noqa: E402
from server.app.utils.security import generate_temp_password, hash_password, now_str  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="إنشاء مدير النظام")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--full-name", default="مدير النظام")
    parser.add_argument("--password", default="")
    parser.add_argument("--db", default="")
    args = parser.parse_args()

    database.init_db(args.db or None)
    database.init_schema()
    with database.write_session() as db:
        if db.query(models.Employee).filter(models.Employee.username == args.username).first():
            print(f"اسم المستخدم {args.username} موجود مسبقًا.")
            return 1
        password = args.password or generate_temp_password(14)
        db.add(models.Employee(
            username=args.username,
            full_name=args.full_name,
            role="manager",
            password_hash=hash_password(password),
            must_change=1,
            is_active=1,
            created_at=now_str(),
            updated_at=now_str(),
        ))
        db.flush()
    print("=" * 48)
    print("تم إنشاء حساب المدير:")
    print(f"اسم المستخدم : {args.username}")
    print(f"كلمة المرور  : {password}")
    print("سيُطلب تغيير كلمة المرور عند أول دخول.")
    print("=" * 48)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
