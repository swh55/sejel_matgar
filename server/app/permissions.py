"""مصفوفة الصلاحيات — تُطبَّق في الخادم دائمًا."""
from __future__ import annotations

from fastapi import HTTPException

ROLES = ("manager", "supervisor", "entry", "viewer")
ROLE_LABELS = {
    "manager": "مدير",
    "supervisor": "مشرف",
    "entry": "موظف إدخال",
    "viewer": "مطالعة فقط",
}

# كل صلاحية والأدوار المسموح بها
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
}


def role_allowed(role: str, permission: str) -> bool:
    return role in PERMISSIONS.get(permission, ())


def ensure(employee, permission: str, db=None, request=None) -> None:
    """إن لم تكن الصلاحية موجودة: يسجل المحاولة ويرفض 403."""
    if role_allowed(employee.role, permission):
        return
    if db is not None and request is not None:
        from .services.audit_service import log_blocked
        log_blocked(
            db,
            employee=employee,
            action="permission_denied",
            reason=f"محاولة غير مصرح بها: {PERMISSION_LABELS.get(permission, permission)}",
            request=request,
        )
        db.commit()
    raise HTTPException(status_code=403, detail="لا تملك صلاحية تنفيذ هذه العملية")


def audit_scope(role: str) -> str:
    """نطاق سجل التغييرات: all / own / none."""
    if role in ("manager", "supervisor"):
        return "all"
    if role == "entry":
        return "own"
    return "none"
