"""تسميات عربية موحدة للحقول والعمليات — تُستخدم في الواجهات والقوالب."""
from __future__ import annotations

from common.permissions import ROLE_LABELS  # noqa: F401  (إعادة تصدير)

FIELD_LABELS = {
    "store_number": "رقم المتجر",
    "address": "العنوان التفصيلي",
    "real_estate_area": "المنطقة العقارية",
    "minutes_number": "رقم المحضر",
    "subdivision_number": "رقم المقسم",
    "doors": "الأبواب",
    "neighborhood": "الحي",
    "plot": "القطعة",
    "street": "الشارع",
    "shop_number": "رقم الحانوت",
    "building": "البناء",
    "owner": "صاحب المتجر",
    "owner_id_date": "ثبوتية المالك وتاريخها",
    "investors": "المستثمر",
    "investors_id_date": "ثبوتية المستثمر وتاريخها",
    "commercial_register_number": "رقم السجل التجاري",
    "commercial_register_date": "تاريخ السجل التجاري",
    "insurance": "التأمين",
    "benefit": "الانتفاع",
    "seizure": "الحجز",
    "other_flags": "أخرى",
    "lawsuit_indicators": "إشارات الدعوى",
    "folder": "مجلد",
    "store_type": "نوع المتجر",
    "store_date": "تاريخه",
    "store_elements": "عناصر المتجر",
    "store_branches": "فروع المتجر",
    "managers_and_authorized": "المديرون والمفوضون",
    "notes": "الملاحظات",
    "governorate": "المحافظة",
    "owner_type": "نوع الكيان",
    "owner_doc_type": "نوع وثيقة المالك",
    "owner_doc_authority": "جهة إصدار وثيقة المالك",
    "owner_doc_number": "رقم وثيقة المالك",
    "owner_doc_date": "تاريخ وثيقة المالك",
    "owner_doc_notes": "ملاحظات وثيقة المالك",
    "minutes_suffix": "ملحق رقم المحضر",
    "subdivision_suffix": "ملحق رقم المقسم",
    "street_type": "نوع الشارع",
    "commercial_register_status": "حالة السجل التجاري",
    "investor_is_owner": "المستثمر هو المالك",
    "investor_doc_type": "نوع وثيقة المستثمر",
    "investor_doc_number": "رقم وثيقة المستثمر",
    "investor_doc_date": "تاريخ وثيقة المستثمر",
    "investor_lease_duration": "مدة الإيجار",
    "investor_lease_from": "بداية الإيجار",
    "investor_lease_to": "نهاية الإيجار",
    "investor_doc_authority": "جهة إصدار وثيقة المستثمر",
    "store_elements_type": "نوع عنصر المتجر",
    "store_elements_number": "رقم عنصر المتجر",
    "store_elements_date": "تاريخ عنصر المتجر",
    "store_elements_authority": "جهة إصدار عنصر المتجر",
    "branch_type": "نوع الفرع",
    "branch_number": "رقم الفرع",
    "branch_governorate": "محافظة الفرع",
    "manager_capacity": "صفة المدير",
    "manager_name": "اسم المدير",
    "manager_term": "مدة الولاية",
    "manager_start_date": "تاريخ بدء الولاية",
    "is_active": "الحالة",
    "created_at": "تاريخ الإضافة",
    "updated_at": "آخر تحديث",
    "deactivated_reason": "سبب الإبطال",
    "deactivated_at": "تاريخ الإبطال",
}

IDENTITY_FIELDS = (
    "store_number", "address", "real_estate_area", "minutes_number",
    "subdivision_number", "doors", "neighborhood", "plot", "street",
    "shop_number", "building", "governorate",
)

