"""خدمة المتاجر: البحث، الإضافة، التعديل المدار، الإبطال، فحص التكرار."""
from __future__ import annotations

import difflib
import math
import re

from fastapi import HTTPException, Request
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session

from .. import config, models
from ..permissions import ensure
from ..utils.arabic_normalization import normalize_arabic
from ..utils.fingerprints import compute_fingerprint, fingerprint_is_partial_match
from ..utils.security import now_str
from ..utils.validators import ValidationError, parse_store_number, validate_store_payload
from . import audit_service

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
    "id": models.Store.id,
    "store_number": models.Store.store_number,
    "address": models.Store.address,
    "owner": models.Store.owner,
    "investors": models.Store.investors,
    "commercial_register_number": models.Store.commercial_register_number,
    "store_type": models.Store.store_type,
    "created_at": models.Store.created_at,
    "updated_at": models.Store.updated_at,
    "is_active": models.Store.is_active,
    "neighborhood": models.Store.neighborhood,
}


def store_to_dict(store: models.Store) -> dict:
    data = {c.name: getattr(store, c.name) for c in models.Store.__table__.columns}
    data["is_active"] = bool(store.is_active)
    data["row_version"] = store.row_version
    return data


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _like(term: str) -> str:
    return f"%{_escape_like(term)}%"


def _apply_norms(data: dict) -> dict:
    for source, target in NORMALIZED_FIELDS.items():
        data[target] = normalize_arabic(data.get(source) or "")
    data["location_fingerprint"] = compute_fingerprint(data)
    return data


def _integrity_conflict(db: Session, registry_id: int, store_number: int) -> models.Store | None:
    return (
        db.query(models.Store)
        .filter(models.Store.registry_id == registry_id, models.Store.store_number == store_number)
        .first()
    )


def _fingerprint_conflict(db: Session, registry_id: int, fingerprint: str) -> models.Store | None:
    if not fingerprint:
        return None
    return (
        db.query(models.Store)
        .filter(models.Store.registry_id == registry_id, models.Store.location_fingerprint == fingerprint)
        .first()
    )


def _partial_candidates(db: Session, data: dict) -> list[models.Store]:
    area = str(data.get("real_estate_area") or "").strip()
    minutes = str(data.get("minutes_number") or "").strip()
    address = str(data.get("address") or "").strip()
    plot = str(data.get("plot") or "").strip()
    shop = str(data.get("shop_number") or "").strip()

    conditions = []
    if area:
        conditions.append(models.Store.real_estate_area.like(_like(area)))
    if minutes:
        conditions.append(models.Store.minutes_number.like(_like(minutes)))
    if address:
        conditions.append(models.Store.address.like(_like(address[:30])))
    if plot and shop:
        conditions.append(and_(models.Store.plot == plot, models.Store.shop_number == shop))
    if not conditions:
        return []
    rows = (
        db.query(models.Store)
        .filter(models.Store.registry_id == config.REGISTRY_ID, or_(*conditions))
        .limit(100)
        .all()
    )
    return [row for row in rows if fingerprint_is_partial_match(data, store_to_dict(row))]


def _name_warnings(db: Session, data: dict) -> list[dict]:
    warnings = []
    owner_norm = normalize_arabic(data.get("owner") or "")
    investors_norm = normalize_arabic(data.get("investors") or "")
    if owner_norm:
        match = db.query(models.Store).filter(models.Store.owner_norm == owner_norm).first()
        if match:
            warnings.append({"type": "owner", "message": f"يوجد متجر بنفس صاحب المتجر: رقم {match.store_number}"})
    if investors_norm:
        match = db.query(models.Store).filter(models.Store.investors_norm == investors_norm).first()
        if match:
            warnings.append({"type": "investors", "message": f"يوجد متجر بنفس المستثمر: رقم {match.store_number}"})
    return warnings


def duplicate_check(db: Session, data: dict) -> dict:
    """فحص حي قبل الحفظ: رقم، بصمة، تطابق جزئي، تشابه اسمي."""
    store_number = parse_store_number(data.get("store_number"))
    data = dict(data)
    data["store_number"] = store_number
    _apply_norms(data)

    result: dict = {
        "store_number": store_number,
        "location_fingerprint": data["location_fingerprint"],
        "exact_number": None,
        "exact_fingerprint": None,
        "partial_matches": [],
        "name_warnings": _name_warnings(db, data),
        "warnings": validate_store_payload(data),
    }
    number_match = _integrity_conflict(db, config.REGISTRY_ID, store_number)
    if number_match:
        result["exact_number"] = store_to_dict(number_match)
    fp_match = _fingerprint_conflict(db, config.REGISTRY_ID, data["location_fingerprint"])
    if fp_match:
        result["exact_fingerprint"] = store_to_dict(fp_match)
    if not result["exact_number"] and not result["exact_fingerprint"]:
        result["partial_matches"] = [store_to_dict(x) for x in _partial_candidates(db, data)]
    return result


