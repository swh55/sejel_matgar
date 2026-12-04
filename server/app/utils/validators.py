"""التحقق من المدخلات وقواعد الإدخال العربية."""
from __future__ import annotations

import re

from .arabic_normalization import normalize_number

PASSWORD_MIN_LENGTH = 8


class ValidationError(ValueError):
    """خطأ تحقق برسالة عربية جاهزة للعرض."""


def parse_store_number(value) -> int:
    """رقم متجر: عدد صحيح موجب، يقبل الأرقام العربية الهندية."""
    raw = normalize_number(value).replace(" ", "")
    if raw == "":
        raise ValidationError("رقم المتجر إلزامي")
    if not re.fullmatch(r"\d+", raw):
        raise ValidationError("رقم المتجر يجب أن يكون عددًا صحيحًا موجبًا")
    number = int(raw)
    if number <= 0:
        raise ValidationError("رقم المتجر يجب أن يكون أكبر من صفر")
    return number


def validate_store_payload(data: dict) -> list[str]:
    """يعيد قائمة تحذيرات/أخطاء نصية (الحقول الإلزامية فقط)."""
    warnings: list[str] = []
    address = str(data.get("address") or "")
    if not address.strip():
        warnings.append("العنوان إلزامي")
    elif len(address.strip()) < 10:
        warnings.append("العنوان قصير جدًا (أقل من 10 أحرف) — يُفضّل مراجعته")
    if not str(data.get("real_estate_area") or "").strip():
        warnings.append("المنطقة العقارية فارغة — يُستحسن تعبئتها لأنها أساس بصمة الموقع")
    if not str(data.get("minutes_number") or "").strip():
        warnings.append("رقم المحضر فارغ — يُستحسن تعبئته لأنه أساس بصمة الموقع")
    if len(str(data.get("notes") or "")) > 20000:
        warnings.append("الملاحظات تتجاوز الحد الموصى به (20,000 حرف)")
    return warnings


def validate_password(password: str) -> list[str]:
    errors: list[str] = []
    if not password or len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"كلمة المرور يجب ألا تقل عن {PASSWORD_MIN_LENGTH} أحرف")
    if password and not re.search(r"[A-Za-z\u0600-\u06FF]", password):
        errors.append("كلمة المرور يجب أن تحتوي على حرف واحد على الأقل")
    if password and not re.search(r"\d", password):
        errors.append("كلمة المرور يجب أن تحتوي على رقم واحد على الأقل")
    return errors


def clean_text(value) -> str:
    """تحويل القيمة إلى نص مع الحفاظ حرفيًا (بدون إعادة تنسيق)."""
    if value is None:
        return ""
    return str(value)
