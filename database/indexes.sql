-- ============================================================
-- الفهارس — أداء البحث على الأعمدة المطبّعة
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_stores_store_number ON stores (store_number);
CREATE INDEX IF NOT EXISTS idx_stores_cr_number_norm ON stores (commercial_register_number_norm);
CREATE INDEX IF NOT EXISTS idx_stores_owner_norm ON stores (owner_norm);
CREATE INDEX IF NOT EXISTS idx_stores_investors_norm ON stores (investors_norm);
CREATE INDEX IF NOT EXISTS idx_stores_address_norm ON stores (address_norm);
CREATE INDEX IF NOT EXISTS idx_stores_notes_norm ON stores (notes_norm);
CREATE INDEX IF NOT EXISTS idx_stores_active ON stores (is_active);
CREATE INDEX IF NOT EXISTS idx_stores_created_at ON stores (created_at);
CREATE INDEX IF NOT EXISTS idx_stores_store_type ON stores (store_type);
CREATE INDEX IF NOT EXISTS idx_stores_governorate ON stores (governorate);
CREATE INDEX IF NOT EXISTS idx_stores_real_estate_area ON stores (real_estate_area);
CREATE INDEX IF NOT EXISTS idx_stores_folder ON stores (folder);
CREATE INDEX IF NOT EXISTS idx_stores_neighborhood ON stores (neighborhood);
CREATE INDEX IF NOT EXISTS idx_stores_cr_status ON stores (commercial_register_status);

-- بصمة الموقع: فريدة جزئيًا ضمن الأمانة عندما تكون غير فارغة
CREATE UNIQUE INDEX IF NOT EXISTS uq_stores_fingerprint
    ON stores (registry_id, location_fingerprint)
    WHERE location_fingerprint <> '';

CREATE INDEX IF NOT EXISTS idx_audit_occurred_at ON audit_log (occurred_at);
CREATE INDEX IF NOT EXISTS idx_audit_employee ON audit_log (employee_id);
CREATE INDEX IF NOT EXISTS idx_audit_employee_name ON audit_log (employee_name);
CREATE INDEX IF NOT EXISTS idx_audit_store ON audit_log (store_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log (action);
CREATE INDEX IF NOT EXISTS idx_audit_store_number ON audit_log (store_number);

CREATE INDEX IF NOT EXISTS idx_access_occurred_at ON access_log (occurred_at);
CREATE INDEX IF NOT EXISTS idx_access_employee ON access_log (employee_id);
CREATE INDEX IF NOT EXISTS idx_access_action ON access_log (action);

CREATE INDEX IF NOT EXISTS idx_cr_status ON correction_requests (status);
CREATE INDEX IF NOT EXISTS idx_cr_store ON correction_requests (store_id);
CREATE INDEX IF NOT EXISTS idx_cr_requested_by ON correction_requests (requested_by, status);
CREATE INDEX IF NOT EXISTS idx_grants_store ON identity_correction_grants (store_id, used, expires_at);
