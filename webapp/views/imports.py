"""استيراد بيانات المتاجر من ملفات Excel."""
from __future__ import annotations

import io
import shutil
import tempfile
from pathlib import Path

from flask import Blueprint, render_template, request, send_file

from common.errors import ServiceError

from ..deps import get_service, permission_required

bp = Blueprint("imports", __name__, url_prefix="/import")


@bp.route("/")
@permission_required("import_data")
def index():
    service = get_service()
    jobs = service.db.query("SELECT * FROM import_jobs ORDER BY id DESC LIMIT 20")
    return render_template(
        "import/index.html",
        page_title="الاستيراد من Excel",
        page_sub="استيراد دفعات المتاجر مع تقرير أخطاء ومراجعة",
        jobs=jobs,
    )


@bp.route("/template.xlsx")
@permission_required("import_data")
def template():
    service = get_service()
    temp_dir = tempfile.mkdtemp(prefix="sejel_template_")
    try:
        path = service.save_template(str(Path(temp_dir) / "template.xlsx"))
        with open(path, "rb") as handle:
            data = handle.read()
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    return send_file(
        io.BytesIO(data),
        as_attachment=True,
        download_name="sejel_import_template.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@bp.route("/", methods=["POST"])
@permission_required("import_data")
def upload():
    service = get_service()
    file = request.files.get("file")
    error = ""
    result = None
    if file is None or file.filename == "":
        error = "اختر ملف Excel أولًا."
    elif not file.filename.lower().endswith(".xlsx"):
        error = "الملف يجب أن يكون بصيغة .xlsx"
    else:
        temp_dir = tempfile.mkdtemp(prefix="sejel_import_")
        target = Path(temp_dir) / "upload.xlsx"
        try:
            file.save(str(target))
            result = service.import_xlsx(str(target))
        except ServiceError as exc:
            error = exc.message
        except Exception:  # noqa: BLE001 — ملفات Excel التالفة ترفع أنواعًا متعددة
            error = "تعذّرت قراءة الملف. تأكد أنه ملف Excel صالح."
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    jobs = service.db.query("SELECT * FROM import_jobs ORDER BY id DESC LIMIT 20")
    return render_template(
        "import/index.html",
        page_title="الاستيراد من Excel",
        page_sub="استيراد دفعات المتاجر مع تقرير أخطاء ومراجعة",
        jobs=jobs,
        result=result,
        error=error,
    )
