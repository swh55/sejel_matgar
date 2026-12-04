"""التقارير والإحصاءات."""
from __future__ import annotations

from flask import Blueprint, render_template, request

from common.errors import ServiceError

from ..deps import get_service, permission_required
from ..labels import ACTION_LABELS, ACTION_TONES, FIELD_LABELS

bp = Blueprint("reports", __name__)


@bp.route("/reports")
@permission_required("view_reports")
def index():
    service = get_service()
    summary = service.report_summary()

    date_from = request.args.get("date_from", "")
    date_to = request.args.get("date_to", "")
    created = None
    if date_from and date_to:
        created = service.report_created(date_from, date_to)

    activity = service.report_employee_activity()
    try:
        rejected = service.report_rejected()
    except ServiceError:
        rejected = {"items": []}
    try:
        login_log = service.report_login_log()
    except ServiceError:
        login_log = {"items": []}

    return render_template(
        "reports/index.html",
        page_title="التقارير",
        page_sub="نظرة شاملة على السجل والنشاط والإشارات",
        summary=summary,
        created=created,
        date_from=date_from,
        date_to=date_to,
        activity=activity["items"],
        rejected=rejected["items"],
        login_log=login_log["items"],
        action_labels=ACTION_LABELS,
        action_tones=ACTION_TONES,
        field_labels=FIELD_LABELS,
    )