def _blocked_duplicate(db: Session, employee, data: dict, request, reason: str) -> None:
    audit_service.log(
        db, employee, "blocked_duplicate", table_name="stores",
        store_number=data.get("store_number"), registry_id=config.REGISTRY_ID,
        reason=reason, request=request,
    )


def create_store(db: Session, employee, payload: dict, request: Request | None = None) -> dict:
    ensure(employee, "create_store", db, request)
    data = {key: ("" if payload.get(key) is None else str(payload.get(key))) for key in IDENTITY_FIELDS + MANAGED_FIELDS}
    data["store_number"] = parse_store_number(data.get("store_number"))

    if not str(data.get("address") or "").strip():
        raise HTTPException(status_code=422, detail="العنوان إلزامي")
    if not str(data.get("store_number") or "").strip():
        raise HTTPException(status_code=422, detail="رقم المتجر إلزامي")

    check = duplicate_check(db, data)
    if check["exact_number"]:
        _blocked_duplicate(db, employee, data, request, "محاولة إضافة برقم متجر مكرر")
        db.commit()
        raise HTTPException(status_code=409, detail={
            "code": "duplicate_store_number",
            "message": f"رقم المتجر {data['store_number']} موجود مسبقًا ضمن الأمانة",
            "existing": check["exact_number"],
        })
    if check["exact_fingerprint"]:
        _blocked_duplicate(db, employee, data, request, "محاولة إضافة ببصمة موقع مكررة")
        db.commit()
        raise HTTPException(status_code=409, detail={
            "code": "duplicate_fingerprint",
            "message": "بصمة الموقع العقاري مطابقة لمتجر آخر — لا يمكن الحفظ",
            "existing": check["exact_fingerprint"],
        })
    if check["partial_matches"]:
        if not payload.get("override_reason"):
            raise HTTPException(status_code=409, detail={
                "code": "partial_match",
                "message": "توجد مطابقات جزئية محتملة. راجعها وأدخل سبب عدم التطابق للمتابعة",
                "matches": check["partial_matches"],
            })
        ensure(employee, "override_partial_match", db, request)

    data["registry_id"] = config.REGISTRY_ID
    now = now_str()
    data.update({
        "created_by": employee.id,
        "is_active": 1,
        "created_at": now,
        "updated_at": now,
        "row_version": 1,
    })
    # البصمة والأعمدة المطبّعة تُحسب في الخادم فقط
    data["location_fingerprint"] = compute_fingerprint(data)
    _apply_norms(data)

    store = models.Store(**data)
    db.add(store)
    try:
        db.flush()
    except Exception as exc:  # خط الدفاع الأخير: قيود UNIQUE
        db.rollback()
        raise HTTPException(status_code=409, detail="تعارض في قاعدة البيانات: رقم المتجر أو بصمة الموقع مكررة") from exc

    audit_service.log(
        db, employee, "insert", table_name="stores", store_id=store.id,
        store_number=store.store_number, registry_id=store.registry_id,
        reason=payload.get("override_reason") or None, request=request,
        details={
            "warnings": check["warnings"],
            "name_warnings": check["name_warnings"],
            "override_reason": payload.get("override_reason") or "",
        },
    )
    db.flush()
    return {"store": store_to_dict(store), "warnings": check["warnings"], "name_warnings": check["name_warnings"]}


