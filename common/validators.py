"""التحقق من المدخلات."""
from __future__ import annotations

import re
from datetime import date

from .arabic import normalize_number
from .config import PASSWORD_MIN_LENGTH


def normalize_date(value) -> str:
    """تحويل صيغ التواريخ الشائعة إلى ISO (YYYY-MM-DD) مع الحفاظ على النص عند التعذّر."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    match = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", raw)
    if match:
        year, month, day = (int(part) for part in match.groups())
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return raw
    match = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", raw)
    if match:
        first, second, year = (int(part) for part in match.groups())
        if first > 12 >= second:
            day, month = first, second
        elif second > 12 >= first:
            day, month = second, first
        else:
            day, month = first, second
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return raw
    match = re.fullmatch(r"(\d{1,2})[-/.]?(\d{1,2})(\d{4})", raw)
    if match:
        day, month, year = (int(part) for part in match.groups())
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return raw
    match = re.fullmatch(r"(\d{2})(\d{2})[-/.](\d{4})", raw)
    if match:
        day, month, year = (int(part) for part in match.groups())
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return raw
    return raw


def parse_store_number(value) -> int:
    """رقم متجر: عدد صحيح موجب، يقبل الأرقام العربية الهندية."""
    raw = normalize_number(value).replace(" ", "")
    if raw == "":
        raise ValueError("رقم المتجر إلزامي")
    if not re.fullmatch(r"\d+", raw):
        raise ValueError("رقم المتجر يجب أن يكون عددًا صحيحًا موجبًا")
    number = int(raw)
    if number <= 0:
        raise ValueError("رقم المتجر يجب أن يكون أكبر من صفر")
    return number


def validate_store_payload(data: dict) -> list[str]:
    """تحذيرات نصية للحقول الإلزامية والمستحسنة."""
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
    folder = str(data.get("folder") or "").strip()
    if folder:
        if not folder.isdigit():
            warnings.append("رقم المجلد يجب أن يكون عددًا صحيحًا")
        else:
            number = int(folder)
            if not 1 <= number <= 999:
                warnings.append("رقم المجلد خارج النطاق 1-999")
            elif not 190 <= number <= 220:
                warnings.append(f"رقم المجلد {number} خارج المدى الشائع 190-220 — يُرجى مراجعته")
    return warnings


# كلمات مرور شائعة تُرفض مباشرة — قائمة مختصرة مقصودة بلا مفسرات ضخمة
COMMON_PASSWORDS = {
    "password", "password1", "password123", "123456", "1234567", "12345678",
    "123456789", "111111", "000000", "654321", "123123", "abc123", "qwerty",
    "qwerty123", "letmein", "welcome", "iloveyou", "monkey", "dragon",
    "admin123", "admin@123", "p@ssw0rd", "passw0rd", "1234qwer", "qazwsx",
    "master123", "test123", "guest123", "user123", "123abc", "abcd1234",
    "كلمةالمرور", "كلمةالمرور1", "السجل123", "المتجر123",
}


def validate_password(password: str, username: str = "", full_name: str = "") -> list[str]:
    errors: list[str] = []
    if not password or len(password) < PASSWORD_MIN_LENGTH:
        errors.append(f"كلمة المرور يجب ألا تقل عن {PASSWORD_MIN_LENGTH} أحرف")
    if password and not re.search(r"[A-Za-z\u0600-\u06FF]", password):
        errors.append("كلمة المرور يجب أن تحتوي على حرف واحد على الأقل")
    if password and not re.search(r"\d", password):
        errors.append("كلمة المرور يجب أن تحتوي على رقم واحد على الأقل")
    lowered = (password or "").lower()
    if lowered in COMMON_PASSWORDS:
        errors.append("كلمة المرور شائعة جدًا وسهلة التخمين — اختر كلمة أقوى")
    stripped_user = (username or "").strip().lower()
    if password and len(stripped_user) >= 3 and stripped_user in lowered:
        errors.append("يجب ألا تحتوي كلمة المرور على اسم المستخدم")
    first_name = (full_name or "").strip().split()[0].lower() if (full_name or "").strip() else ""
    if password and len(first_name) >= 3 and first_name in lowered:
        errors.append("يجب ألا تحتوي كلمة المرور على اسمك الأول")
    return errors
