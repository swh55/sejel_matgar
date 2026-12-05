"""ترحيل قاعدة البيانات: إضافة الحقول والجداول الجديدة وبذر قوائم القيم.

يعمل على قواعد بيانات قديمة وأنشأتها النسخة الجديدة دون فقدان أي بيانات.
"""
from __future__ import annotations

NEW_STORE_COLUMNS: dict[str, str] = {
    "owner_type": "TEXT NOT NULL DEFAULT ''",
    "owner_doc_type": "TEXT NOT NULL DEFAULT ''",
    "owner_doc_authority": "TEXT NOT NULL DEFAULT ''",
    "owner_doc_number": "TEXT NOT NULL DEFAULT ''",
    "owner_doc_date": "TEXT NOT NULL DEFAULT ''",
    "owner_doc_notes": "TEXT NOT NULL DEFAULT ''",
    "minutes_suffix": "TEXT NOT NULL DEFAULT ''",
    "subdivision_suffix": "TEXT NOT NULL DEFAULT ''",
    "street_type": "TEXT NOT NULL DEFAULT ''",
    "commercial_register_status": "TEXT NOT NULL DEFAULT ''",
    "investor_is_owner": "INTEGER NOT NULL DEFAULT 0",
    "investor_doc_type": "TEXT NOT NULL DEFAULT ''",
    "investor_doc_number": "TEXT NOT NULL DEFAULT ''",
    "investor_doc_date": "TEXT NOT NULL DEFAULT ''",
    "investor_lease_duration": "TEXT NOT NULL DEFAULT ''",
    "investor_lease_from": "TEXT NOT NULL DEFAULT ''",
    "investor_lease_to": "TEXT NOT NULL DEFAULT ''",
    "investor_doc_authority": "TEXT NOT NULL DEFAULT ''",
    "store_elements_type": "TEXT NOT NULL DEFAULT ''",
    "store_elements_number": "TEXT NOT NULL DEFAULT ''",
    "store_elements_date": "TEXT NOT NULL DEFAULT ''",
    "store_elements_authority": "TEXT NOT NULL DEFAULT ''",
    "branch_type": "TEXT NOT NULL DEFAULT ''",
    "branch_number": "TEXT NOT NULL DEFAULT ''",
    "branch_governorate": "TEXT NOT NULL DEFAULT ''",
    "manager_capacity": "TEXT NOT NULL DEFAULT ''",
    "manager_name": "TEXT NOT NULL DEFAULT ''",
    "manager_term": "TEXT NOT NULL DEFAULT ''",
    "manager_start_date": "TEXT NOT NULL DEFAULT ''",
}

