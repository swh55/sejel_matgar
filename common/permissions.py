"""مصفوفة الصلاحيات — تُطبَّق في كل عملية قبل تنفيذها."""
from __future__ import annotations

from . import audit
from .errors import ServiceError

ROLES = ("manager", "supervisor", "entry", "viewer")
ROLE_LABELS = {
    "manager": "مدير",
    "supervisor": "مشرف",
    "entry": "موظف إدخال",
    "viewer": "مطالعة فقط",
}

PERMISSIONS: dict[str, tuple[str, ...]] = {
    "search_stores": ("manager", "supervisor", "entry", "viewer"),
    "view_store": ("manager", "supervisor", "entry", "viewer"),
    "create_store": ("manager", "supervisor", "entry"),
    "update_managed": ("manager", "supervisor", "entry"),
    "override_partial_match": ("manager", "supervisor"),
    "request_correction": ("manager", "supervisor", "entry"),
    "review_correction": ("manager",),
    "deactivate_store": ("manager",),
    "manage_employees": ("manager",),
    "view_audit": ("manager", "supervisor", "entry"),
    "view_reports": ("manager", "supervisor", "entry", "viewer"),
    "export_search": ("manager", "supervisor", "entry", "viewer"),
    "export_audit": ("manager", "supervisor", "entry"),
    "import_data": ("manager",),
    "manage_lists": ("manager",),
    "upload_attachments": ("manager", "supervisor", "entry"),
    "delete_attachments": ("manager",),
    "manage_legal_actions": ("manager", "supervisor", "entry"),
    "delete_legal_actions": ("manager",),
}

PERMISSION_LABELS = {
    "search_stores": "البحث عن المتاجر",
    "view_store": "عرض بيانات المتجر",
    "create_store": "إضافة متجر جديد",
    "update_managed": "تعديل الحقول المدارة",
    "override_partial_match": "تجاوز تطابق جزئي",
    "request_correction": "طلب تصحيح عنوان",
    "review_correction": "اعتماد أو رفض تصحيح",
    "deactivate_store": "إبطال سجل",
    "manage_employees": "إدارة الموظفين",
    "view_audit": "الاطلاع على سجل التغييرات",
    "view_reports": "عرض التقارير",
    "export_search": "تصدير نتائج البحث",
    "export_audit": "تصدير سجل التغييرات",
    "import_data": "استيراد البيانات",
    "manage_lists": "إدارة قوائم القيم",
    "upload_attachments": "رفع المرفقات",
    "delete_attachments": "حذف المرفقات",
    "manage_legal_actions": "إضافة الإجراءات القانونية",
    "delete_legal_actions": "حذف الإجراءات القانونية",
}


def role_allowed(role: str | None, permission: str) -> bool:
    return role in PERMISSIONS.get(permission, ())


def ensure(svc, permission: str) -> None:
    """تحقق من الجلسة والصلاحية — يرفض برسالة عربية ويسجل المحاولة المرفوضة."""
    if getattr(svc, "employee", None) is None:
        raise ServiceError(401, "انتهت الجلسة — سجّل الدخول من جديد")

    # تحديث حالة الموظف من قاعدة البيانات (تعطيل فوري من تطبيق الإدارة)
    row = svc.db.one("SELECT * FROM employees WHERE id = ?", (svc.employee["id"],))
    if row is None or not row["is_active"]:
        raise ServiceError(403, "الحساب معطّل — راجع المدير")

    if not role_allowed(row["role"], permission):
        audit.log(
            svc.db.conn,
            svc.employee,
            "permission_denied",
            reason=f"محاولة غير مصرح بها: {PERMISSION_LABELS.get(permission, permission)}",
            machine=svc.machine_name,
            app=svc.app_name,
        )
        svc.db.commit()
        raise ServiceError(403, "لا تملك صلاحية تنفيذ هذه العملية")
