"""بيانات تجريبية عربية واقعية للتدريب."""
from __future__ import annotations

from .arabic import normalize_arabic
from .fingerprint import compute_fingerprint
from .security import hash_password, now_str
from .stores import NORMALIZED_FIELDS

DEMO_EMPLOYEES = [
    {"username": "manager", "full_name": "مدير السجل أحمد الإبراهيم", "role": "manager", "password": "Manager@123"},
    {"username": "supervisor", "full_name": "مشرف السجل سامر الحسن", "role": "supervisor", "password": "Supervisor@123"},
    {"username": "entry", "full_name": "موظف الإدخال ليلى محمد", "role": "entry", "password": "Entry@123"},
    {"username": "viewer", "full_name": "موظف المطالعة نور الحمد", "role": "viewer", "password": "Viewer@123"},
]

DEMO_STORES = [
    {
        "store_number": 1007,
        "address": "حلب - الحمدانية - شارع تشرين - بناء النور - طابق أرضي",
        "real_estate_area": "الحمدانية",
        "minutes_number": "4521",
        "subdivision_number": "12",
        "plot": "117",
        "shop_number": "3",
        "doors": "2",
        "building": "النور",
        "neighborhood": "الحمدانية",
        "street": "تشرين",
        "owner": "محمد أحمد الخالد",
        "owner_id_date": "ب.ق 4521 لعام 2019",
        "investors": "شركة الفورن للتجارة",
        "investors_id_date": "سجل تجاري 12345 لعام 2020",
        "commercial_register_number": "12345",
        "commercial_register_date": "2020-03-01",
        "seizure": "حجز تنفيذي — الأساس 123 لعام 2026 — محكمة حلب",
        "lawsuit_indicators": "دعوى مطالبة مالية",
        "folder": "مجلد 12",
        "store_type": "متجر نهائي",
        "store_date": "2019-05-10",
        "store_elements": "بضاعة كاملة",
        "store_branches": "بدون",
        "managers_and_authorized": "المدير: سامر الحسن",
        "notes": "بيانات تجريبية — المثال الوارد في دليل التصميم",
        "governorate": "حلب",
    },
    {
        "store_number": 1009,
        "address": "حلب - العزيزية - شارع الملك فهد - بناء الريح - محل 7",
        "real_estate_area": "العزيزية",
        "minutes_number": "7781",
        "subdivision_number": "5",
        "plot": "88",
        "shop_number": "7",
        "doors": "1",
        "building": "الريح",
        "neighborhood": "العزيزية",
        "street": "الملك فهد",
        "owner": "علي حسن العلي",
        "owner_id_date": "ب.ق 7781 لعام 2018",
        "investors": "شاغر بسبب شطب السجل",
        "commercial_register_number": "98765",
        "commercial_register_date": "2018-09-03",
        "folder": "مجلد 7",
        "store_type": "يحتاج تدقيق",
        "store_date": "2018-09-03",
        "store_elements": "بدون",
        "store_branches": "بدون",
        "managers_and_authorized": "المدير: علي حسن العلي",
        "notes": "المستثمر شاغر بسبب شطب السجل — يحتاج تدقيق",
        "governorate": "حلب",
    },
    {
        "store_number": 912740,
        "address": "حلب - الجميلية - سوق الجميلية - حانوت 22",
        "real_estate_area": "الجميلية",
        "minutes_number": "3344",
        "subdivision_number": "3",
        "plot": "21",
        "shop_number": "22",
        "doors": "1",
        "building": "سوق الجميلية",
        "neighborhood": "الجميلية",
        "street": "سوق الجميلية",
        "owner": "خالد يوسف الخالد",
        "owner_id_date": "قيد تاجر 912740 لعام 2017",
        "investors": "شركة الشرق للتجارة",
        "investors_id_date": "سجل 55521 لعام 2018",
        "commercial_register_number": "55521",
        "commercial_register_date": "2018-06-12",
        "insurance": "تأمين تجاري ساري",
        "benefit": "انتفاع لصالح شركة الشرق",
        "other_flags": "قيد تاجر مستخرج",
        "folder": "مجلد قيود التجار",
        "store_type": "متجر نهائي",
        "store_date": "2017-11-20",
        "store_elements": "بضاعة كاملة",
        "store_branches": "فرع واحد",
        "managers_and_authorized": "المدير: خالد يوسف الخالد",
        "notes": "مستخرج من قيد تاجر رقم 912740 — يُراجع مع الأصل",
        "governorate": "حلب",
    },
]


def seed_demo(db) -> dict:
    """إنشاء الموظفين التجريبيين والمتاجر إن لم توجد."""
    from .stores import _INSERT_COLUMNS, STORE_COLUMNS

    employees_created = 0
    with db.write() as conn:
        for item in DEMO_EMPLOYEES:
            if db.one("SELECT id FROM employees WHERE username = ?", (item["username"],)):
                continue
            conn.execute(
                """INSERT INTO employees
                   (username, full_name, role, password_hash, must_change, is_active,
                    failed_attempts, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 0, 1, 0, ?, ?)""",
                (item["username"], item["full_name"], item["role"],
                 hash_password(item["password"]), now_str(), now_str()),
            )
            employees_created += 1

    manager = db.one("SELECT * FROM employees WHERE username = 'manager'")
    if manager is None:
        manager = db.one("SELECT * FROM employees ORDER BY id ASC LIMIT 1")

    stores_created = 0
    if manager is not None:
        with db.write() as conn:
            for item in DEMO_STORES:
                if db.one("SELECT id FROM stores WHERE store_number = ?", (item["store_number"],)):
                    continue
                data = dict(item)
                data["registry_id"] = 1
                data["location_fingerprint"] = compute_fingerprint(data)
                for source, target in NORMALIZED_FIELDS.items():
                    data[target] = normalize_arabic(data.get(source, ""))
                now = now_str()
                values = [data.get(col, "") for col in STORE_COLUMNS]
                values.extend([
                    1, data["location_fingerprint"],
                    *[data[target] for target in NORMALIZED_FIELDS.values()],
                    manager["id"], 1, now, now, 1,
                ])
                placeholders = ", ".join(["?"] * len(_INSERT_COLUMNS))
                columns_sql = ", ".join(_INSERT_COLUMNS)
                conn.execute(
                    f"INSERT INTO stores ({columns_sql}) VALUES ({placeholders})", values
                )
                stores_created += 1

    return {"employees_created": employees_created, "stores_created": stores_created}