MANAGED_FIELDS = (
    "owner", "owner_id_date", "investors", "investors_id_date",
    "commercial_register_number", "commercial_register_date",
    "insurance", "benefit", "seizure", "other_flags", "lawsuit_indicators",
    "folder", "store_type", "store_date", "store_elements", "store_branches",
    "managers_and_authorized", "notes",
    "owner_type", "owner_doc_type", "owner_doc_authority", "owner_doc_number",
    "owner_doc_date", "owner_doc_notes", "minutes_suffix", "subdivision_suffix",
    "street_type", "commercial_register_status", "investor_is_owner",
    "investor_doc_type", "investor_doc_number", "investor_doc_date",
    "investor_lease_duration", "investor_lease_from", "investor_lease_to",
    "investor_doc_authority", "store_elements_type", "store_elements_number",
    "store_elements_date", "store_elements_authority", "branch_type",
    "branch_number", "branch_governorate", "manager_capacity", "manager_name",
    "manager_term", "manager_start_date",
)

FLAG_FIELDS = ("insurance", "benefit", "seizure", "other_flags", "lawsuit_indicators")

TEXTAREA_FIELDS = (
    "owner", "investors", "insurance", "benefit", "seizure", "other_flags",
    "lawsuit_indicators", "store_elements", "store_branches",
    "managers_and_authorized", "notes",
)

ACTION_LABELS = {
    "insert": "إضافة سجل",
    "update": "تعديل حقل",
    "correction": "تصحيح هوية",
    "deactivate": "إبطال سجل",
    "blocked_delete": "محاولة حذف مرفوضة",
    "blocked_identity_edit": "تعديل هوية مرفوض",
    "blocked_duplicate": "تكرار مرفوض",
    "login": "تسجيل دخول",
    "login_failed": "دخول فاشل",
    "logout": "تسجيل خروج",
    "export": "تصدير",
    "import": "استيراد",
    "import_batch": "دفعة استيراد",
    "permission_denied": "صلاحية مرفوضة",
    "password_change": "تغيير كلمة مرور",
    "password_reset": "إعادة تعيين كلمة مرور",
    "employee_create": "إنشاء موظف",
    "employee_disable": "تعطيل موظف",
    "employee_enable": "تفعيل موظف",
    "correction_request_created": "طلب تصحيح",
    "correction_request_approved": "اعتماد تصحيح",
    "correction_request_rejected": "رفض تصحيح",
    "backup": "نسخ احتياطي",
}

ACTION_TONES = {
    "insert": "ok",
    "update": "info",
    "correction": "info",
    "deactivate": "danger",
    "blocked_delete": "danger",
    "blocked_identity_edit": "danger",
    "blocked_duplicate": "danger",
    "login": "ok",
    "login_failed": "danger",
    "logout": "muted",
    "export": "info",
    "import": "info",
    "import_batch": "info",
    "permission_denied": "danger",
    "password_change": "info",
    "password_reset": "warning",
    "employee_create": "ok",
    "employee_disable": "danger",
    "employee_enable": "ok",
    "correction_request_created": "warning",
    "correction_request_approved": "ok",
    "correction_request_rejected": "danger",
    "backup": "info",
}

STATUS_LABELS = {"pending": "قيد الانتظار", "approved": "معتمد", "rejected": "مرفوض"}
STATUS_TONES = {"pending": "warning", "approved": "ok", "rejected": "danger"}

# أسماء الأشهر القصيرة للتقارير والرسوم البيانية (التقويم الشرقي السوري)
MONTH_LABELS = {
    "01": "ك2", "02": "شبا", "03": "آذا", "04": "نيس", "05": "أيا", "06": "حزي",
    "07": "تمو", "08": "آب", "09": "أيل", "10": "ت1", "11": "ت2", "12": "ك1",
}

MONTH_FULL = {
    "01": "كانون الثاني", "02": "شباط", "03": "آذار", "04": "نيسان", "05": "أيار", "06": "حزيران",
    "07": "تموز", "08": "آب", "09": "أيلول", "10": "تشرين الأول", "11": "تشرين الثاني", "12": "كانون الأول",
}


def month_label(ym: str) -> str:
    """تحويل «2026-01» إلى «كانون الثاني 2026»."""
    year, _, month = str(ym or "").partition("-")
    return f"{MONTH_FULL.get(month, month)} {year}".strip()


def month_short(ym: str) -> str:
    """تحويل «2026-01» إلى «ك2 26» للاستخدام في الرسوم."""
    year, _, month = str(ym or "").partition("-")
    return f"{MONTH_LABELS.get(month, month)} {year[2:]}" if year else str(ym)
