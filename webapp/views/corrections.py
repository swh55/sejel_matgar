"""مراجعة طلبات تصحيح الهوية — للمدير."""
from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request

from ..deps import get_service, permission_required
from ..labels import FIELD_LABELS

bp = Blueprint("corrections", __name__)


@bp.route("/corrections")
@permission_required("review_correction")
def index():
    status = request.args.get("status", "pending")
    if status not in ("pending", "approved", "rejected"):
        status = "pending"
    result = get_service().correction_requests(status)
    counts = {}
    for key in ("pending", "approved", "rejected"):
        counts[key] = get_service().db.scalar(
            "SELECT COUNT(*) FROM correction_requests WHERE status = ?", (key,)
        ) or 0
    return render_template(
        "corrections/index.html",
        page_title="طلبات التصحيح",
        page_sub="اعتماد أو رفض تصحيح حقول الهوية والعنوان",
        items=result["items"],
        status=status,
        counts=counts,
        field_labels=FIELD_LABELS,
    )


@bp.route("/api/corrections/<int:request_id>/approve", methods=["POST"])
@permission_required("review_correction")
def api_approve(request_id: int):
    payload = request.get_json(silent=True) or request.form.to_dict()
    result = get_service().approve_correction(request_id, (payload.get("note") or "").strip())
    return jsonify({"ok": True, "message": "تم اعتماد التصحيح وتحديث السجل.", "request": result["request"]})


@bp.route("/api/corrections/<int:request_id>/reject", methods=["POST"])
@permission_required("review_correction")
def api_reject(request_id: int):
    payload = request.get_json(silent=True) or request.form.to_dict()
    result = get_service().reject_correction(request_id, (payload.get("note") or "").strip())
    return jsonify({"ok": True, "message": "تم رفض طلب التصحيح.", "request": result["request"]})
