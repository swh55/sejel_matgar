"""المتاجر: بحث، إضافة، تعديل مدار، إبطال، فحص تكرار، خط زمني."""
from __future__ import annotations

import math
import re

from .arabic import fuzzy_match, normalize_arabic, normalize_number
from .audit import audit_scope, log, log_access
from .config import REGISTRY_ID, MAX_EXPORT_ROWS
from .errors import ServiceError
from .fingerprint import compute_fingerprint, fingerprint_is_partial_match
from .permissions import ensure
from .security import now_str
from .validators import normalize_date, parse_store_number, validate_store_payload
from . import value_lists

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

NORMALIZED_FIELDS = {
    "address": "address_norm",
    "owner": "owner_norm",
    "investors": "investors_norm",
    "commercial_register_number": "commercial_register_number_norm",
    "notes": "notes_norm",
    "lawsuit_indicators": "lawsuit_indicators_norm",
    "other_flags": "other_flags_norm",
    "seizure": "seizure_norm",
    "insurance": "insurance_norm",
    "benefit": "benefit_norm",
}

FLAG_COLUMNS = {
    "insurance": "insurance_norm",
    "benefit": "benefit_norm",
    "seizure": "seizure_norm",
    "lawsuit": "lawsuit_indicators_norm",
    "other": "other_flags_norm",
}

SORT_COLUMNS = {
    "id": "id", "store_number": "store_number", "address": "address",
    "owner": "owner", "investors": "investors",
    "commercial_register_number": "commercial_register_number",
    "store_type": "store_type", "created_at": "created_at",
    "updated_at": "updated_at", "is_active": "is_active",
    "neighborhood": "neighborhood", "folder": "folder",
    "governorate": "governorate", "owner_type": "owner_type",
}

STORE_COLUMNS = IDENTITY_FIELDS + MANAGED_FIELDS

_INSERT_COLUMNS = STORE_COLUMNS + (
    "registry_id", "location_fingerprint", *NORMALIZED_FIELDS.values(),
    "created_by", "is_active", "created_at", "updated_at", "row_version",
)


def _public(row: dict) -> dict:
    data = dict(row)
    data["is_active"] = bool(data.get("is_active"))
    data.pop("password_hash", None)
    return data


def _apply_norms(data: dict) -> dict:
    for source, target in NORMALIZED_FIELDS.items():
        data[target] = normalize_arabic(data.get(source) or "")
    data["location_fingerprint"] = compute_fingerprint(data)
    return data


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"



def _join_parts(parts) -> str:
    return " ".join(str(part) for part in parts if str(part or "").strip())


def normalize_governorate(value) -> str:
    """توحيد صيغ المحافظة."""
    raw = str(value or "").strip()
    if raw in ("حلب", "حلب "):
        return "محافظة حلب"
    if raw in ("دمشق", "دمشق "):
        return "محافظة دمشق"
    return raw


def normalize_store_type(value) -> str:
    """توحيد صيغ نوع المتجر الشائعة."""
    raw = str(value or "").strip()
    mapping = {
        "نهائي": "متجر نهائي",
        "متجر نهائي": "متجر نهائي",
        "بحاجة ترميم": "يحتاج ترميم",
        "ترميم": "يحتاج ترميم",
        "يحتاج ترميم": "يحتاج ترميم",
        "بلا سجلات": "بلا سجلات",
        "يحتاج تدقيق": "يحتاج تدقيق",
    }
    return mapping.get(raw, raw)


