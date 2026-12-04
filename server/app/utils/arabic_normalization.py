"""تطبيع النص العربي للبحث وفحص التكرار فقط — لا يُستخدم لتغيير النص الأصلي."""
from __future__ import annotations

import re
import unicodedata

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

# التشكيل وعلامات المد والتنوين
_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0653-\u0655]")
_TATWEEL = re.compile("\u0640")
_WHITESPACE = re.compile(r"\s+")
# علامات ترقيم تُزال من نسخة البحث فقط
_PUNCT = re.compile(r"[^\w\s\u0600-\u06FF]", re.UNICODE)

_LETTER_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي",
    "گ": "ك", "ڪ": "ك", "چ": "ج", "پ": "ب", "ڤ": "ف",
})


def normalize_arabic(text: str | int | float | None, remove_punctuation: bool = True) -> str:
    """تطبيع كامل: NFC، إزالة التشكيل والتطويل، توحيد الحروف والأرقام والمسافات."""
    if text is None:
        return ""
    value = str(text)
    value = unicodedata.normalize("NFC", value)
    value = value.translate(ARABIC_DIGITS)
    value = _DIACRITICS.sub("", value)
    value = _TATWEEL.sub("", value)
    value = value.translate(_LETTER_MAP)
    value = value.lower()
    if remove_punctuation:
        value = _PUNCT.sub(" ", value)
    value = _WHITESPACE.sub(" ", value).strip()
    return value


def normalize_number(value: str | int | None) -> str:
    """تحويل الأرقام العربية الهندية إلى غربية مع إزالة المسافات."""
    if value is None:
        return ""
    return str(value).translate(ARABIC_DIGITS).strip()


def normalize_light(text: str | None) -> str:
    """تطبيع دون إزالة علامات الترقيم (للمقارنات التي تحتاجها)."""
    return normalize_arabic(text, remove_punctuation=False)
