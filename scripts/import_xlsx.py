"""استيراد ملف XLSX من سطر الأوامر."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.app import database, models  # noqa: E402
from server.app.services.import_service import import_workbook  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="استيراد متاجر من Excel")
    parser.add_argument("file", help="مسار ملف XLSX")
    parser.add_argument("--employee", default="manager", help="اسم مستخدم الموظف المشغّل")
    parser.add_argument("--db", default="")
    args = parser.parse_args()

    database.init_db(args.db or None)
    database.init_schema()
    db = database.SessionLocal()
    try:
        employee = db.query(models.Employee).filter(models.Employee.username == args.employee).first()
        if employee is None:
            print(f"الموظف {args.employee} غير موجود. أنشئ المدير أولًا.")
            return 1
        employee_id, employee_name = employee.id, employee.full_name
    finally:
        db.close()

    result = import_workbook(args.file, employee_id, employee_name, request=None)
    print("اسم الملف:", result["file_name"])
    print("إجمالي السجلات:", result["total_rows"])
    print("المدرجة:", result["inserted"])
    print("المرفوضة:", result["rejected"])
    print("تحتاج مراجعة:", result["review"])
    print("تقرير الأخطاء:", result["report_path"])
    for line in result["errors"][:20]:
        print(" -", line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