def update_store(db: Session, employee, store_id: int, payload: dict, request: Request | None = None) -> dict:
    ensure(employee, "update_managed", db, request)
    store = db.query(models.Store).filter(models.Store.id == store_id).first()
    if store is None:
        raise HTTPException(status_code=404, detail="المتجر غير موجود")

    expected = payload.get("expected_row_version")
    if expected is None or int(expected) != store.row_version:
        audit_service.log(
            db, employee, "permission_denied", table_name="stores", store_id=store.id,
            store_number=store.store_number,
            reason="تعديل متعارض: row_version غير مطابق", request=request,
        )
        db.commit()
        raise HTTPException(status_code=409, detail={
            "code": "version_conflict",
            "message": "تم تعديل هذا السجل من موظف آخر أثناء تحريرك. الرجاء تحديث البيانات وإعادة التعديل.",
            "current": store_to_dict(store),
        })

    # كشف محاولة تعديل حقول الهوية (تُرفض دائمًا)
    attempted_identity = [
        field for field in IDENTITY_FIELDS
        if field in payload and str(payload.get(field) or "") != str(getattr(store, field) or "")
    ]
    if attempted_identity:
        audit_service.log(
            db, employee, "blocked_identity_edit", table_name="stores", store_id=store.id,
            store_number=store.store_number, field=", ".join(attempted_identity),
            reason="محاولة تعديل حقل هوية من المسار العام", request=request,
        )
        db.commit()
        raise HTTPException(status_code=403, detail="يمنع تعديل حقول الهوية إلا عبر مسار تصحيح معتمد")

    changes = []
    values: dict = {}
    for field in MANAGED_FIELDS:
        if field not in payload or payload[field] is None:
            continue
        new_value = str(payload[field])
        old_value = str(getattr(store, field) or "")
        if new_value != old_value:
            changes.append((field, old_value, new_value))
            values[field] = new_value

    if not changes:
        return {"store": store_to_dict(store), "changes": [], "message": "لا توجد تغييرات"}

    values["row_version"] = store.row_version + 1
    values["updated_at"] = now_str()
    result = (
        db.query(models.Store)
        .filter(models.Store.id == store.id, models.Store.row_version == expected)
        .update(values, synchronize_session=False)
    )
    if result == 0:
        db.rollback()
        raise HTTPException(status_code=409, detail={
            "code": "version_conflict",
            "message": "تم تعديل هذا السجل من موظف آخر أثناء تحريرك. الرجاء تحديث البيانات وإعادة التعديل.",
        })
    db.flush()
    db.refresh(store)

    for field, old_value, new_value in changes:
        audit_service.log(
            db, employee, "update", table_name="stores", store_id=store.id,
            store_number=store.store_number, registry_id=store.registry_id,
            field=field, old_value=old_value, new_value=new_value,
            reason=payload.get("reason") or None, request=request,
        )
    db.flush()
    return {
        "store": store_to_dict(store),
        "changes": [{"field": f, "old": o, "new": n} for f, o, n in changes],
    }


def deactivate_store(db: Session, employee, store_id: int, reason: str, request: Request | None = None) -> dict:
    ensure(employee, "deactivate_store", db, request)
    store = db.query(models.Store).filter(models.Store.id == store_id).first()
    if store is None:
        raise HTTPException(status_code=404, detail="المتجر غير موجود")
    if not store.is_active:
        raise HTTPException(status_code=400, detail="السجل مبطل مسبقًا")
    if not reason or len(reason.strip()) < 3:
        raise HTTPException(status_code=422, detail="سبب الإبطال إلزامي")

    store.is_active = 0
    store.deactivated_reason = reason
    store.deactivated_by = employee.id
    store.deactivated_at = now_str()
    store.updated_at = now_str()
    store.row_version += 1
    db.flush()
    audit_service.log(
        db, employee, "deactivate", table_name="stores", store_id=store.id,
        store_number=store.store_number, registry_id=store.registry_id,
        field="is_active", old_value="1", new_value="0", reason=reason, request=request,
    )
    db.flush()
    return {"store": store_to_dict(store)}


def get_store(db: Session, employee, store_id: int, request: Request | None = None, log_view: bool = True) -> dict:
    ensure(employee, "view_store", db, request)
    store = db.query(models.Store).filter(models.Store.id == store_id).first()
    if store is None:
        raise HTTPException(status_code=404, detail="المتجر غير موجود")
    if log_view:
        audit_service.log_access(
            db, employee, "view_store", target_type="store", target_id=store.id,
            store_number=store.store_number, registry_id=store.registry_id, request=request,
        )
        db.commit()
    data = store_to_dict(store)
    creator = db.query(models.Employee).filter(models.Employee.id == store.created_by).first()
    data["created_by_name"] = creator.full_name if creator else str(store.created_by)
    if store.deactivated_by:
        deactivator = db.query(models.Employee).filter(models.Employee.id == store.deactivated_by).first()
        data["deactivated_by_name"] = deactivator.full_name if deactivator else str(store.deactivated_by)
    else:
        data["deactivated_by_name"] = ""
    return data


def _fuzzy_match(term: str, text: str, cutoff: float = 0.76) -> bool:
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


def _fuzzy_ids(db: Session, base_stmt, terms: list[str]) -> list[int]:
    """بحث تقريبي احتياطي عند عدم وجود نتائج حرفية."""
    rows = base_stmt.with_entities(
        models.Store.id, models.Store.owner, models.Store.investors,
        models.Store.address, models.Store.notes, models.Store.owner_id_date,
        models.Store.investors_id_date,
    ).limit(6000).all()
    matched = []
    for row in rows:
        haystack = " ".join(filter(None, [row.owner, row.investors, row.address, row.notes, row.owner_id_date, row.investors_id_date]))
        norm_haystack = normalize_arabic(haystack)
        if any(_fuzzy_match(term, norm_haystack) for term in terms):
            matched.append(row.id)
    return matched


