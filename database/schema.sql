-- ============================================================
-- نظام سجل المتجر — أمانة السجل التجاري بحلب
-- قاعدة بيانات SQLite واحدة مشتركة بين التطبيقين — UTF-8
-- ============================================================

-- الموظفون: لا حذف، فقط تعطيل
CREATE TABLE IF NOT EXISTS employees (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    username        TEXT NOT NULL UNIQUE,
    full_name       TEXT NOT NULL,
    role            TEXT NOT NULL CHECK (role IN ('manager', 'supervisor', 'entry', 'viewer')),
    password_hash   TEXT NOT NULL,
    must_change     INTEGER NOT NULL DEFAULT 1,
    is_active       INTEGER NOT NULL DEFAULT 1,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT,
    last_login_at   TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- المتاجر: هوية ثابتة + حقول مدارة + أعمدة تطبيع وبصمة
CREATE TABLE IF NOT EXISTS stores (
    id                              INTEGER PRIMARY KEY AUTOINCREMENT,
    registry_id                     INTEGER NOT NULL DEFAULT 1,

    -- الهوية والعنوان العقاري (لا تُعدَّل إلا عبر تصحيح معتمد)
    store_number                    INTEGER NOT NULL,
    address                         TEXT NOT NULL,
    real_estate_area                TEXT NOT NULL DEFAULT '',
    minutes_number                  TEXT NOT NULL DEFAULT '',
    subdivision_number              TEXT NOT NULL DEFAULT '',
    doors                           TEXT NOT NULL DEFAULT '',
    neighborhood                    TEXT NOT NULL DEFAULT '',
    plot                            TEXT NOT NULL DEFAULT '',
    street                          TEXT NOT NULL DEFAULT '',
    shop_number                     TEXT NOT NULL DEFAULT '',
    building                        TEXT NOT NULL DEFAULT '',

    -- الملكية والاستثمار
    owner                           TEXT NOT NULL DEFAULT '',
    owner_id_date                   TEXT NOT NULL DEFAULT '',
    investors                       TEXT NOT NULL DEFAULT '',
    investors_id_date               TEXT NOT NULL DEFAULT '',

    -- السجل التجاري
    commercial_register_number      TEXT NOT NULL DEFAULT '',
    commercial_register_date        TEXT NOT NULL DEFAULT '',

    -- الإشارات
    insurance                       TEXT NOT NULL DEFAULT '',
    benefit                         TEXT NOT NULL DEFAULT '',
    seizure                         TEXT NOT NULL DEFAULT '',
    other_flags                     TEXT NOT NULL DEFAULT '',
    lawsuit_indicators              TEXT NOT NULL DEFAULT '',

    -- الوصف والإدارة
    folder                          TEXT NOT NULL DEFAULT '',
    store_type                      TEXT NOT NULL DEFAULT '',
    store_date                      TEXT NOT NULL DEFAULT '',
    store_elements                  TEXT NOT NULL DEFAULT '',
    store_branches                  TEXT NOT NULL DEFAULT '',
    managers_and_authorized         TEXT NOT NULL DEFAULT '',
    notes                           TEXT NOT NULL DEFAULT '',
    governorate                     TEXT NOT NULL DEFAULT '',

    -- حقول منظمة لتسهيل الإدخال والمراجعة
    owner_type                      TEXT NOT NULL DEFAULT '',
    owner_doc_type                  TEXT NOT NULL DEFAULT '',
    owner_doc_authority             TEXT NOT NULL DEFAULT '',
    owner_doc_number                TEXT NOT NULL DEFAULT '',
    owner_doc_date                  TEXT NOT NULL DEFAULT '',
    owner_doc_notes                 TEXT NOT NULL DEFAULT '',
    minutes_suffix                  TEXT NOT NULL DEFAULT '',
    subdivision_suffix              TEXT NOT NULL DEFAULT '',
    street_type                     TEXT NOT NULL DEFAULT '',
    commercial_register_status      TEXT NOT NULL DEFAULT '',
    investor_is_owner               INTEGER NOT NULL DEFAULT 0,
    investor_doc_type               TEXT NOT NULL DEFAULT '',
    investor_doc_number             TEXT NOT NULL DEFAULT '',
    investor_doc_date               TEXT NOT NULL DEFAULT '',
    investor_lease_duration         TEXT NOT NULL DEFAULT '',
    investor_lease_from             TEXT NOT NULL DEFAULT '',
    investor_lease_to               TEXT NOT NULL DEFAULT '',
    investor_doc_authority          TEXT NOT NULL DEFAULT '',
    store_elements_type             TEXT NOT NULL DEFAULT '',
    store_elements_number           TEXT NOT NULL DEFAULT '',
    store_elements_date             TEXT NOT NULL DEFAULT '',
    store_elements_authority        TEXT NOT NULL DEFAULT '',
    branch_type                     TEXT NOT NULL DEFAULT '',
    branch_number                   TEXT NOT NULL DEFAULT '',
    branch_governorate              TEXT NOT NULL DEFAULT '',
    manager_capacity                TEXT NOT NULL DEFAULT '',
    manager_name                    TEXT NOT NULL DEFAULT '',
    manager_term                    TEXT NOT NULL DEFAULT '',
    manager_start_date              TEXT NOT NULL DEFAULT '',

    -- أعمدة النظام
    location_fingerprint            TEXT NOT NULL DEFAULT '',
    address_norm                    TEXT NOT NULL DEFAULT '',
    owner_norm                      TEXT NOT NULL DEFAULT '',
    investors_norm                  TEXT NOT NULL DEFAULT '',
    commercial_register_number_norm TEXT NOT NULL DEFAULT '',
    notes_norm                      TEXT NOT NULL DEFAULT '',
    lawsuit_indicators_norm         TEXT NOT NULL DEFAULT '',
    other_flags_norm                TEXT NOT NULL DEFAULT '',
    seizure_norm                    TEXT NOT NULL DEFAULT '',
    insurance_norm                  TEXT NOT NULL DEFAULT '',
    benefit_norm                    TEXT NOT NULL DEFAULT '',
    created_by                      INTEGER NOT NULL,
    is_active                       INTEGER NOT NULL DEFAULT 1,
    deactivated_reason              TEXT,
    deactivated_by                  INTEGER,
    deactivated_at                  TEXT,
    created_at                      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at                      TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    row_version                     INTEGER NOT NULL DEFAULT 1,

    CONSTRAINT uq_store_registry_number UNIQUE (registry_id, store_number),
    CONSTRAINT fk_stores_created_by FOREIGN KEY (created_by) REFERENCES employees (id),
    CONSTRAINT fk_stores_deactivated_by FOREIGN KEY (deactivated_by) REFERENCES employees (id)
);

-- سجل التغييرات: append-only
CREATE TABLE IF NOT EXISTS audit_log (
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
);

-- سجل الوصول: append-only
CREATE TABLE IF NOT EXISTS access_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    occurred_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    employee_id     INTEGER,
    employee_name   TEXT NOT NULL DEFAULT '',
    action          TEXT NOT NULL CHECK (action IN (
                        'view_store', 'search_stores', 'view_audit',
                        'export_search', 'export_audit', 'view_report')),
    target_type     TEXT NOT NULL DEFAULT '',
    target_id       INTEGER,
    store_number    TEXT,
    registry_id     INTEGER,
    query_json      TEXT,
    machine_name    TEXT,
    app_name        TEXT
);

