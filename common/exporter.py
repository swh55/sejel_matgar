"""تصدير نتائج البحث وسجل التغييرات إلى Excel/CSV."""
from __future__ import annotations

import csv
import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

STORE_EXPORT_COLUMNS = [
    ("store_number", "رقم المتجر"),
    ("address", "العنوان"),
    ("real_estate_area", "المنطقة العقارية"),
    ("minutes_number", "رقم المحضر"),
    ("subdivision_number", "رقم المقسم"),
    ("plot", "القطعة"),
    ("shop_number", "رقم الحانوت"),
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
    ("is_active", "الحالة"),
    ("created_at", "تاريخ الإضافة"),
    ("updated_at", "آخر تحديث"),
]

AUDIT_EXPORT_COLUMNS = [
    ("occurred_at", "الوقت"),
    ("employee_name", "الموظف"),
    ("action", "العملية"),
    ("store_number", "رقم المتجر"),
    ("field", "الحقل"),
    ("old_value", "القيمة قبل"),
    ("new_value", "القيمة بعد"),
    ("reason", "السبب"),
    ("machine_name", "الجهاز"),
    ("app_name", "التطبيق"),
]


def _style_sheet(ws) -> None:
    ws.sheet_view.rightToLeft = True
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.freeze_panes = "A2"
    for idx, cell in enumerate(ws[1], start=1):
        ws.column_dimensions[get_column_letter(idx)].width = max(12, min(45, len(str(cell.value or "")) + 14))


def build_stores_workbook(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "المتاجر"
    ws.append([label for _, label in STORE_EXPORT_COLUMNS])
    _style_sheet(ws)
    for row in rows:
        ws.append([
            ("نشط" if row.get("is_active") else "مبطل") if field == "is_active"
            else str(row.get(field, "") or "")
            for field, _ in STORE_EXPORT_COLUMNS
        ])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_stores_csv(rows: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in STORE_EXPORT_COLUMNS])
    for row in rows:
        writer.writerow([
            ("نشط" if row.get("is_active") else "مبطل") if field == "is_active"
            else str(row.get(field, "") or "")
            for field, _ in STORE_EXPORT_COLUMNS
        ])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def build_audit_workbook(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "سجل التغييرات"
    ws.append([label for _, label in AUDIT_EXPORT_COLUMNS])
    _style_sheet(ws)
    for row in rows:
        ws.append([str(row.get(field, "") or "") for field, _ in AUDIT_EXPORT_COLUMNS])
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def build_audit_csv(rows: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([label for _, label in AUDIT_EXPORT_COLUMNS])
    for row in rows:
        writer.writerow([row.get(field, "") or "" for field, _ in AUDIT_EXPORT_COLUMNS])
    return ("\ufeff" + buffer.getvalue()).encode("utf-8")


def export_filename(prefix: str, extension: str) -> str:
    return f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{extension}"
