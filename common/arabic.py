"""تطبيع النص العربي للبحث وفحص التكرار فقط — لا يغيّر النص الأصلي."""
from __future__ import annotations

import difflib
import re
import unicodedata

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0653-\u0655]")
_TATWEEL = re.compile("\u0640")
_WHITESPACE = re.compile(r"\s+")
_PUNCT = re.compile(r"[^\w\s\u0600-\u06FF]", re.UNICODE)

_LETTER_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي",
    "گ": "ك", "ڪ": "ك", "چ": "ج", "پ": "ب", "ڤ": "ف",
})


def normalize_arabic(text, remove_punctuation: bool = True) -> str:
    """تطبيع كامل: NFC، إزالة التشكيل، توحيد الحروف والأرقام والمسافات."""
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


def normalize_number(value) -> str:
    """تحويل الأرقام العربية الهندية إلى غربية."""
    if value is None:
        return ""
    return str(value).translate(ARABIC_DIGITS).strip()


def fuzzy_match(term: str, text: str, cutoff: float = 0.76) -> bool:
    """تطابق تقريبي يتجاوز الأخطاء الإملائية البسيطة مثل «الفورن/الفرن»."""
    if not text:
        return False
    if term in text:
        return True
    for token in text.split():
        if len(token) < 3:
            continue
        if difflib.SequenceMatcher(None, term, token).ratio() >= cutoff:
            return True
    return difflib.SequenceMatcher(None, term, text).ratio() >= 0.82
