"""سجل التغييرات — بحث وتصدير."""
from __future__ import annotations

import io

from flask import Blueprint, abort, render_template, request, send_file

from common.exporter import export_filename

from ..deps import get_service, permission_required
from ..labels import ACTION_LABELS, ACTION_TONES, FIELD_LABELS

bp = Blueprint("audit", __name__)

FILTER_KEYS = (
    "date_from", "date_to", "employee_id", "employee_name", "store_id",
    "store_number", "action", "field", "old_value", "new_value", "reason",
    "page", "page_size",
)


def _filters() -> dict:
    return {k: v for k, v in request.args.items() if k in FILTER_KEYS and v != ""}


@bp.route("/audit")
@permission_required("view_audit")
def index():
    filters = _filters()
    filters.setdefault("page_size", 20)
    result = get_service().audit(filters)
    from urllib.parse import urlencode

    query_string = urlencode({k: v for k, v in filters.items() if k != "page"})
    return render_template(
        "audit/index.html",
        page_title="سجل التغييرات",
        page_sub="كل عملية تُسجَّل باسم الموظف والوقت والقيم قبل وبعد",
        items=result["items"],
        total=result["total"],
        page=result["page"],
        pages=result["pages"],
        page_size=result["page_size"],
        filters=filters,
        query_string=query_string,
        action_labels=ACTION_LABELS,
        action_tones=ACTION_TONES,
        field_labels=FIELD_LABELS,
    )


@bp.route("/audit/export.<fmt>")
@permission_required("export_audit")
def export(fmt: str):
    if fmt not in ("xlsx", "csv"):
        abort(404)
    data = get_service().export_audit(_filters(), fmt=fmt)
    return send_file(
        io.BytesIO(data),
        as_attachment=True,
        download_name=export_filename("audit", fmt),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if fmt == "xlsx" else "text/csv; charset=utf-8",
    )
