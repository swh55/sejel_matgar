"""المتاجر: بحث، إضافة، ملف المتجر، التعديل، الإشارات، التصحيح، الطباعة."""
from __future__ import annotations

import io
from datetime import date

from flask import Blueprint, jsonify, render_template, request, send_file

from common.errors import ServiceError
from common.exporter import export_filename

from ..deps import get_service, login_required, permission_required
from ..labels import (
    ACTION_LABELS,
    FIELD_LABELS,
    FLAG_FIELDS,
    IDENTITY_FIELDS,
    MANAGED_FIELDS,
    TEXTAREA_FIELDS,
)

bp = Blueprint("stores", __name__)

ALL_FIELDS = IDENTITY_FIELDS + MANAGED_FIELDS


def _filters_from_args() -> dict:
    allowed = (
        "store_number", "owner", "investors", "address", "notes",
        "commercial_register_number", "store_type", "governorate",
        "real_estate_area", "status", "flags", "date_from", "date_to",
        "page", "page_size", "sort_by", "sort_dir",
    )
    return {key: value for key, value in request.args.items() if key in allowed and value != ""}


def _query_string(filters: dict, **overrides) -> str:
    from urllib.parse import urlencode

    data = {k: v for k, v in filters.items() if k not in ("page",)}
    data.update(overrides)
    return urlencode(data)


@bp.route("/stores")
@login_required
def index():
    service = get_service()
    filters = _filters_from_args()
    filters.setdefault("page_size", 20)
    filters.setdefault("sort_by", "store_number")
    filters.setdefault("sort_dir", "asc")
    result = service.search_stores(filters)
    from urllib.parse import urlencode

    base_query_string = urlencode({
        k: v for k, v in filters.items() if k not in ("page", "sort_by", "sort_dir")
    })
    return render_template(
        "stores/index.html",
        page_title="المتاجر",
        page_sub="البحث في سجل المتاجر ومراجعة بياناتها",
        filters=filters,
        items=result["items"],
        total=result["total"],
        page=result["page"],
        pages=result["pages"],
        page_size=result["page_size"],
        fuzzy_used=result["fuzzy_used"],
        field_labels=FIELD_LABELS,
        flag_fields=FLAG_FIELDS,
        query_string=_query_string(filters),
        base_query_string=base_query_string,
    )


@bp.route("/stores/export.<fmt>")
@login_required
def export(fmt: str):
    if fmt not in ("xlsx", "csv"):
        from flask import abort

        abort(404)
    filters = _filters_from_args()
    data = get_service().export_search(filters, fmt=fmt)
    extension = "xlsx" if fmt == "xlsx" else "csv"
    return send_file(
        io.BytesIO(data),
        as_attachment=True,
        download_name=export_filename("stores", extension),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if fmt == "xlsx" else "text/csv; charset=utf-8",
    )


@bp.route("/stores/new", methods=["GET", "POST"])
@permission_required("create_store")
def new():
    service = get_service()
    payload = {key: "" for key in ALL_FIELDS}
    payload["store_type"] = "متجر نهائي"
    error = ""
    check = None

    if request.method == "POST":
        payload = {key: (request.form.get(key) or "") for key in ALL_FIELDS}
        payload["override_reason"] = request.form.get("override_reason") or ""
        try:
            result = service.create_store(payload)
            from flask import flash, redirect, url_for

            flash("تمت إضافة المتجر بنجاح.", "success")
            return redirect(url_for("stores.detail", store_id=result["store"]["id"]))
        except ServiceError as exc:
            error = exc.message
            try:
                check = service.duplicate_check(payload)
            except ServiceError:
                check = None

    return render_template(
        "stores/new.html",
        page_title="إضافة متجر",
        page_sub="قيد متجرًا جديدًا في السجل التجاري",
        payload=payload,
        error=error,
        check=check,
        field_labels=FIELD_LABELS,
        identity_fields=IDENTITY_FIELDS,
        managed_fields=MANAGED_FIELDS,
        flag_fields=FLAG_FIELDS,
        textarea_fields=TEXTAREA_FIELDS,
    )


@bp.route("/stores/<int:store_id>")
@login_required
def detail(store_id: int):
    service = get_service()
    store = service.get_store(store_id)
    timeline = service.store_audit(store_id)
    requests = service.store_corrections(store_id)
    return render_template(
        "stores/detail.html",
        page_title=f"متجر رقم {store['store_number']}",
        page_sub=store["address"],
        store=store,
        timeline=timeline["items"],
        corrections=requests["items"],
        field_labels=FIELD_LABELS,
        action_labels=ACTION_LABELS,
        identity_fields=IDENTITY_FIELDS,
        managed_fields=MANAGED_FIELDS,
        flag_fields=FLAG_FIELDS,
        textarea_fields=TEXTAREA_FIELDS,
    )


@bp.route("/stores/<int:store_id>/print")
@login_required
def print_sheet(store_id: int):
    service = get_service()
    store = service.get_store(store_id, log_view=False)
    return render_template(
        "stores/print.html",
        store=store,
        field_labels=FIELD_LABELS,
        identity_fields=IDENTITY_FIELDS,
        managed_fields=MANAGED_FIELDS,
        flag_fields=FLAG_FIELDS,
        registry_name="أمانة السجل التجاري بحلب",
        today=date.today().isoformat(),
    )


@bp.route("/api/stores/duplicate-check", methods=["POST"])
@permission_required("create_store")
def duplicate_check():
    payload = request.get_json(silent=True) or request.form.to_dict()
    check = get_service().duplicate_check(payload)
    return jsonify({"ok": True, "check": check})


@bp.route("/api/stores/<int:store_id>/edit", methods=["POST"])
@login_required
def api_edit(store_id: int):
    payload = request.get_json(silent=True) or request.form.to_dict()
    result = get_service().update_store(store_id, payload)
    return jsonify(
        {
            "ok": True,
            "message": "تم حفظ التغييرات وتسجيلها في سجل التغييرات.",
            "changes": result.get("changes", []),
            "store": result.get("store"),
        }
    )


@bp.route("/api/stores/<int:store_id>/flags", methods=["POST"])
@login_required
def api_flags(store_id: int):
    payload = request.get_json(silent=True) or request.form.to_dict()
    allowed = {key: payload.get(key, "") for key in FLAG_FIELDS if key in payload}
    allowed["expected_row_version"] = payload.get("expected_row_version")
    result = get_service().update_store(store_id, allowed)
    return jsonify(
        {
            "ok": True,
            "message": "تم تحديث الإشارات.",
            "changes": result.get("changes", []),
            "store": result.get("store"),
        }
    )


@bp.route("/api/stores/<int:store_id>/deactivate", methods=["POST"])
@permission_required("deactivate_store")
def api_deactivate(store_id: int):
    payload = request.get_json(silent=True) or request.form.to_dict()
    result = get_service().deactivate_store(store_id, (payload.get("reason") or "").strip())
    return jsonify({"ok": True, "message": "تم إبطال السجل وتسجيل السبب.", "store": result["store"]})


@bp.route("/api/stores/<int:store_id>/corrections", methods=["POST"])
@login_required
def api_create_correction(store_id: int):
    payload = request.get_json(silent=True) or request.form.to_dict()
    payload["store_id"] = store_id
    result = get_service().create_correction(payload)
    return jsonify(
        {
            "ok": True,
            "message": "تم تقديم طلب التصحيح وسيراجعه المدير.",
            "request": result["request"],
        }
    )