def _filtered_statement(db: Session, filters: dict, include_text: bool = True):
    stmt = db.query(models.Store)
    status = filters.get("status") or "active"
    if status == "active":
        stmt = stmt.filter(models.Store.is_active == 1)
    elif status == "inactive":
        stmt = stmt.filter(models.Store.is_active == 0)
    if filters.get("store_number"):
        from ..utils.arabic_normalization import normalize_number
        raw = normalize_number(str(filters["store_number"])).strip()
        if re.fullmatch(r"\d+", raw):
            stmt = stmt.filter(models.Store.store_number == int(raw))
        else:
            stmt = stmt.filter(func.cast(models.Store.store_number, str).like(_like(raw)))
    if filters.get("store_type"):
        stmt = stmt.filter(models.Store.store_type.like(_like(str(filters["store_type"]))))
    if filters.get("real_estate_area"):
        stmt = stmt.filter(models.Store.real_estate_area.like(_like(str(filters["real_estate_area"]))))
    if filters.get("governorate"):
        stmt = stmt.filter(models.Store.governorate.like(_like(str(filters["governorate"]))))
    if filters.get("date_from"):
        stmt = stmt.filter(models.Store.created_at >= filters["date_from"])
    if filters.get("date_to"):
        end = filters["date_to"] + " 23:59:59" if len(filters["date_to"]) == 10 else filters["date_to"]
        stmt = stmt.filter(models.Store.created_at <= end)

    flags = [f.strip() for f in str(filters.get("flags") or "").split(",") if f.strip()]
    if "none" in flags:
        stmt = stmt.filter(
            models.Store.insurance_norm == "",
            models.Store.benefit_norm == "",
            models.Store.seizure_norm == "",
            models.Store.lawsuit_indicators_norm == "",
            models.Store.other_flags_norm == "",
        )
    elif flags:
        conds = []
        for flag in flags:
            if flag in FLAG_COLUMNS:
                conds.append(getattr(models.Store, FLAG_COLUMNS[flag]) != "")
        if conds:
            stmt = stmt.filter(or_(*conds))

    if include_text:
        pairs = (
            ("owner", models.Store.owner_norm),
            ("investors", models.Store.investors_norm),
            ("address", models.Store.address_norm),
            ("commercial_register_number", models.Store.commercial_register_number_norm),
            ("notes", models.Store.notes_norm),
        )
        for key, column in pairs:
            if filters.get(key):
                stmt = stmt.filter(column.like(_like(normalize_arabic(str(filters[key])))))
    return stmt


def search_stores(db: Session, employee, filters: dict, request: Request | None = None) -> dict:
    ensure(employee, "search_stores", db, request)
    page = max(1, int(filters.get("page") or 1))
    page_size = min(config.MAX_PAGE_SIZE, max(1, int(filters.get("page_size") or config.DEFAULT_PAGE_SIZE)))
    sort_by = filters.get("sort_by") or "store_number"
    sort_dir = "desc" if str(filters.get("sort_dir") or "asc").lower() == "desc" else "asc"
    sort_col = SORT_COLUMNS.get(sort_by, models.Store.store_number)

    stmt = _filtered_statement(db, filters, include_text=True)
    total = stmt.count()
    fuzzy_used = False
    terms = [normalize_arabic(str(filters[k])) for k in ("owner", "investors", "address", "notes", "commercial_register_number") if filters.get(k)]
    if total == 0 and any(len(t) >= 3 for t in terms):
        ids = _fuzzy_ids(db, _filtered_statement(db, filters, include_text=False), [t for t in terms if len(t) >= 3])
        if ids:
            stmt = _filtered_statement(db, filters, include_text=False).filter(models.Store.id.in_(ids))
            total = stmt.count()
            fuzzy_used = True

    order = sort_col.desc() if sort_dir == "desc" else sort_col.asc()
    items = stmt.order_by(order, models.Store.id.asc()).offset((page - 1) * page_size).limit(page_size).all()

    if config.LOG_SEARCH:
        audit_service.log_access(
            db, employee, "search_stores", target_type="store",
            registry_id=config.REGISTRY_ID, request=request,
            query={k: v for k, v in filters.items() if v not in (None, "", [], {})},
        )
        db.commit()

    return {
        "items": [store_to_dict(x) for x in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": max(1, math.ceil(total / page_size)) if total else 1,
        "fuzzy_used": fuzzy_used,
    }


def list_for_export(db: Session, employee, filters: dict) -> list[models.Store]:
    """نفس فلاتر البحث دون ترقيم — للتصدير."""
    ensure(employee, "export_search", db, None)
    stmt = _filtered_statement(db, filters, include_text=True)
    sort_col = SORT_COLUMNS.get(filters.get("sort_by") or "store_number", models.Store.store_number)
    return stmt.order_by(sort_col.asc(), models.Store.id.asc()).limit(config.MAX_EXPORT_ROWS).all()
