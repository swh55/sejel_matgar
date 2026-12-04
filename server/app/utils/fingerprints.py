"""حساب بصمة الموقع العقاري وفحص التطابق."""
from __future__ import annotations

import hashlib

from .arabic_normalization import normalize_arabic

FINGERPRINT_FIELDS = (
    "real_estate_area",
    "minutes_number",
    "subdivision_number",
    "plot",
    "shop_number",
    "doors",
    "building",
)


def compute_fingerprint(data: dict) -> str:
    """بصمة من الحقول العقارية السبعة بعد التطبيع. فارغة إذا كانت كل الحقول فارغة."""
    parts = [normalize_arabic(data.get(field) or "") for field in FINGERPRINT_FIELDS]
    if not any(parts):
        return ""
    joined = "|".join(parts).encode("utf-8")
    return hashlib.sha1(joined).hexdigest()


def fingerprint_is_partial_match(a: dict, b: dict) -> bool:
    """تطابق جزئي: تشابه قوي في العنوان أو القطعة/الحانوت أو منطقة/محضر/حي."""
    area_a = normalize_arabic(a.get("real_estate_area") or "")
    area_b = normalize_arabic(b.get("real_estate_area") or "")
    minutes_a = normalize_arabic(a.get("minutes_number") or "")
    minutes_b = normalize_arabic(b.get("minutes_number") or "")
    address_a = normalize_arabic(a.get("address") or "")
    address_b = normalize_arabic(b.get("address") or "")
    plot_a = normalize_arabic(a.get("plot") or "")
    plot_b = normalize_arabic(b.get("plot") or "")
    shop_a = normalize_arabic(a.get("shop_number") or "")
    shop_b = normalize_arabic(b.get("shop_number") or "")
    neighborhood_a = normalize_arabic(a.get("neighborhood") or "")
    neighborhood_b = normalize_arabic(b.get("neighborhood") or "")

    if address_a and address_b and (address_a in address_b or address_b in address_a):
        return True
    if plot_a and plot_b and plot_a == plot_b and shop_a and shop_b and shop_a == shop_b:
        return True
    if (
        area_a and area_b and area_a == area_b
        and minutes_a and minutes_b and minutes_a == minutes_b
        and neighborhood_a and neighborhood_b and neighborhood_a == neighborhood_b
    ):
        return True
    return False
