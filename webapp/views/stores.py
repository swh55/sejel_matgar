"""المتاجر: بحث، إضافة، ملف المتجر، التعديل، الإشارات، التصحيح، الطباعة."""
from __future__ import annotations

import io
from datetime import date

from flask import Blueprint, jsonify, render_template, request, send_file

from common.errors import ServiceError
from common.exporter import export_filename

from ..deps import get_list, get_service, login_required, permission_required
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

LIST_KEYS = (
    "governorates", "real_estate_areas", "neighborhoods", "streets",
    "buildings", "store_types", "entity_types", "owner_doc_types",
    "doc_authorities", "investor_doc_types", "commercial_register_statuses",
    "store_element_types", "branch_types", "manager_capacities",
    "lease_durations", "courts", "banks", "legal_action_types", "street_types",
)


def _lists() -> dict[str, list[str]]:
    return {key: [item["value"] for item in get_list(key)] for key in LIST_KEYS}


def _filters_from_args() -> dict:
    allowed = (
        "store_number", "owner", "investors", "address", "notes",
        "commercial_register_number", "store_type", "governorate",
        "real_estate_area", "status", "flags", "date_from", "date_to",
        "folder", "neighborhood",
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
    next_number = service.next_store_number()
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
        lists=_lists(),
        next_number=next_number,
    )


@bp.route("/stores/<int:store_id>")
@login_required
def detail(store_id: int):
    service = get_service()
    store = service.get_store(store_id)
    timeline = service.store_audit(store_id)
    requests = service.store_corrections(store_id)
    attachments = service.attachments(store_id)
    legal = service.legal_actions(store_id)
    return render_template(
        "stores/detail.html",
        page_title=f"متجر رقم {store['store_number']}",
        page_sub=store["address"],
        store=store,
        timeline=timeline["items"],
        corrections=requests["items"],
        attachments=attachments,
        legal_actions=legal,
        field_labels=FIELD_LABELS,
        action_labels=ACTION_LABELS,
        identity_fields=IDENTITY_FIELDS,
        managed_fields=MANAGED_FIELDS,
        flag_fields=FLAG_FIELDS,
        textarea_fields=TEXTAREA_FIELDS,
        lists=_lists(),
    )


@bp.route("/stores/<int:store_id>/print")
@login_required
def print_sheet(store_id: int):
    service = get_service()
    store = service.get_store(store_id, log_view=False)
    return render_template(
        "stores/print.html",
        store=store,
        legal_actions=service.legal_actions(store_id),
        field_labels=FIELD_LABELS,
        identity_fields=IDENTITY_FIELDS,
        managed_fields=MANAGED_FIELDS,
        flag_fields=FLAG_FIELDS,
        registry_name="مديرية الشركات في حلب",
        today=date.today().isoformat(),
    )


@bp.route("/api/stores/next-number")
@login_required
def api_next_number():
    return jsonify({"ok": True, "number": get_service().next_store_number()})


@bp.route("/api/suggest")
@login_required
def api_suggest():
    field = request.args.get("field", "")
    term = request.args.get("q", "")
    return jsonify({"ok": True, "values": get_service().suggest(field, term)})


@bp.route("/stores/<int:store_id>/edit")
@permission_required("update_managed")
def edit(store_id: int):
    service = get_service()
    store = service.get_store(store_id, log_view=False)
    return render_template(
        "stores/edit.html",
        page_title=f"تحرير المتجر {store['store_number']}",
        page_sub=store["address"],
        store=store,
        field_labels=FIELD_LABELS,
        identity_fields=IDENTITY_FIELDS,
        managed_fields=MANAGED_FIELDS,
        textarea_fields=TEXTAREA_FIELDS,
        lists=_lists(),
    )


def _attachment_context(store_id: int, error: str = ""):
    service = get_service()
    store = service.get_store(store_id, log_view=False)
    return render_template(
        "stores/_attachments.html",
        store=store,
        attachments=service.attachments(store_id),
        error=error,
    )


@bp.route("/stores/<int:store_id>/attachments", methods=["GET"])
@login_required
def attachments_panel(store_id: int):
    return _attachment_context(store_id)


@bp.route("/stores/<int:store_id>/attachments", methods=["POST"])
@permission_required("upload_attachments")
def upload_attachment(store_id: int):
    service = get_service()
    error = ""
    files = request.files.getlist("files")
    if not files:
        single = request.files.get("file")
        files = [single] if single else []
    for file in files:
        if not file or not file.filename:
            continue
        try:
            service.add_attachment(store_id, file)
        except ServiceError as exc:
            error = exc.message
            break
    return _attachment_context(store_id, error)


@bp.route("/stores/<int:store_id>/attachments/<int:attachment_id>/delete", methods=["POST"])
@permission_required("delete_attachments")
def delete_attachment(store_id: int, attachment_id: int):
    get_service().delete_attachment(attachment_id)
    return _attachment_context(store_id)


@bp.route("/attachments/<int:attachment_id>")
@login_required
def download_attachment(attachment_id: int):
    path, meta = get_service().resolve_attachment(attachment_id)
    return send_file(
        str(path),
        as_attachment=True,
        download_name=meta["original_name"],
        mimetype=meta["mime_type"] or "application/octet-stream",
    )


def _legal_context(store_id: int, error: str = ""):
    service = get_service()
    store = service.get_store(store_id, log_view=False)
    return render_template(
        "stores/_legal_actions.html",
        store=store,
        legal_actions=service.legal_actions(store_id),
        action_types=[item["value"] for item in get_list("legal_action_types")],
        courts=[item["value"] for item in get_list("courts")],
        banks=[item["value"] for item in get_list("banks")],
        error=error,
    )


@bp.route("/stores/<int:store_id>/legal-actions", methods=["GET"])
@login_required
def legal_panel(store_id: int):
    return _legal_context(store_id)


@bp.route("/stores/<int:store_id>/legal-actions", methods=["POST"])
@permission_required("manage_legal_actions")
def add_legal_action(store_id: int):
    try:
        get_service().add_legal_action(store_id, request.form.to_dict())
    except ServiceError as exc:
        return _legal_context(store_id, exc.message)
    return _legal_context(store_id)


@bp.route("/stores/<int:store_id>/legal-actions/<int:action_id>/delete", methods=["POST"])
@permission_required("delete_legal_actions")
def delete_legal_action(store_id: int, action_id: int):
    get_service().delete_legal_action(action_id)
    return _legal_context(store_id)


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