def normalize_doors(value) -> str:
    """توحيد فواصل الأبواب إلى « - » مع الحفاظ على المدى."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    for separator in ("،", ",", "/", "_", "+", "|"):
        raw = raw.replace(separator, " - ")
    raw = re.sub(r"\s+", " ", raw)
    return raw.strip(" -")


def split_number_suffix(value) -> tuple[str, str]:
    """فصل الرقم عن الملحق النصي (محضر # 123 → 123، محضر)."""
    raw = str(value or "").strip()
    if not raw:
        return "", ""
    digits = "".join(ch for ch in raw if ch.isdigit() or ch in "٠١٢٣٤٥٦٧٨٩")
    suffix = "".join(ch for ch in raw if not (ch.isdigit() or ch in "٠١٢٣٤٥٦٧٨٩"))
    suffix = suffix.strip(" #:-—–")
    return normalize_number(digits), suffix.strip()


def compose_address(data: dict) -> str:
    """توليد العنوان من الحقول المنظمة بدل الإدخال اليدوي."""
    prefix = " - ".join(
        str(data.get(field) or "").strip()
        for field in ("governorate", "neighborhood", "street", "building")
        if str(data.get(field) or "").strip()
    )
    details: list[str] = []
    minutes = str(data.get("minutes_number") or "").strip()
    if minutes:
        suffix = str(data.get("minutes_suffix") or "").strip()
        details.append(f"محضر {minutes}" + (f" {suffix}" if suffix else ""))
    subdivision = str(data.get("subdivision_number") or "").strip()
    if subdivision:
        suffix = str(data.get("subdivision_suffix") or "").strip()
        details.append(f"مقسم {subdivision}" + (f" {suffix}" if suffix else ""))
    doors = str(data.get("doors") or "").strip()
    if doors:
        details.append(f"أبواب {doors}")
    area = str(data.get("real_estate_area") or "").strip()
    if area:
        details.append(f"منطقة عقارية {area}")
    if prefix and details:
        return prefix + "، " + "، ".join(details)
    return prefix or "، ".join(details)


def compose_owner_proof(data: dict) -> str:
    return _join_parts([
        data.get("owner_doc_type") or "",
        f"رقم {data.get('owner_doc_number')}" if data.get("owner_doc_number") else "",
        f"تاريخ {data.get('owner_doc_date')}" if data.get("owner_doc_date") else "",
        f"صادر عن {data.get('owner_doc_authority')}" if data.get("owner_doc_authority") else "",
        data.get("owner_doc_notes") or "",
    ])


def compose_investor_proof(data: dict) -> str:
    if str(data.get("investor_is_owner") or "") == "1" or str(data.get("investors") or "").strip() == "نفسه":
        return "نفس معلومات المالك"
    return _join_parts([
        data.get("investor_doc_type") or "",
        f"رقم {data.get('investor_doc_number')}" if data.get("investor_doc_number") else "",
        f"تاريخ {data.get('investor_doc_date')}" if data.get("investor_doc_date") else "",
        f"مدة الإيجار {data.get('investor_lease_duration')}" if data.get("investor_lease_duration") else "",
        f"من {data.get('investor_lease_from')}" if data.get("investor_lease_from") else "",
        f"حتى {data.get('investor_lease_to')}" if data.get("investor_lease_to") else "",
        f"صادر عن {data.get('investor_doc_authority')}" if data.get("investor_doc_authority") else "",
    ])


def compose_store_elements(data: dict) -> str:
    return _join_parts([
        data.get("store_elements_type") or "",
        f"رقم {data.get('store_elements_number')}" if data.get("store_elements_number") else "",
        f"تاريخ {data.get('store_elements_date')}" if data.get("store_elements_date") else "",
        f"صادر عن {data.get('store_elements_authority')}" if data.get("store_elements_authority") else "",
    ])


def compose_store_branches(data: dict) -> str:
    return _join_parts([
        data.get("branch_type") or "",
        f"رقم {data.get('branch_number')}" if data.get("branch_number") else "",
        data.get("branch_governorate") or "",
    ])


def compose_managers(data: dict) -> str:
    return _join_parts([
        data.get("manager_capacity") or "",
        data.get("manager_name") or "",
        f"مدة الولاية {data.get('manager_term')}" if data.get("manager_term") else "",
        f"من {data.get('manager_start_date')}" if data.get("manager_start_date") else "",
    ])


def _compose_structured(data: dict) -> dict:
    """توليد الملخصات النصية من الحقول المنظمة."""
    result = dict(data)
    if any(result.get(field) for field in (
        "owner_doc_type", "owner_doc_number", "owner_doc_date",
        "owner_doc_authority", "owner_doc_notes",
    )):
        result["owner_id_date"] = compose_owner_proof(result)
    if str(result.get("investor_is_owner") or "") == "1" or str(result.get("investors") or "").strip() == "نفسه":
        result["investors_id_date"] = "نفس معلومات المالك"
        if not str(result.get("investors") or "").strip():
            result["investors"] = "نفسه"
    elif any(result.get(field) for field in (
        "investor_doc_type", "investor_doc_number", "investor_doc_date",
        "investor_lease_duration", "investor_lease_from", "investor_lease_to",
        "investor_doc_authority",
    )):
        result["investors_id_date"] = compose_investor_proof(result)
    if any(result.get(field) for field in (
        "store_elements_type", "store_elements_number", "store_elements_date", "store_elements_authority",
    )):
        result["store_elements"] = compose_store_elements(result)
    if any(result.get(field) for field in ("branch_type", "branch_number", "branch_governorate")):
        result["store_branches"] = compose_store_branches(result)
    if any(result.get(field) for field in ("manager_capacity", "manager_name", "manager_term", "manager_start_date")):
        result["managers_and_authorized"] = compose_managers(result)
    if not str(result.get("address") or "").strip():
        result["address"] = compose_address(result)
    return result


def _ensure_combo_values(svc, data: dict) -> None:
    """إضافة قيم الحقول القابلة للإضافة (الحي/الشارع/البناء) إلى قوائم القيم."""
    for key, field in (("neighborhoods", "neighborhood"), ("streets", "street"), ("buildings", "building")):
        value = str(data.get(field) or "").strip()
        if value:
            value_lists.ensure_value(svc.db, key, value, svc.employee, svc.machine_name, svc.app_name)


def next_store_number(svc) -> int:
    """أول رقم متاح بعد آخر رقم مسجل."""
    row = svc.db.one("SELECT MAX(store_number) AS max_number FROM stores")
    return int(row["max_number"] or 0) + 1

def _payload_data(payload: dict) -> dict:
    data = {key: ("" if payload.get(key) is None else str(payload.get(key))) for key in STORE_COLUMNS}
    raw_number = str(data.get("store_number") or "").strip()
    data["store_number"] = parse_store_number(raw_number) if raw_number else ""
    data["investor_is_owner"] = "1" if str(data.get("investor_is_owner") or "").lower() in ("1", "true", "on") else "0"
    for field in (
        "store_date", "commercial_register_date", "owner_doc_date", "investor_doc_date",
        "investor_lease_from", "investor_lease_to", "store_elements_date", "manager_start_date",
    ):
        data[field] = normalize_date(data.get(field))
    data["doors"] = normalize_doors(data.get("doors"))
    data["folder"] = re.sub(r"^\s*مجلد\s*", "", str(data.get("folder") or "")).strip()
    data["governorate"] = normalize_governorate(data.get("governorate"))
    data["store_type"] = normalize_store_type(data.get("store_type"))
    if not str(data.get("minutes_suffix") or "").strip():
        number, suffix = split_number_suffix(data.get("minutes_number"))
        if suffix:
            data["minutes_number"] = number
            data["minutes_suffix"] = suffix
    if not str(data.get("subdivision_suffix") or "").strip():
        number, suffix = split_number_suffix(data.get("subdivision_number"))
        if suffix:
            data["subdivision_number"] = number
            data["subdivision_suffix"] = suffix
    return _compose_structured(data)


# ---------------------------------------------------------------- فحص التكرار

def _name_warnings(svc, data: dict) -> list[dict]:
    warnings = []
    owner_norm = normalize_arabic(data.get("owner") or "")
    investors_norm = normalize_arabic(data.get("investors") or "")
    if owner_norm:
        row = svc.db.one(
            "SELECT store_number FROM stores WHERE owner_norm = ? LIMIT 1", (owner_norm,)
        )
        if row:
            warnings.append({"type": "owner", "message": f"يوجد متجر بنفس صاحب المتجر: رقم {row['store_number']}"})
    if investors_norm:
        row = svc.db.one(
            "SELECT store_number FROM stores WHERE investors_norm = ? LIMIT 1", (investors_norm,)
        )
        if row:
            warnings.append({"type": "investors", "message": f"يوجد متجر بنفس المستثمر: رقم {row['store_number']}"})
    return warnings


def _partial_candidates(svc, data: dict) -> list[dict]:
    conditions = []
    params: list = []
    if str(data.get("real_estate_area") or "").strip():
        conditions.append("real_estate_area LIKE ? ESCAPE '\\'")
        params.append(_like(str(data["real_estate_area"])))
    if str(data.get("minutes_number") or "").strip():
        conditions.append("minutes_number LIKE ? ESCAPE '\\'")
        params.append(_like(str(data["minutes_number"])))
    if str(data.get("address") or "").strip():
        conditions.append("address LIKE ? ESCAPE '\\'")
        params.append(_like(str(data["address"])[:30]))
    plot = str(data.get("plot") or "").strip()
    shop = str(data.get("shop_number") or "").strip()
    if plot and shop:
        conditions.append("plot = ? AND shop_number = ?")
        params.extend([plot, shop])
    if not conditions:
        return []
    where = " OR ".join(conditions)
    rows = svc.db.query(
        f"SELECT * FROM stores WHERE registry_id = ? AND ({where}) LIMIT 100",
        [REGISTRY_ID, *params],
    )
    return [row for row in rows if fingerprint_is_partial_match(data, row)]


def duplicate_check(svc, payload: dict) -> dict:
    """فحص حي قبل الحفظ: رقم، بصمة، تطابق جزئي، تشابه اسمي."""
    ensure(svc, "create_store")
    data = _payload_data(payload)
    _apply_norms(data)
    result: dict = {
        "store_number": data["store_number"],
        "suggested_number": None,
        "location_fingerprint": data["location_fingerprint"],
        "exact_number": None,
        "exact_fingerprint": None,
        "partial_matches": [],
        "name_warnings": _name_warnings(svc, data),
        "warnings": validate_store_payload(data),
    }
    if data["store_number"]:
        number_match = svc.db.one(
            "SELECT * FROM stores WHERE registry_id = ? AND store_number = ?",
            (REGISTRY_ID, data["store_number"]),
        )
        if number_match:
            result["exact_number"] = _public(number_match)
    else:
        result["suggested_number"] = next_store_number(svc)
    if data["location_fingerprint"]:
        fp_match = svc.db.one(
            "SELECT * FROM stores WHERE registry_id = ? AND location_fingerprint = ?",
            (REGISTRY_ID, data["location_fingerprint"]),
        )
        if fp_match:
            result["exact_fingerprint"] = _public(fp_match)
    if not result["exact_number"] and not result["exact_fingerprint"]:
        result["partial_matches"] = [_public(row) for row in _partial_candidates(svc, data)]
    return result


# ---------------------------------------------------------------- إضافة متجر

def create_store(svc, payload: dict) -> dict:
    ensure(svc, "create_store")
    if not str(payload.get("store_number") or "").strip():
        payload = {**payload, "store_number": str(next_store_number(svc))}
    data = _payload_data(payload)
    if not str(data.get("address") or "").strip():
        raise ServiceError(422, "العنوان إلزامي")

    check = duplicate_check(svc, {**payload, "store_number": data["store_number"]})
    if check["exact_number"]:
        log(svc.db.conn, svc.employee, "blocked_duplicate", table_name="stores",
            store_number=data["store_number"], registry_id=REGISTRY_ID,
            reason="محاولة إضافة برقم متجر مكرر",
            machine=svc.machine_name, app=svc.app_name)
        svc.db.commit()
        raise ServiceError(409, f"رقم المتجر {data['store_number']} موجود مسبقًا ضمن الأمانة", "duplicate_store_number")
    if check["exact_fingerprint"]:
        log(svc.db.conn, svc.employee, "blocked_duplicate", table_name="stores",
            store_number=data["store_number"], registry_id=REGISTRY_ID,
            reason="محاولة إضافة ببصمة موقع مكررة",
            machine=svc.machine_name, app=svc.app_name)
        svc.db.commit()
        raise ServiceError(409, "بصمة الموقع العقاري مطابقة لمتجر آخر — لا يمكن الحفظ", "duplicate_fingerprint")
    if check["partial_matches"]:
        if not payload.get("override_reason"):
            raise ServiceError(
                409,
                "توجد مطابقات جزئية محتملة. راجعها وأدخل سبب عدم التطابق للمتابعة",
                "partial_match",
            )
        ensure(svc, "override_partial_match")

    data["registry_id"] = REGISTRY_ID
    _apply_norms(data)
    now = now_str()
    values = [data.get(col, "") for col in STORE_COLUMNS]
    values.extend([
        REGISTRY_ID, data["location_fingerprint"],
        *[data[target] for target in NORMALIZED_FIELDS.values()],
        svc.employee["id"], 1, now, now, 1,
    ])
    placeholders = ", ".join(["?"] * len(_INSERT_COLUMNS))
    columns_sql = ", ".join(_INSERT_COLUMNS)

    try:
        with svc.db.write() as conn:
            cursor = conn.execute(
                f"INSERT INTO stores ({columns_sql}) VALUES ({placeholders})", values
            )
            store_id = cursor.lastrowid
            log(conn, svc.employee, "insert", table_name="stores", store_id=store_id,
                store_number=data["store_number"], registry_id=REGISTRY_ID,
                reason=payload.get("override_reason") or None,
                machine=svc.machine_name, app=svc.app_name,
                details={
                    "warnings": check["warnings"],
                    "name_warnings": check["name_warnings"],
                    "override_reason": payload.get("override_reason") or "",
                })
    except Exception as exc:
        raise ServiceError(409, "تعارض في قاعدة البيانات: رقم المتجر أو بصمة الموقع مكررة") from exc

    _ensure_combo_values(svc, data)
    row = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    return {"store": _public(row), "warnings": check["warnings"], "name_warnings": check["name_warnings"]}


# ---------------------------------------------------------------- تعديل مدار

def update_store(svc, store_id: int, payload: dict) -> dict:
    ensure(svc, "update_managed")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")

    expected = payload.get("expected_row_version")
    try:
        expected = int(expected)
    except (TypeError, ValueError):
        expected = None
    if expected is None or expected != store["row_version"]:
        log(svc.db.conn, svc.employee, "permission_denied", table_name="stores",
            store_id=store_id, store_number=store["store_number"],
            reason="تعديل متعارض: رقم الإصدار غير مطابق",
            machine=svc.machine_name, app=svc.app_name)
        svc.db.commit()
        raise ServiceError(
            409,
            "تم تعديل هذا السجل من موظف آخر أثناء تحريرك. الرجاء تحديث البيانات وإعادة التعديل.",
            "version_conflict",
        )

    attempted_identity = [
        field for field in IDENTITY_FIELDS
        if field in payload and str(payload.get(field) or "") != str(store[field] or "")
    ]
    if attempted_identity:
        log(svc.db.conn, svc.employee, "blocked_identity_edit", table_name="stores",
            store_id=store_id, store_number=store["store_number"],
            field=", ".join(attempted_identity),
            reason="محاولة تعديل حقل هوية من المسار العام",
            machine=svc.machine_name, app=svc.app_name)
        svc.db.commit()
        raise ServiceError(403, "يمنع تعديل حقول الهوية إلا عبر مسار تصحيح معتمد")

    changes = []
    values: dict = {}
    for field in MANAGED_FIELDS:
        if field not in payload or payload[field] is None:
            continue
        new_value = str(payload[field])
        old_value = str(store[field] or "")
        if new_value != old_value:
            changes.append((field, old_value, new_value))
            values[field] = new_value

    structured = _compose_structured({**store, **values})
    for field in (
        "owner_id_date", "investors_id_date", "store_elements",
        "store_branches", "managers_and_authorized",
    ):
        new_value = str(structured.get(field) or "")
        if new_value and new_value != str(store.get(field) or ""):
            values[field] = new_value
            changes.append((field, str(store.get(field) or ""), new_value))

    if not changes:
        return {"store": _public(store), "changes": [], "message": "لا توجد تغييرات"}

    set_sql = ", ".join(f"{field} = ?" for field in values)
    set_sql += ", row_version = row_version + 1, updated_at = ?"
    params = [*values.values(), now_str(), store_id, expected]
    with svc.db.write() as conn:
        cursor = conn.execute(
            f"UPDATE stores SET {set_sql} WHERE id = ? AND row_version = ?", params
        )
        if cursor.rowcount == 0:
            raise ServiceError(
                409,
                "تم تعديل هذا السجل من موظف آخر أثناء تحريرك. الرجاء تحديث البيانات وإعادة التعديل.",
                "version_conflict",
            )
        for field, old_value, new_value in changes:
            log(conn, svc.employee, "update", table_name="stores", store_id=store_id,
                store_number=store["store_number"], registry_id=store["registry_id"],
                field=field, old_value=old_value, new_value=new_value,
                reason=payload.get("reason") or None,
                machine=svc.machine_name, app=svc.app_name)

    _ensure_combo_values(svc, values)
    row = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    return {
        "store": _public(row),
        "changes": [{"field": f, "old": o, "new": n} for f, o, n in changes],
    }


def deactivate_store(svc, store_id: int, reason: str) -> dict:
    ensure(svc, "deactivate_store")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")
    if not store["is_active"]:
        raise ServiceError(400, "السجل مبطل مسبقًا")
    reason = (reason or "").strip()
    if len(reason) < 3:
        raise ServiceError(422, "سبب الإبطال إلزامي")

    with svc.db.write() as conn:
        conn.execute(
            """UPDATE stores SET is_active = 0, deactivated_reason = ?, deactivated_by = ?,
               deactivated_at = ?, updated_at = ?, row_version = row_version + 1
               WHERE id = ?""",
            (reason, svc.employee["id"], now_str(), now_str(), store_id),
        )
        log(conn, svc.employee, "deactivate", table_name="stores", store_id=store_id,
            store_number=store["store_number"], registry_id=store["registry_id"],
            field="is_active", old_value="1", new_value="0", reason=reason,
            machine=svc.machine_name, app=svc.app_name)

    row = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    return {"store": _public(row)}


# ---------------------------------------------------------------- عرض وبحث

def get_store(svc, store_id: int, log_view: bool = True) -> dict:
    ensure(svc, "view_store")
    row = svc.db.one(
        """SELECT s.*, e.full_name AS created_by_name, e2.full_name AS deactivated_by_name
           FROM stores s
           LEFT JOIN employees e ON e.id = s.created_by
           LEFT JOIN employees e2 ON e2.id = s.deactivated_by
           WHERE s.id = ?""",
        (store_id,),
    )
    if row is None:
        raise ServiceError(404, "المتجر غير موجود")
    if log_view:
        log_access(svc.db.conn, svc.employee, "view_store", target_type="store",
                   target_id=store_id, store_number=row["store_number"],
                   registry_id=row["registry_id"],
                   machine=svc.machine_name, app=svc.app_name)
        svc.db.commit()
    return _public(row)


def _build_where(filters: dict, include_text: bool = True) -> tuple[str, list]:
    where: list[str] = []
    params: list = []
    status = filters.get("status") or "active"
    if status == "active":
        where.append("is_active = 1")
    elif status == "inactive":
        where.append("is_active = 0")

    if filters.get("store_number"):
        raw = normalize_number(str(filters["store_number"])).strip()
        if raw.isdigit():
            where.append("store_number = ?")
            params.append(int(raw))
        else:
            where.append("CAST(store_number AS TEXT) LIKE ? ESCAPE '\\'")
            params.append(_like(raw))
    if filters.get("store_type"):
        where.append("store_type LIKE ? ESCAPE '\\'")
        params.append(_like(str(filters["store_type"])))
    if filters.get("real_estate_area"):
        where.append("real_estate_area LIKE ? ESCAPE '\\'")
        params.append(_like(str(filters["real_estate_area"])))
    if filters.get("governorate"):
        where.append("governorate LIKE ? ESCAPE '\\'")
        params.append(_like(str(filters["governorate"])))
    if filters.get("neighborhood"):
        where.append("neighborhood LIKE ? ESCAPE '\\'")
        params.append(_like(str(filters["neighborhood"])))
    if filters.get("folder"):
        where.append("folder = ?")
        params.append(str(filters["folder"]).strip())
    if filters.get("date_from"):
        where.append("created_at >= ?")
        params.append(filters["date_from"])
    if filters.get("date_to"):
        end = filters["date_to"] + " 23:59:59" if len(filters["date_to"]) == 10 else filters["date_to"]
        where.append("created_at <= ?")
        params.append(end)

    flags = [f.strip() for f in str(filters.get("flags") or "").split(",") if f.strip()]
    if "none" in flags:
        where.extend([
            "insurance_norm = ''", "benefit_norm = ''", "seizure_norm = ''",
            "lawsuit_indicators_norm = ''", "other_flags_norm = ''",
        ])
    elif flags:
        conds = [f"{FLAG_COLUMNS[flag]} != ''" for flag in flags if flag in FLAG_COLUMNS]
        if conds:
            where.append("(" + " OR ".join(conds) + ")")

    if include_text:
        pairs = (
            ("owner", "owner_norm"),
            ("investors", "investors_norm"),
            ("address", "address_norm"),
            ("commercial_register_number", "commercial_register_number_norm"),
            ("notes", "notes_norm"),
        )
        for key, column in pairs:
            if filters.get(key):
                where.append(f"{column} LIKE ? ESCAPE '\\'")
                params.append(_like(normalize_arabic(str(filters[key]))))

    sql = ("WHERE " + " AND ".join(where)) if where else ""
    return sql, params


def search_stores(svc, filters: dict) -> dict:
    ensure(svc, "search_stores")
    page = max(1, int(filters.get("page") or 1))
    page_size = min(100, max(1, int(filters.get("page_size") or 20)))
    sort_col = SORT_COLUMNS.get(filters.get("sort_by") or "store_number", "store_number")
    sort_dir = "DESC" if str(filters.get("sort_dir") or "asc").lower() == "desc" else "ASC"

    where_sql, params = _build_where(filters, include_text=True)
    total = svc.db.scalar(f"SELECT COUNT(*) FROM stores {where_sql}", params)

    fuzzy_used = False
    terms = [
        normalize_arabic(str(filters[key]))
        for key in ("owner", "investors", "address", "notes", "commercial_register_number")
        if filters.get(key)
    ]
    if total == 0 and any(len(t) >= 3 for t in terms):
        base_where, base_params = _build_where(filters, include_text=False)
        candidates = svc.db.query(
            f"""SELECT id, owner, investors, address, notes, owner_id_date, investors_id_date
                FROM stores {base_where} LIMIT 6000""",
            base_params,
        )
        matched = []
        for row in candidates:
            haystack = normalize_arabic(" ".join(
                row[key] or "" for key in ("owner", "investors", "address", "notes", "owner_id_date", "investors_id_date")
            ))
            if any(fuzzy_match(term, haystack) for term in terms if len(term) >= 3):
                matched.append(row["id"])
        if matched:
            ids_sql = ", ".join("?" * len(matched))
            where_sql, params = _build_where(filters, include_text=False)
            where_sql = (where_sql + " AND" if where_sql else "WHERE") + f" id IN ({ids_sql})"
            params = params + matched
            total = svc.db.scalar(f"SELECT COUNT(*) FROM stores {where_sql}", params)
            fuzzy_used = True

    offset = (page - 1) * page_size
    rows = svc.db.query(
        f"SELECT * FROM stores {where_sql} ORDER BY {sort_col} {sort_dir}, id ASC LIMIT ? OFFSET ?",
        [*params, page_size, offset],
    )

    log_access(svc.db.conn, svc.employee, "search_stores", target_type="store",
               registry_id=REGISTRY_ID,
               query={k: v for k, v in filters.items() if v not in (None, "", [], {})},
               machine=svc.machine_name, app=svc.app_name)
    svc.db.commit()

    return {
        "items": [_public(row) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, math.ceil(total / page_size)) if total else 1,
        "fuzzy_used": fuzzy_used,
    }


def store_timeline(svc, store_id: int) -> dict:
    ensure(svc, "view_store")
    scope = audit_scope(svc.employee["role"])
    if scope == "none":
        return {"items": []}
    where = "store_id = ?"
    params: list = [store_id]
    if scope == "own":
        where += " AND employee_id = ?"
        params.append(svc.employee["id"])
    rows = svc.db.query(
        f"SELECT * FROM audit_log WHERE {where} ORDER BY id DESC LIMIT 500", params
    )
    return {"items": rows}


def list_for_export(svc, filters: dict) -> list[dict]:
    ensure(svc, "export_search")
    where_sql, params = _build_where(filters, include_text=True)
    return svc.db.query(
        f"SELECT * FROM stores {where_sql} ORDER BY store_number ASC, id ASC LIMIT ?",
        [*params, MAX_EXPORT_ROWS],
    )
