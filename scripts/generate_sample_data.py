"""توليد قالب الاستيراد وملف المتاجر التجريبي وseed.sql."""
from __future__ import annotations

import sys
from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from server.app import seed  # noqa: E402
from server.app.services.import_service import TEMPLATE_COLUMNS, create_template  # noqa: E402
from server.app.utils.arabic_normalization import normalize_arabic  # noqa: E402
from server.app.utils.fingerprints import compute_fingerprint  # noqa: E402
from server.app.utils.security import hash_password  # noqa: E402
from server.app.services.stores_service import NORMALIZED_FIELDS  # noqa: E402


def q(value) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("'", "''") + "'"


def main() -> int:
    sample_dir = ROOT / "sample_data"
    sample_dir.mkdir(parents=True, exist_ok=True)
    template_path = sample_dir / "import_template.xlsx"
    create_template(template_path)

    wb = Workbook()
    ws = wb.active
    ws.title = "المتاجر"
    ws.sheet_view.rightToLeft = True
    ws.append([label for _, label in TEMPLATE_COLUMNS])
    for store in seed.DEMO_STORES:
        ws.append([store.get(field, "") for field, _ in TEMPLATE_COLUMNS])
    for index, (_, label) in enumerate(TEMPLATE_COLUMNS, start=1):
        ws.column_dimensions[ws.cell(row=1, column=index).column_letter].width = max(14, min(42, len(label) + 12))
    wb.save(sample_dir / "sample_stores.xlsx")

    lines = [
        "-- بيانات تجريبية عربية واقعية — تُنفّذ بعد schema.sql وindexes.sql وtriggers.sql",
        "-- كلمات المرور: Manager@123 / Supervisor@123 / Entry@123 / Viewer@123",
        "PRAGMA foreign_keys = ON;",
        "",
        "INSERT OR IGNORE INTO employees (id, username, full_name, role, password_hash, must_change, is_active, failed_attempts, created_at, updated_at) VALUES",
    ]
    for index, item in enumerate(seed.DEMO_EMPLOYEES, start=1):
        lines.append(
            f"({index}, {q(item['username'])}, {q(item['full_name'])}, {q(item['role'])}, "
            f"{q(hash_password(item['password']))}, 0, 1, 0, datetime('now','localtime'), datetime('now','localtime'))"
            + ("," if index < len(seed.DEMO_EMPLOYEES) else ";")
        )
    lines.append("")
    lines.append("INSERT OR IGNORE INTO stores (")
    columns = [field for field, _ in TEMPLATE_COLUMNS] + [
        "registry_id", "location_fingerprint", "created_by", "is_active",
        "created_at", "updated_at", "row_version",
    ] + list(NORMALIZED_FIELDS.values())
    lines.append(", ".join(columns))
    lines.append(") VALUES")
    store_lines = []
    for store in seed.DEMO_STORES:
        data = dict(store)
        data["registry_id"] = 1
        data["created_by"] = 1
        data["is_active"] = 1
        data["created_at"] = "datetime('now','localtime')"
        data["updated_at"] = "datetime('now','localtime')"
        data["row_version"] = 1
        data["location_fingerprint"] = compute_fingerprint(data)
        for source, target in NORMALIZED_FIELDS.items():
            data[target] = normalize_arabic(data.get(source, ""))
        values = []
        for column in columns:
            value = data.get(column, "")
            if column in ("created_at", "updated_at"):
                values.append("datetime('now','localtime')")
            elif column in ("registry_id", "created_by", "is_active", "row_version", "store_number"):
                values.append(str(int(value)))
            else:
                values.append(q(value))
        store_lines.append("(" + ", ".join(values) + ")")
    lines.append(",\n".join(store_lines) + ";")
    lines.append("")
    (ROOT / "database" / "seed.sql").write_text("\n".join(lines), encoding="utf-8")
    print("تم توليد:", template_path)
    print("تم توليد:", sample_dir / "sample_stores.xlsx")
    print("تم توليد: database/seed.sql")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
