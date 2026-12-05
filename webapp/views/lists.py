"""إدارة قوائم القيم الثابتة — للمدير."""
from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for

from common.errors import ServiceError
from common.migrations import LIST_TITLES

from ..deps import get_service, permission_required

bp = Blueprint("lists", __name__, url_prefix="/lists")
bp.strict_slashes = False


def _key(value: str) -> str:
    return value if value in LIST_TITLES else "governorates"


@bp.route("")
@permission_required("manage_lists")
def index():
    key = _key(request.args.get("key", "governorates"))
    service = get_service()
    return render_template(
        "lists/index.html",
        page_title="قوائم القيم",
        page_sub="القيم الثابتة المستخدمة في القوائم المنسدلة — يمكن للمدير تعديلها",
        summary=service.value_lists_summary(),
        current_key=key,
        current_title=LIST_TITLES[key],
        values=service.value_list(key),
    )


@bp.route("/<key>/add", methods=["POST"])
@permission_required("manage_lists")
def add(key: str):
    key = _key(key)
    value = (request.form.get("value") or "").strip()
    label = (request.form.get("label") or "").strip()
    try:
        get_service().create_list_value(key, value, label)
        flash("تمت إضافة القيمة.", "success")
    except (ServiceError, ValueError) as exc:
        flash(getattr(exc, "message", str(exc)), "error")
    return redirect(url_for("lists.index", key=key))


@bp.route("/<key>/<int:value_id>/update", methods=["POST"])
@permission_required("manage_lists")
def update(key: str, value_id: int):
    key = _key(key)
    try:
        get_service().update_list_value(
            value_id,
            value=request.form.get("value"),
            label=request.form.get("label"),
            sort_order=request.form.get("sort_order"),
            is_active=request.form.get("is_active") == "1",
        )
        flash("تم تحديث القيمة.", "success")
    except (ServiceError, ValueError) as exc:
        flash(getattr(exc, "message", str(exc)), "error")
    return redirect(url_for("lists.index", key=key))


@bp.route("/<key>/<int:value_id>/deactivate", methods=["POST"])
@permission_required("manage_lists")
def deactivate(key: str, value_id: int):
    key = _key(key)
    try:
        get_service().deactivate_list_value(value_id)
        flash("تم تعطيل القيمة.", "success")
    except (ServiceError, ValueError) as exc:
        flash(getattr(exc, "message", str(exc)), "error")
    return redirect(url_for("lists.index", key=key))