-- طلبات تصحيح الهوية
CREATE TABLE IF NOT EXISTS correction_requests (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id             INTEGER NOT NULL,
    store_number         TEXT NOT NULL,
    registry_id          INTEGER NOT NULL DEFAULT 1,
    field_name           TEXT NOT NULL DEFAULT 'address',
    old_value_snapshot   TEXT NOT NULL DEFAULT '',
    proposed_value       TEXT NOT NULL,
    reason               TEXT NOT NULL,
    requested_by         INTEGER NOT NULL,
    requested_at         TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    status               TEXT NOT NULL DEFAULT 'pending'
                         CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by          INTEGER,
    reviewed_at          TEXT,
    review_note          TEXT,
    CONSTRAINT fk_cr_store FOREIGN KEY (store_id) REFERENCES stores (id),
    CONSTRAINT fk_cr_requested_by FOREIGN KEY (requested_by) REFERENCES employees (id)
);

-- منح تصحيح الهوية: لمرة واحدة ولمدة قصيرة
CREATE TABLE IF NOT EXISTS identity_correction_grants (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id    INTEGER NOT NULL,
    request_id  INTEGER,
    approved_by INTEGER NOT NULL,
    reason      TEXT NOT NULL DEFAULT '',
    expires_at  TEXT NOT NULL,
    used        INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    CONSTRAINT fk_grant_store FOREIGN KEY (store_id) REFERENCES stores (id),
    CONSTRAINT fk_grant_approver FOREIGN KEY (approved_by) REFERENCES employees (id)
);

-- سجل عمليات الاستيراد
CREATE TABLE IF NOT EXISTS import_jobs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    file_name     TEXT NOT NULL,
    employee_id   INTEGER,
    employee_name TEXT NOT NULL DEFAULT '',
    total_rows    INTEGER NOT NULL DEFAULT 0,
    inserted      INTEGER NOT NULL DEFAULT 0,
    rejected      INTEGER NOT NULL DEFAULT 0,
    review        INTEGER NOT NULL DEFAULT 0,
    report_path   TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);


-- قوائم القيم القابلة للتعديل من قبل المدير
CREATE TABLE IF NOT EXISTS value_lists (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    list_key    TEXT NOT NULL,
    value       TEXT NOT NULL,
    label       TEXT NOT NULL DEFAULT '',
    sort_order  INTEGER NOT NULL DEFAULT 0,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (list_key, value)
);

CREATE INDEX IF NOT EXISTS idx_value_lists_key ON value_lists (list_key, sort_order);

-- مرفقات السجلات: تُحفظ الملفات في مجلد attachments/رقم_المتجر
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
);

CREATE INDEX IF NOT EXISTS idx_attachments_store ON store_attachments (store_id);

-- الإجراءات القانونية: تأمين، حجز، إشارات دعوى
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
);

CREATE INDEX IF NOT EXISTS idx_legal_actions_store ON store_legal_actions (store_id);
