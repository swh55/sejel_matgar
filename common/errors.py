"""أخطاء موحدة برسائل عربية."""
from __future__ import annotations


class ServiceError(Exception):
    """خطأ منطقي يُعرض للمستخدم برسالة عربية واضحة."""

    def __init__(self, status: int = 400, message: str = "", code: str = ""):
        super().__init__(message)
        self.status = status
        self.message = message or "حدث خطأ غير متوقع"
        self.code = code


class DBError(Exception):
    """خطأ في ملف قاعدة البيانات."""