TABLES_SQL = (
    """
    CREATE TABLE IF NOT EXISTS value_lists (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        list_key    TEXT NOT NULL,
        value       TEXT NOT NULL,
        label       TEXT NOT NULL DEFAULT '',
        sort_order  INTEGER NOT NULL DEFAULT 0,
        is_active   INTEGER NOT NULL DEFAULT 1,
        created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        UNIQUE (list_key, value)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_value_lists_key ON value_lists (list_key, sort_order)",
    """
    CREATE TABLE IF NOT EXISTS store_attachments (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id        INTEGER NOT NULL,
        original_name   TEXT NOT NULL,
        stored_name     TEXT NOT NULL,
        file_size       INTEGER NOT NULL DEFAULT 0,
        mime_type       TEXT NOT NULL DEFAULT '',
        uploaded_by     INTEGER,
        uploaded_by_name TEXT NOT NULL DEFAULT '',
        created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        CONSTRAINT fk_att_store FOREIGN KEY (store_id) REFERENCES stores (id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_attachments_store ON store_attachments (store_id)",
    """
    CREATE TABLE IF NOT EXISTS store_legal_actions (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id        INTEGER NOT NULL,
        category        TEXT NOT NULL CHECK (category IN ('insurance', 'seizure', 'lawsuit')),
        action_type     TEXT NOT NULL DEFAULT 'وضع',
        action_date     TEXT NOT NULL DEFAULT '',
        basis_number    TEXT NOT NULL DEFAULT '',
        basis_year      TEXT NOT NULL DEFAULT '',
        authority       TEXT NOT NULL DEFAULT '',
        beneficiary     TEXT NOT NULL DEFAULT '',
        book_number     TEXT NOT NULL DEFAULT '',
        book_date       TEXT NOT NULL DEFAULT '',
        amount          TEXT NOT NULL DEFAULT '',
        notes           TEXT NOT NULL DEFAULT '',
        created_by      INTEGER,
        created_by_name TEXT NOT NULL DEFAULT '',
        created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        CONSTRAINT fk_legal_store FOREIGN KEY (store_id) REFERENCES stores (id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_legal_actions_store ON store_legal_actions (store_id)",
)

SEED_LISTS: dict[str, list[str]] = {
    "governorates": ["محافظة حلب", "محافظة دمشق"],
    "real_estate_areas": [
        "المنطقة الأولى", "المنطقة الثانية", "المنطقة الثالثة", "المنطقة الرابعة",
        "المنطقة الخامسة", "المنطقة السادسة", "المنطقة السابعة", "المنطقة الثامنة",
        "المنطقة التاسعة", "المنطقة العاشرة", "المنطقة الحادية عشرة", "المنطقة الثانية عشرة",
        "أنصاري", "الليرمون (سمعان)", "الراموسة - أنصاري", "السفيرة", "نبل", "جبرين",
        "الحمدانية", "العزيزية", "الشهباء", "سيف الدولة", "الفرقان", "الجميلية",
        "الزبدية", "المسلمية", "دير حافر", "الباب", "أعزاز", "تل رفعت", "منبج",
        "جرابلس", "عفرين", "حيان", "خناصر",
    ],
    "neighborhoods": [
        "الحيدرية", "بستان كل آب", "كرم القاطرجي", "الحمدانية", "العزيزية",
        "الشهباء", "السفيرة", "جبرين", "نبل", "أنصاري", "الراموسة", "الليرمون",
        "سيف الدولة", "الفرقان", "الجميلية", "الزبدية", "المسلمية", "حيان",
        "غير محدد",
    ],
    "streets": [
        "شارع تشرين", "شارع الملك فهد", "شارع النصر", "شارع فايز منصور",
        "شارع بناني", "شارع جبرين", "طريق حلب - دمشق", "شارع المسلمية",
        "الكاستيلو", "سيف الدولة", "غير محدد",
    ],
    "buildings": [
        "بناية النور", "بناية الريح", "بناية السلام", "سوق العتيقة",
        "مديرية الصحة", "غير محدد",
    ],
    "store_types": ["متجر نهائي", "يحتاج تدقيق", "بلا سجلات", "يحتاج ترميم"],
    "entity_types": ["فرد", "ورثة", "شركة"],
    "owner_doc_types": [
        "بيان قيد عقاري", "بيان قيد مؤقت", "بيان قيد مالي",
        "كتاب أوقاف", "قرار محكمة", "أخرى",
    ],
    "doc_authorities": [
        "مديرية المصالح العقارية بحلب", "مجلس مدينة حلب",
        "مديرية أوقاف حلب", "محكمة حلب", "أخرى",
    ],
    "investor_doc_types": [
        "عقد إيجار", "بيان قيد عقاري", "بيان قيد مؤقت",
        "المحل ملك", "بيان اشغال واعتماد", "أخرى",
    ],
    "commercial_register_statuses": [
        "مسجل", "لا يوجد", "بدون سجل", "مغلق", "مستثمر شاغل", "إحالة محكمة",
    ],
    "store_element_types": [
        "متجر نهائي", "شهادة حرفة صناعية", "شهادة حرفة تجارية", "سجل صناعي",
    ],
    "branch_types": ["مركز فرعي", "فرع"],
    "manager_capacities": [
        "رئيس مجلس المديرين", "المدير العام", "مفوض بالتوقيع", "أخرى",
    ],
    "lease_durations": ["سنة", "سنتان", "ثلاث سنوات", "خمس سنوات", "أخرى"],
    "courts": [
        "محكمة البداية المدنية بحلب", "محكمة الصلح بحلب",
        "محكمة التنفيذ بحلب", "محكمة الاستئناف بحلب", "أخرى",
    ],
    "banks": ["مصرف التوفير", "مصرف الشعب", "مصرف البريد", "أخرى"],
    "legal_action_types": [
        "وضع", "ترقين", "رفع", "وضع احتياطي", "وضع تنفيذي",
    ],
    "street_types": ["فرعي", "رئيسي", "الشارع العام"],
}

LIST_TITLES: dict[str, str] = {
    "governorates": "المحافظات",
    "real_estate_areas": "المناطق العقارية",
    "neighborhoods": "الأحياء",
    "streets": "الشوارع",
    "buildings": "الأبنية",
    "store_types": "أنواع المتاجر",
    "entity_types": "أنواع الكيان (مالك/مستثمر)",
    "owner_doc_types": "أنواع وثائق المالك",
    "doc_authorities": "جهات إصدار الوثائق",
    "investor_doc_types": "أنواع وثائق المستثمر",
    "commercial_register_statuses": "حالات السجل التجاري",
    "store_element_types": "أنواع عناصر المتجر",
    "branch_types": "أنواع الفروع",
    "manager_capacities": "صفات المديرين والمفوضين",
    "lease_durations": "مدد الإيجار",
    "courts": "المحاكم",
    "banks": "الجهات البنكية",
    "legal_action_types": "أنواع الإجراءات القانونية",
    "street_types": "أنواع الشوارع",
}


def ensure_schema(db) -> None:
    """إضافة الجداول والحقول الناقصة وبذر قوائم القيم (آمن للتكرار)."""
    for statement in TABLES_SQL:
        db.conn.execute(statement)
    db.conn.commit()

    existing = {row["name"] for row in db.query("PRAGMA table_info(stores)")}
    for column, definition in NEW_STORE_COLUMNS.items():
        if column not in existing:
            db.execute(f"ALTER TABLE stores ADD COLUMN {column} {definition}")

    seed_value_lists(db)


def seed_value_lists(db) -> None:
    """إدراج القيم الافتراضية دون تكرار ما هو موجود."""
    for key, values in SEED_LISTS.items():
        for index, value in enumerate(values):
            db.conn.execute(
                """INSERT OR IGNORE INTO value_lists (list_key, value, label, sort_order)
                   VALUES (?, ?, ?, ?)""",
                (key, value, value, index),
            )
    db.conn.commit()
