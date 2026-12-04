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
    "is_active": "الحالة",
    "created_at": "تاريخ الإضافة",
    "updated_at": "آخر تحديث",
    "deactivated_reason": "سبب الإبطال",
    "deactivated_at": "تاريخ الإبطال",
}

IDENTITY_FIELDS = (
    "store_number", "address", "real_estate_area", "minutes_number",
    "subdivision_number", "doors", "neighborhood", "plot", "street",
    "shop_number", "building",
)

MANAGED_FIELDS = (
    "owner", "owner_id_date", "investors", "investors_id_date",
    "commercial_register_number", "commercial_register_date",
    "insurance", "benefit", "seizure", "other_flags", "lawsuit_indicators",
    "folder", "store_type", "store_date", "store_elements", "store_branches",
    "managers_and_authorized", "notes", "governorate",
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
}

STATUS_LABELS = {"pending": "قيد الانتظار", "approved": "معتمد", "rejected": "مرفوض"}
STATUS_TONES = {"pending": "warning", "approved": "ok", "rejected": "danger"}
