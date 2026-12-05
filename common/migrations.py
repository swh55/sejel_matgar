"""ترحيل قاعدة البيانات: إضافة الحقول والجداول الجديدة وبذر قوائم القيم.

يعمل على قواعد بيانات قديمة وأنشأتها النسخة الجديدة دون فقدان أي بيانات.
"""
from __future__ import annotations

import contextlib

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

# فهارس إضافية تُطبَّق على القواعد القديمة والجديدة (آمنة للتكرار)
EXTRA_INDEXES_SQL = (
    "CREATE INDEX IF NOT EXISTS idx_stores_folder ON stores (folder)",
    "CREATE INDEX IF NOT EXISTS idx_stores_neighborhood ON stores (neighborhood)",
    "CREATE INDEX IF NOT EXISTS idx_stores_cr_status ON stores (commercial_register_status)",
    "CREATE INDEX IF NOT EXISTS idx_audit_employee_name ON audit_log (employee_name)",
    "CREATE INDEX IF NOT EXISTS idx_cr_requested_by ON correction_requests (requested_by, status)",
    "CREATE INDEX IF NOT EXISTS idx_audit_occurred_at ON audit_log (occurred_at)",
    "CREATE INDEX IF NOT EXISTS idx_audit_store_number ON audit_log (store_number)",
    "CREATE INDEX IF NOT EXISTS idx_stores_created_at ON stores (created_at)",
)

# جدول سجل التغييرات بنسخته المحدَّثة — يسمح بفعل «backup»
AUDIT_TABLE_SQL = """
CREATE TABLE audit_log_v2 (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    employee_id     INTEGER,
    employee_name   TEXT NOT NULL DEFAULT '',
    action          TEXT NOT NULL CHECK (action IN (
                        'insert', 'update', 'correction', 'deactivate',
                        'blocked_delete', 'blocked_identity_edit', 'blocked_duplicate',
                        'login', 'login_failed', 'logout',
                        'export', 'import', 'import_batch',
                        'permission_denied',
                        'password_change', 'password_reset',
                        'employee_create', 'employee_disable', 'employee_enable',
                        'correction_request_created',
                        'correction_request_approved',
                        'correction_request_rejected',
                        'backup')),
    table_name      TEXT NOT NULL DEFAULT '',
    store_id        INTEGER,
    store_number    TEXT,
    registry_id     INTEGER,
    field           TEXT,
    old_value       TEXT,
    new_value       TEXT,
    reason          TEXT,
    machine_name    TEXT,
    app_name        TEXT,
    details_json    TEXT
)
"""

AUDIT_TRIGGERS_SQL = (
    """CREATE TRIGGER trg_audit_no_update
    BEFORE UPDATE ON audit_log
    BEGIN
        SELECT RAISE(ABORT, 'سجل التغييرات للإضافة فقط ولا يقبل التعديل');
    END""",
    """CREATE TRIGGER trg_audit_no_delete
    BEFORE DELETE ON audit_log
    BEGIN
        SELECT RAISE(ABORT, 'سجل التغييرات للإضافة فقط ولا يقبل الحذف');
    END""",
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
    """إضافة الجداول والحقول والفهارس الناقصة وبذر قوائم القيم (آمن للتكرار)."""
    for statement in TABLES_SQL:
        db.conn.execute(statement)
    for statement in EXTRA_INDEXES_SQL:
        db.conn.execute(statement)
    db.conn.commit()

    upgrade_audit_action_check(db)

    existing = {row["name"] for row in db.query("PRAGMA table_info(stores)")}
    for column, definition in NEW_STORE_COLUMNS.items():
        if column not in existing:
            db.execute(f"ALTER TABLE stores ADD COLUMN {column} {definition}")

    seed_value_lists(db)


def upgrade_audit_action_check(db) -> bool:
    """ترقية قيد CHECK في سجل التغييرات لقبول فعل «backup» للقواعد القديمة.

    إعادة بناء معاملاتية للجدول: تُنسخ كل الأسطر كما هي ثم يعاد إنشاء
    مشغّلي الحماية (للإضافة فقط). إن فشلت الترقية لأي سبب تُلغى كاملة
    ويستمر النظام بالقيد القديم (يُسجَّل فعل backup عندئذٍ كـ export).
    """
    row = db.one("SELECT sql FROM sqlite_master WHERE type='table' AND name='audit_log'")
    if row is None or "'backup'" in (row["sql"] or ""):
        db.audit_supports_backup = True
        return True
    conn = db.conn
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(AUDIT_TABLE_SQL)
        conn.execute("INSERT INTO audit_log_v2 SELECT * FROM audit_log")
        conn.execute("DROP TABLE audit_log")
        conn.execute("ALTER TABLE audit_log_v2 RENAME TO audit_log")
        for statement in AUDIT_TRIGGERS_SQL:
            conn.execute(statement)
        conn.commit()
        db.audit_supports_backup = True
    except Exception:
        try:
            conn.rollback()
            conn.execute("DROP TABLE IF EXISTS audit_log_v2")
            conn.commit()
        except Exception:
            pass
        db.audit_supports_backup = False
        return False
    finally:
        with contextlib.suppress(Exception):
            conn.execute("PRAGMA foreign_keys=ON")
    return True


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
