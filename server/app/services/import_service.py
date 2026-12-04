"""استيراد XLSX على دفعات 500 سجلًا مع تقرير أخطاء ومراجعة."""
from __future__ import annotations

import math
import re
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from .. import config, models
from ..utils.arabic_normalization import normalize_arabic
from ..utils.fingerprints import compute_fingerprint, fingerprint_is_partial_match
from ..utils.validators import parse_store_number
from ..database import write_session
from . import audit_service
from .stores_service import MANAGED_FIELDS, NORMALIZED_FIELDS

TEMPLATE_COLUMNS = [
    ("store_number", "رقم المتجر"),
    ("address", "العنوان"),
    ("real_estate_area", "المنطقة العقارية"),
    ("minutes_number", "المحضر"),
    ("subdivision_number", "المقسم"),
    ("plot", "القطعة"),
    ("shop_number", "الحانوت"),
    ("doors", "الأبواب"),
    ("building", "البناء"),
    ("neighborhood", "الحي"),
    ("street", "الشارع"),
    ("owner", "صاحب المتجر"),
    ("owner_id_date", "ثبوتية المالك"),
    ("investors", "المستثمر"),
    ("investors_id_date", "ثبوتية المستثمر"),
    ("commercial_register_number", "رقم السجل التجاري"),
    ("commercial_register_date", "تاريخ السجل التجاري"),
    ("insurance", "التأمين"),
    ("benefit", "الانتفاع"),
    ("seizure", "الحجز"),
    ("other_flags", "أخرى"),
    ("lawsuit_indicators", "إشارات الدعوى"),
    ("folder", "مجلد"),
    ("store_type", "نوع المتجر"),
    ("store_date", "تاريخه"),
    ("store_elements", "عناصر المتجر"),
    ("store_branches", "فروع المتجر"),
    ("managers_and_authorized", "المديرون والمفوضون"),
    ("notes", "الملاحظات"),
    ("governorate", "المحافظة"),
]

ALIASES = {
    "store_number": ["store_number", "store number", "رقم المتجر", "رقم المتجر ", "store_no", "shopno"],
    "address": ["address", "العنوان", "عنوان المتجر"],
    "real_estate_area": ["real_estate_area", "real estate area", "المنطقة العقارية", "المنطقة"],
    "minutes_number": ["minutes_number", "minutes", "المحضر", "رقم المحضر"],
    "subdivision_number": ["subdivision_number", "subdivision", "المقسم", "رقم المقسم"],
    "plot": ["plot", "القطعة", "رقم القطعة"],
    "shop_number": ["shop_number", "shop no", "الحانوت", "رقم الحانوت"],
    "doors": ["doors", "الأبواب"],
    "building": ["building", "البناء"],
    "neighborhood": ["neighborhood", "الحي"],
    "street": ["street", "الشارع"],
    "owner": ["owner", "صاحب المتجر", "المالك"],
    "owner_id_date": ["owner_id_date", "ثبوتية المالك", "ثبوتية المالك وتاريخها"],
    "investors": ["investors", "المستثمر", "المستثمرون", "مستثمر المتجر"],
    "investors_id_date": ["investors_id_date", "ثبوتية المستثمر", "ثبوتية المستثمر وتاريخها"],
    "commercial_register_number": ["commercial_register_number", "commercial register number", "رقم السجل التجاري", "السجل التجاري"],
    "commercial_register_date": ["commercial_register_date", "commercial register date", "تاريخ السجل التجاري"],
    "insurance": ["insurance", "التأمين"],
    "benefit": ["benefit", "الانتفاع"],
    "seizure": ["seizure", "الحجز"],
    "other_flags": ["other_flags", "other flags", "أخرى", "اشارات اخرى"],
    "lawsuit_indicators": ["lawsuit_indicators", "lawsuit indicators", "إشارات الدعوى", "اشارات الدعوى"],
    "folder": ["folder", "مجلد", "المجلد"],
    "store_type": ["store_type", "store type", "نوع المتجر"],
    "store_date": ["store_date", "store date", "تاريخه", "تاريخ المتجر"],
    "store_elements": ["store_elements", "store elements", "عناصر المتجر"],
    "store_branches": ["store_branches", "store branches", "فروع المتجر"],
    "managers_and_authorized": ["managers_and_authorized", "managers and authorized", "المديرون والمفوضون", "المديرون والمفوضون بالتوقيع"],
    "notes": ["notes", "الملاحظات", "ملاحظات"],
    "governorate": ["governorate", "المحافظة"],
}

