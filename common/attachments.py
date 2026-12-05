"""مرفقات السجلات: رفع، تنزيل، حذف — تُحفظ داخل attachments/رقم_المتجر."""
from __future__ import annotations

import uuid
from pathlib import Path

from werkzeug.utils import secure_filename

from .audit import log
from .errors import ServiceError
from .permissions import ensure

ALLOWED_EXTENSIONS = {
    "pdf", "jpg", "jpeg", "png", "webp", "gif",
    "doc", "docx", "xls", "xlsx", "txt", "csv",
}
MAX_SIZE = 15 * 1024 * 1024

# بصمات الملفات الثنائية — التحقق من المحتوى لا الاسم فقط
MAGIC_SIGNATURES: dict[str, tuple[bytes, ...]] = {
    "pdf": (b"%PDF",),
    "jpg": (b"\xff\xd8\xff",),
    "jpeg": (b"\xff\xd8\xff",),
    "png": (b"\x89PNG\r\n\x1a\n",),
    "gif": (b"GIF87a", b"GIF89a"),
    "webp": (b"RIFF",),
    "docx": (b"PK\x03\x04",),
    "xlsx": (b"PK\x03\x04",),
    "doc": (b"\xd0\xcf\x11\xe0",),
    "xls": (b"\xd0\xcf\x11\xe0",),
}
WEBP_MARKER = b"WEBP"


def attachments_root(db_path) -> Path:
    return Path(db_path).parent / "attachments"


def store_dir(db_path, store_number) -> Path:
    folder = attachments_root(db_path) / str(store_number)
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _public(row: dict) -> dict:
    return {
        "id": row["id"],
        "store_id": row["store_id"],
        "original_name": row["original_name"],
        "file_size": row["file_size"],
        "mime_type": row["mime_type"],
        "uploaded_by_name": row["uploaded_by_name"],
        "created_at": row["created_at"],
        "extension": Path(row["original_name"]).suffix.lower().lstrip("."),
    }


def list_attachments(svc, store_id: int) -> list[dict]:
    ensure(svc, "view_store")
    rows = svc.db.query(
        "SELECT * FROM store_attachments WHERE store_id = ? ORDER BY id DESC",
        (store_id,),
    )
    return [_public(row) for row in rows]


def _check_file(file) -> None:
    if file is None or not file.filename:
        raise ServiceError(422, "اختر ملفًا للمرفق")
    extension = Path(file.filename).suffix.lower().lstrip(".")
    if extension not in ALLOWED_EXTENSIONS:
        raise ServiceError(422, "نوع الملف غير مسموح. المسموح: PDF، صور، Word، Excel، نص.")
    file.stream.seek(0, 2)
    size = file.stream.tell()
    file.stream.seek(0)
    if size <= 0:
        raise ServiceError(422, "الملف فارغ")
    if size > MAX_SIZE:
        raise ServiceError(413, "حجم الملف يتجاوز 15 ميجابايت")
    # فحص بصمة المحتوى: الامتداد يجب أن يطابق بداية الملف الفعلية
    head = file.stream.read(16)
    file.stream.seek(0)
    signatures = MAGIC_SIGNATURES.get(extension)
    if signatures and head:
        matched = any(head.startswith(sig) for sig in signatures)
        if extension == "webp" and matched:
            matched = len(head) >= 12 and head[8:12] == WEBP_MARKER
        if not matched:
            raise ServiceError(422, "محتوى الملف لا يطابق امتداده — تحقق من سلامة الملف")


def add_attachment(svc, store_id: int, file) -> dict:
    ensure(svc, "upload_attachments")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (store_id,))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")
    _check_file(file)

    original = Path(file.filename).name
    safe = secure_filename(original) or "attachment"
    stored_name = f"{uuid.uuid4().hex}_{safe}"
    target = store_dir(svc.db.path, store["store_number"]) / stored_name
    file.save(str(target))

    size = target.stat().st_size if target.exists() else 0
    mime = file.mimetype or ""
    with svc.db.write() as conn:
        cursor = conn.execute(
            """INSERT INTO store_attachments
               (store_id, original_name, stored_name, file_size, mime_type,
                uploaded_by, uploaded_by_name, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now', 'localtime'))""",
            (store_id, original, stored_name, size, mime,
             svc.employee["id"], svc.employee["full_name"]),
        )
        attachment_id = cursor.lastrowid
        log(conn, svc.employee, "insert", table_name="store_attachments",
            store_id=store_id, store_number=store["store_number"],
            reason=f"رفع مرفق: {original}",
            machine=svc.machine_name, app=svc.app_name,
            details={"attachment_id": attachment_id, "size": size})
    return _public(svc.db.one("SELECT * FROM store_attachments WHERE id = ?", (attachment_id,)))


def delete_attachment(svc, attachment_id: int) -> dict:
    ensure(svc, "delete_attachments")
    row = svc.db.one("SELECT * FROM store_attachments WHERE id = ?", (attachment_id,))
    if row is None:
        raise ServiceError(404, "المرفق غير موجود")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (row["store_id"],))
    target = attachments_root(svc.db.path) / str(store["store_number"] if store else "") / row["stored_name"]
    try:
        if target.exists():
            target.unlink()
    except OSError as exc:
        raise ServiceError(500, "تعذّر حذف الملف من القرص") from exc
    with svc.db.write() as conn:
        conn.execute("DELETE FROM store_attachments WHERE id = ?", (attachment_id,))
        log(conn, svc.employee, "deactivate", table_name="store_attachments",
            store_id=row["store_id"], store_number=store["store_number"] if store else None,
            reason=f"حذف مرفق: {row['original_name']}",
            machine=svc.machine_name, app=svc.app_name,
            details={"attachment_id": attachment_id})
    return _public(row)


def resolve_attachment(svc, attachment_id: int) -> tuple[Path, dict]:
    ensure(svc, "view_store")
    row = svc.db.one("SELECT * FROM store_attachments WHERE id = ?", (attachment_id,))
    if row is None:
        raise ServiceError(404, "المرفق غير موجود")
    store = svc.db.one("SELECT * FROM stores WHERE id = ?", (row["store_id"],))
    if store is None:
        raise ServiceError(404, "المتجر غير موجود")
    root = attachments_root(svc.db.path).resolve()
    target = (root / str(store["store_number"]) / row["stored_name"]).resolve()
    if root not in target.parents:
        raise ServiceError(403, "مسار المرفق غير صالح")
    if not target.exists():
        raise ServiceError(404, "ملف المرفق غير موجود على القرص")
    return target, _public(row)
