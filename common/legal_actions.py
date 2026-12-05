"""الإجراءات القانونية للمتجر: تأمين، حجز، إشارات دعوى.

تُخزَّن كسجلات مستقلة، ويُعاد توليد ملخص نصي في أعمدة المتجر القديمة
(التأمين/الحجز/إشارات الدعوى) للحفاظ على توافق التصدير والطباعة.
"""
from __future__ import annotations

from .audit import log
from .errors import ServiceError
from .permissions import ensure
from .security import now_str

CATEGORIES = {
    "insurance": "التأمين",
    "seizure": "الحجز",
    "lawsuit": "إشارات الدعوى",
}

CATEGORY_COLUMNS = {
    "insurance": "insurance",
    "seizure": "seizure",
    "lawsuit": "lawsuit_indicators",
}


def _public(row: dict) -> dict:
    data = dict(row)
    data["category_label"] = CATEGORIES.get(data.get("category"), data.get("category"))
    return data


def list_actions(svc, store_id: int) -> list[dict]:
    ensure(svc, "view_store")
    rows = svc.db.query(
        """SELECT * FROM store_legal_actions WHERE store_id = ?
           ORDER BY CASE category WHEN 'insurance' THEN 0 WHEN 'seizure' THEN 1 ELSE 2 END,
                    action_date DESC, id DESC""",
        (store_id,),
    )
    return [_public(row) for row in rows]


def _compose_lines(rows: list[dict]) -> dict[str, str]:
    lines: dict[str, list[str]] = {"insurance": [], "seizure": [], "lawsuit": []}
    for row in rows:
        category = row["category"]
        date = row["action_date"] or ""
        action = row["action_type"] or "وضع"
        parts = []
        if date:
            parts.append(f"بتاريخ {date}")
        if category == "insurance":
            parts.append(f"تم {action} إشارة تأمين من الدرجة الأولى")
            if row["beneficiary"]:
                parts.append(f"لصالح {row['beneficiary']}")
            if row["book_number"]:
                parts.append(f"بموجب الكتاب رقم {row['book_number']}")
            if row["book_date"]:
                parts.append(f"تاريخ {row['book_date']}")
            if row["amount"]:
                parts.append(f"بمبلغ {row['amount']}")
        elif category == "seizure":
            parts.append(f"تم {action} إشارة حجز")
            if row["basis_number"]:
                parts.append(f"رقم أساس {row['basis_number']}")
            if row["basis_year"]:
                parts.append(f"لعام {row['basis_year']}")
            if row["authority"]:
                parts.append(f"لدى {row['authority']}")
        else:
            parts.append(f"تم {action} إشارة دعوى")
            if row["basis_number"]:
                parts.append(f"رقم أساس {row['basis_number']}")
            if row["basis_year"]:
                parts.append(f"لعام {row['basis_year']}")
            if row["authority"]:
                parts.append(f"الصادرة عن {row['authority']}")
            if row["beneficiary"]:
                parts.append(f"لصالح {row['beneficiary']}")
        if row["notes"]:
            parts.append(f"({row['notes']})")
        lines[category].append(" ".join(parts))
    return {key: " | ".join(value) for key, value in lines.items()}


def refresh_summaries(svc, store_id: int) -> None:
    rows = svc.db.query("SELECT * FROM store_legal_actions WHERE store_id = ?", (store_id,))
    summaries = _compose_lines(rows)
    with svc.db.write() as conn:
        conn.execute(
            """UPDATE stores SET insurance = ?, seizure = ?, lawsuit_indicators = ?,
               updated_at = ?, row_version = row_version + 1 WHERE id = ?""",
            (
                summaries["insurance"],
                summaries["seizure"],
                summaries["lawsuit"],
                now_str(),
                store_id,
            ),
        )
        log(conn, svc.employee, "update", table_name="stores", store_id=store_id,
            reason="تحديث ملخص الإجراءات القانونية",
            machine=svc.machine_name, app=svc.app_name,
            details={"insurance": summaries["insurance"], "seizure": summaries["seizure"],
                     "lawsuit": summaries["lawsuit"]})


def add_action(svc, store_id: int, payload: dict) -> dict:
    ensure(svc, "manage_legal_actions")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")
    category = (payload.get("category") or "").strip()
    if category not in CATEGORIES:
        raise ServiceError(422, "نوع الإجراء غير صالح")
    action_type = (payload.get("action_type") or "وضع").strip() or "وضع"
    action_date = (payload.get("action_date") or "").strip()
    basis_number = (payload.get("basis_number") or "").strip()
    basis_year = (payload.get("basis_year") or "").strip()
    authority = (payload.get("authority") or "").strip()
    beneficiary = (payload.get("beneficiary") or "").strip()
    book_number = (payload.get("book_number") or "").strip()
    book_date = (payload.get("book_date") or "").strip()
    amount = (payload.get("amount") or "").strip()
    notes = (payload.get("notes") or "").strip()

    if not any([action_date, basis_number, basis_year, authority, beneficiary,
                book_number, book_date, amount, notes]):
        raise ServiceError(422, "أدخل بيانات الإجراء (تاريخ أو رقم أساس أو جهة على الأقل)")

    with svc.db.write() as conn:
        cursor = conn.execute(
            """INSERT INTO store_legal_actions
               (store_id, category, action_type, action_date, basis_number, basis_year,
                authority, beneficiary, book_number, book_date, amount, notes,
                created_by, created_by_name, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))""",
            (store_id, category, action_type, action_date, basis_number, basis_year,
             authority, beneficiary, book_number, book_date, amount, notes,
             svc.employee["id"], svc.employee["full_name"]),
        )
        action_id = cursor.lastrowid
        log(conn, svc.employee, "insert", table_name="store_legal_actions",
            store_id=store_id, store_number=store["store_number"],
            reason=f"إضافة إجراء {CATEGORIES[category]}: {action_type}",
            machine=svc.machine_name, app=svc.app_name,
            details={"action_id": action_id, "category": category})
    refresh_summaries(svc, store_id)
    return _public(svc.db.one("SELECT * FROM store_legal_actions WHERE id = ?", (action_id,)))


def delete_action(svc, action_id: int) -> dict:
    ensure(svc, "delete_legal_actions")
    row = svc.db.one("SELECT * FROM store_legal_actions WHERE id = ?", (action_id,))
    if row is None:
        raise ServiceError(404, "الإجراء غير موجود")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (row["store_id"],))
    with svc.db.write() as conn:
        conn.execute("DELETE FROM store_legal_actions WHERE id = ?", (action_id,))
        log(conn, svc.employee, "deactivate", table_name="store_legal_actions",
            store_id=row["store_id"], store_number=store["store_number"] if store else None,
            reason=f"حذف إجراء {CATEGORIES.get(row['category'], row['category'])}",
            machine=svc.machine_name, app=svc.app_name, details={"action_id": action_id})
    refresh_summaries(svc, row["store_id"])
    return _public(row)
