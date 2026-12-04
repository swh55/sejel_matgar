-- ============================================================
-- Triggers الحماية — طبقة الدفاع داخل قاعدة البيانات
-- ============================================================

-- 1) منع حذف المتجر نهائيًا
CREATE TRIGGER IF NOT EXISTS trg_stores_no_delete
BEFORE DELETE ON stores
BEGIN
    SELECT RAISE(ABORT, 'يمنع حذف سجل المتجر نهائيًا — المتجر عنصر واقعي ثابت');
END;

-- 2) منع تعديل سجل التغييرات
CREATE TRIGGER IF NOT EXISTS trg_audit_no_update
BEFORE UPDATE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'سجل التغييرات للإضافة فقط ولا يقبل التعديل');
END;

CREATE TRIGGER IF NOT EXISTS trg_audit_no_delete
BEFORE DELETE ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'سجل التغييرات للإضافة فقط ولا يقبل الحذف');
END;

-- 3) منع تعديل سجل الوصول
CREATE TRIGGER IF NOT EXISTS trg_access_no_update
BEFORE UPDATE ON access_log
BEGIN
    SELECT RAISE(ABORT, 'سجل الوصول للإضافة فقط ولا يقبل التعديل');
END;

CREATE TRIGGER IF NOT EXISTS trg_access_no_delete
BEFORE DELETE ON access_log
BEGIN
    SELECT RAISE(ABORT, 'سجل الوصول للإضافة فقط ولا يقبل الحذف');
END;

-- 4) منع تعديل حقول الهوية مباشرة
--    يسمح فقط إذا وُجد منح تصحيح صالح وغير مستخدم لنفس المتجر
CREATE TRIGGER IF NOT EXISTS trg_stores_identity_guard
BEFORE UPDATE OF
    store_number, registry_id, address, real_estate_area, minutes_number,
    subdivision_number, doors, neighborhood, plot, street, shop_number, building
ON stores
WHEN (
        NEW.store_number        IS NOT OLD.store_number        OR
        NEW.registry_id         IS NOT OLD.registry_id         OR
        NEW.address             IS NOT OLD.address             OR
        NEW.real_estate_area    IS NOT OLD.real_estate_area    OR
        NEW.minutes_number      IS NOT OLD.minutes_number      OR
        NEW.subdivision_number  IS NOT OLD.subdivision_number  OR
        NEW.doors               IS NOT OLD.doors               OR
        NEW.neighborhood        IS NOT OLD.neighborhood        OR
        NEW.plot                IS NOT OLD.plot                OR
        NEW.street              IS NOT OLD.street              OR
        NEW.shop_number         IS NOT OLD.shop_number         OR
        NEW.building            IS NOT OLD.building
      )
  AND NOT EXISTS (
        SELECT 1
        FROM identity_correction_grants g
        WHERE g.store_id = NEW.id
          AND g.used = 0
          AND g.expires_at > datetime('now', 'localtime')
      )
BEGIN
    SELECT RAISE(ABORT, 'يمنع تعديل عنوان المتجر وحقول هويته العقارية إلا عبر مسار تصحيح معتمد');
END;

-- 5) تحديث updated_at تلقائيًا عند أي تعديل (احتياطي)
CREATE TRIGGER IF NOT EXISTS trg_stores_touch_updated_at
AFTER UPDATE ON stores
WHEN NEW.updated_at IS OLD.updated_at
BEGIN
    UPDATE stores
    SET updated_at = datetime('now', 'localtime')
    WHERE id = NEW.id;
END;

-- 6) منع حذف الموظف: فقط تعطيل
CREATE TRIGGER IF NOT EXISTS trg_employees_no_delete
BEFORE DELETE ON employees
BEGIN
    SELECT RAISE(ABORT, 'لا يجوز حذف الموظف — يمكن تعطيل الحساب فقط');
END;

-- 7) منع تعديل بصمة الموقع يدويًا من قاعدة البيانات
--    (التطبيق يحسبها فقط، وتتغير حصريًا ضمن مسار تصحيح معتمد)
CREATE TRIGGER IF NOT EXISTS trg_stores_fingerprint_guard
BEFORE UPDATE OF location_fingerprint ON stores
WHEN NEW.location_fingerprint IS NOT OLD.location_fingerprint
 AND NOT EXISTS (
        SELECT 1
        FROM identity_correction_grants g
        WHERE g.store_id = NEW.id
          AND g.used = 0
          AND g.expires_at > datetime('now', 'localtime')
      )
BEGIN
    SELECT RAISE(ABORT, 'بصمة الموقع تُحسب تلقائيًا ولا تُعدَّل يدويًا');
END;