CANONICAL_FIELDS = [c for c, _ in TEMPLATE_COLUMNS]

_HEADER_INDEX = {}
for _field, _aliases in ALIASES.items():
    for _alias in _aliases:
        _HEADER_INDEX[normalize_arabic(_alias)] = _field


def _cell_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _map_headers(headers: list[str]) -> tuple[dict[int, str], list[str]]:
    mapping: dict[int, str] = {}
    warnings: list[str] = []
    for idx, header in enumerate(headers):
        key = normalize_arabic(header)
        field = _HEADER_INDEX.get(key)
        if field:
            mapping[idx] = field
        elif header:
            warnings.append(f"عمود غير معروف تم تجاهله: {header}")
    return mapping, warnings


def _row_dict(row, mapping: dict[int, str]) -> dict:
    data = {field: "" for field in CANONICAL_FIELDS}
    for idx, field in mapping.items():
        if idx < len(row):
            data[field] = _cell_str(row[idx].value if hasattr(row[idx], "value") else row[idx])
    return data


def create_template(path: str | Path) -> str:
    wb = Workbook()
    ws = wb.active
    ws.title = "البيانات"
    ws.sheet_view.rightToLeft = True
    ws.append([label for _, label in TEMPLATE_COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    example = {
        "store_number": "1007",
        "address": "حلب - الحمدانية - شارع تشرين - بناء النور - طابق أرضي",
        "real_estate_area": "الحمدانية",
        "minutes_number": "4521",
        "subdivision_number": "12",
        "plot": "117",
        "shop_number": "3",
        "doors": "2",
        "building": "النور",
        "neighborhood": "الحمدانية",
        "street": "تشرين",
        "owner": "محمد أحمد الخالد",
        "owner_id_date": "ب.ق 4521 لعام 2019",
        "investors": "شركة الفورن للتجارة",
        "investors_id_date": "سجل تجاري 12345 لعام 2020",
        "commercial_register_number": "12345",
        "commercial_register_date": "2020-03-01",
        "insurance": "",
        "benefit": "",
        "seizure": "حجز تنفيذي — الأساس 123 لعام 2026 — محكمة حلب",
        "other_flags": "",
        "lawsuit_indicators": "دعوى مطالبة مالية",
        "folder": "مجلد 12",
        "store_type": "متجر نهائي",
        "store_date": "2019-05-10",
        "store_elements": "بضاعة كاملة",
        "store_branches": "بدون",
        "managers_and_authorized": "المدير: سامر الحسن",
        "notes": "بيانات تجريبية",
        "governorate": "حلب",
    }
    ws.append([example.get(field, "") for field, _ in TEMPLATE_COLUMNS])
    for idx, field in enumerate(CANONICAL_FIELDS, start=1):
        width = max(14, min(42, len(TEMPLATE_COLUMNS[idx - 1][1]) + 12))
        ws.column_dimensions[get_column_letter(idx)].width = width
    ws.freeze_panes = "A2"

    info = wb.create_sheet("تعليمات")
    info.sheet_view.rightToLeft = True
    info["A1"] = "تعليمات الاستيراد"
    info["A1"].font = Font(bold=True, size=14)
    instructions = [
        "1. لا تغيّر أسماء الأعمدة في الصف الأول.",
        "2. الصف الثاني مثال توضيحي — احذفه قبل الاستيراد.",
        "3. رقم المتجر إلزامي ويجب أن يكون عددًا صحيحًا موجبًا وفريدًا.",
        "4. العنوان إلزامي ويُحفظ كما هو حرفيًا.",
        "5. الاستيراد يتم على دفعات 500 سجلًا.",
        "6. السجلات المرفوضة لا تُدرج وتظهر في تقرير الأخطاء.",
        "7. التطابق الجزئي يُدرج في تقرير المراجعة ولا يُدرج تلقائيًا.",
    ]
    for i, line in enumerate(instructions, start=2):
        info.cell(row=i, column=1, value=line)
    info.column_dimensions["A"].width = 90

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return str(path)


def _load_existing(db: Session):
    rows = db.query(
        models.Store.store_number,
        models.Store.location_fingerprint,
        models.Store.real_estate_area,
        models.Store.minutes_number,
        models.Store.address,
        models.Store.plot,
        models.Store.shop_number,
        models.Store.owner_norm,
        models.Store.investors_norm,
    ).all()
    by_number = {int(r.store_number): True for r in rows}
    by_fp = {r.location_fingerprint: True for r in rows if r.location_fingerprint}
    partial_index: dict[tuple[str, str], list] = {}
    for r in rows:
        key = (normalize_arabic(r.real_estate_area), normalize_arabic(r.minutes_number))
        if key[0] or key[1]:
            partial_index.setdefault(key, []).append(r)
    owners = {r.owner_norm for r in rows if r.owner_norm}
    investors = {r.investors_norm for r in rows if r.investors_norm}
    return by_number, by_fp, partial_index, owners, investors


def import_workbook(
    path: str | Path,
    employee_id: int,
    employee_name: str,
    request=None,
    batch_size: int = config.IMPORT_BATCH_SIZE,
) -> dict:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"ملف الاستيراد غير موجود: {path}")
    if path.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ValueError("الملف يجب أن يكون بصيغة XLSX")

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=False)
    try:
        header_cells = next(rows_iter)
    except StopIteration:
        raise ValueError("الملف فارغ")
    headers = [_cell_str(c.value) for c in header_cells]
    mapping, header_warnings = _map_headers(headers)
    if "store_number" not in mapping.values() or "address" not in mapping.values():
        raise ValueError("الملف يجب أن يحتوي على عمودَي رقم المتجر والعنوان")

    employee = SimpleNamespace(id=employee_id, full_name=employee_name)
    all_rows = [(idx + 2, _row_dict(row, mapping)) for idx, row in enumerate(rows_iter)]
    all_rows = [(num, data) for num, data in all_rows if any(str(v).strip() for v in data.values())]

    total = len(all_rows)
    inserted = rejected = review = 0
    errors: list[dict] = []
    review_rows: list[dict] = []
    warnings: list[str] = list(header_warnings)
    seen_numbers: set[int] = set()
    seen_fingerprints: set[str] = set()
    file_partial_index: dict[tuple[str, str], list] = {}

    # تحميل البيانات الموجودة مرة واحدة
    with write_session() as db:
        by_number, by_fp, partial_index, owners, investors = _load_existing(db)

    batches = math.ceil(total / batch_size) if total else 0
    for batch_index in range(batches):
        chunk = all_rows[batch_index * batch_size:(batch_index + 1) * batch_size]
        to_insert: list[dict] = []
        for row_number, data in chunk:
            data = dict(data)
            try:
                data["store_number"] = parse_store_number(data.get("store_number"))
            except Exception:
                rejected += 1
                errors.append({"row": row_number, "store_number": data.get("store_number", ""), "reason": "رقم المتجر غير صالح أو فارغ"})
                continue

            if not str(data.get("address") or "").strip():
                rejected += 1
                errors.append({"row": row_number, "store_number": data["store_number"], "reason": "العنوان إلزامي"})
                continue

            for field in MANAGED_FIELDS:
                data[field] = _cell_str(data.get(field))
            data["address"] = _cell_str(data.get("address"))
            data["registry_id"] = config.REGISTRY_ID
            data["location_fingerprint"] = compute_fingerprint(data)
            for source, target in NORMALIZED_FIELDS.items():
                data[target] = normalize_arabic(data.get(source) or "")
            if not str(data.get("store_type") or "").strip():
                data["store_type"] = "يحتاج تدقيق"
                warnings.append(f"الصف {row_number}: نوع المتجر فارغ — عُيّن إلى «يحتاج تدقيق»")

            number = data["store_number"]
            fingerprint = data["location_fingerprint"]
            if number in seen_numbers or number in by_number:
                rejected += 1
                errors.append({"row": row_number, "store_number": number, "reason": "رقم المتجر مكرر (ضمن الملف أو قاعدة البيانات)"})
                continue
            if fingerprint and (fingerprint in seen_fingerprints or fingerprint in by_fp):
                rejected += 1
                errors.append({"row": row_number, "store_number": number, "reason": "بصمة الموقع مكررة"})
                continue

            candidates = partial_index.get((normalize_arabic(data.get("real_estate_area")), normalize_arabic(data.get("minutes_number"))), [])
            partial = any(fingerprint_is_partial_match(data, {
                "real_estate_area": c.real_estate_area, "minutes_number": c.minutes_number,
                "address": c.address, "plot": c.plot, "shop_number": c.shop_number,
                "neighborhood": c.neighborhood,
            }) for c in candidates)
            if not partial:
                file_candidates = file_partial_index.get((normalize_arabic(data.get("real_estate_area")), normalize_arabic(data.get("minutes_number"))), [])
                partial = any(fingerprint_is_partial_match(data, c) for c in file_candidates)
            if partial:
                review += 1
                review_rows.append({"row": row_number, "store_number": number, "reason": "تطابق جزئي مع سجل موجود — يحتاج مراجعة يدوية"})
                continue

            if normalize_arabic(data.get("owner")) in owners:
                warnings.append(f"الصف {row_number}: تشابه في اسم صاحب المتجر مع سجل موجود")
            if normalize_arabic(data.get("investors")) in investors:
                warnings.append(f"الصف {row_number}: تشابه في اسم المستثمر مع سجل موجود")

            seen_numbers.add(number)
            if fingerprint:
                seen_fingerprints.add(fingerprint)
            file_partial_index.setdefault(
                (normalize_arabic(data.get("real_estate_area")), normalize_arabic(data.get("minutes_number"))), []
            ).append(data)
            to_insert.append((row_number, data))

        if to_insert:
            from ..utils.security import now_str
            now = now_str()
            with write_session() as db:
                for row_number, data in to_insert:
                    store = models.Store(
                        **{k: data.get(k, "") for k in CANONICAL_FIELDS},
                        registry_id=config.REGISTRY_ID,
                        location_fingerprint=data["location_fingerprint"],
                        **{target: data[target] for target in NORMALIZED_FIELDS.values()},
                        created_by=employee_id,
                        is_active=1,
                        created_at=now,
                        updated_at=now,
                        row_version=1,
                    )
                    db.add(store)
                db.flush()
                audit_service.log(
                    db, employee, "import_batch", table_name="stores",
                    registry_id=config.REGISTRY_ID, request=request,
                    details={"file": path.name, "batch": batch_index + 1, "inserted": len(to_insert)},
                )
                db.flush()
            inserted += len(to_insert)

    # تقرير الأخطاء والمراجعة
    config.IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = config.IMPORT_DIR / f"import_report_{stamp}.xlsx"
    _write_report(report_path, path.name, total, inserted, rejected, review, errors, review_rows, warnings)

    with write_session() as db:
        job = models.ImportJob(
            file_name=path.name,
            employee_id=employee_id,
            employee_name=employee_name,
            total_rows=total,
            inserted=inserted,
            rejected=rejected,
            review=review,
            report_path=str(report_path),
            created_at=now_str(),
        )
        db.add(job)
        db.flush()
        audit_service.log(
            db, employee, "import", table_name="stores", registry_id=config.REGISTRY_ID,
            reason=f"استيراد الملف {path.name}", request=request,
            details={
                "file": path.name,
                "total": total,
                "inserted": inserted,
                "rejected": rejected,
                "review": review,
                "batches": batches,
                "report": str(report_path),
            },
        )
        db.flush()

    return {
        "file_name": path.name,
        "total_rows": total,
        "inserted": inserted,
        "rejected": rejected,
        "review": review,
        "batches": batches,
        "errors": [f"صف {e['row']} ({e['store_number']}): {e['reason']}" for e in errors[:200]],
        "review_items": [f"صف {e['row']} ({e['store_number']}): {e['reason']}" for e in review_rows[:200]],
        "report_path": str(report_path),
    }


def _write_report(path, source_name, total, inserted, rejected, review, errors, review_rows, warnings) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "الملخص"
    ws.sheet_view.rightToLeft = True
    ws.append(["ملف الاستيراد", source_name])
    ws.append(["إجمالي السجلات", total])
    ws.append(["المدرجة", inserted])
    ws.append(["المرفوضة", rejected])
    ws.append(["تحتاج مراجعة", review])
    ws.append([])
    ws.append(["ملاحظات"])
    for line in warnings:
        ws.append([line])
    for row in ws.iter_rows():
        for cell in row:
            cell.alignment = Alignment(horizontal="right")

    err = wb.create_sheet("الأخطاء")
    err.sheet_view.rightToLeft = True
    err.append(["رقم الصف", "رقم المتجر", "السبب"])
    for item in errors:
        err.append([item["row"], item["store_number"], item["reason"]])

    rev = wb.create_sheet("المراجعة")
    rev.sheet_view.rightToLeft = True
    rev.append(["رقم الصف", "رقم المتجر", "السبب"])
    for item in review_rows:
        rev.append([item["row"], item["store_number"], item["reason"]])

    for sheet in wb.worksheets:
        for cell in sheet[1]:
            cell.font = Font(bold=True)
    wb.save(path)
