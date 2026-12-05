"""اللوحة الرئيسية."""
from __future__ import annotations

from flask import Blueprint, render_template

from common.audit import audit_scope

from ..deps import get_service, login_required
from ..labels import ACTION_LABELS, FIELD_LABELS, month_label, month_short

bp = Blueprint("dashboard", __name__)


def _monthly_chart(summary: dict) -> list[dict]:
    """تحويل سلسلة الإضافة الشهرية إلى بيانات جاهزة للرسم البياني."""
    rows = summary.get("monthly") or []
    if not rows:
        return []
    peak = max((row["count"] for row in rows), default=0) or 1
    chart = []
    for row in rows:
        chart.append(
            {
                "label": month_short(row["month"]),
                "title": month_label(row["month"]),
                "count": row["count"],
                "pct": max(4, round(row["count"] * 100 / peak)),
            }
        )
    return chart


@bp.route("/")
@login_required
def index():
    service = get_service()
    summary = service.report_summary()

    recent_stores = service.db.query(
        """SELECT id, store_number, address, owner, store_type, governorate,
                  is_active, created_at
           FROM stores ORDER BY id DESC LIMIT 6"""
    )

    scope = audit_scope(service.employee["role"])
    if scope == "none":
        recent_audit: list[dict] = []
    else:
        where = "WHERE employee_id = ?" if scope == "own" else ""
        params = (service.employee["id"],) if scope == "own" else ()
        recent_audit = service.db.query(
            f"SELECT * FROM audit_log {where} ORDER BY id DESC LIMIT 6", params
        )

    pending_requests: list[dict] = []
    if service.employee["role"] == "manager":
        pending_requests = service.db.query(
            """SELECT cr.*, e.full_name AS requested_by_name
               FROM correction_requests cr
               LEFT JOIN employees e ON e.id = cr.requested_by
               WHERE cr.status = 'pending' ORDER BY cr.id DESC LIMIT 5"""
        )

    monthly = _monthly_chart(summary)
    monthly_total = monthly[-1]["count"] if monthly else 0

    return render_template(
        "dashboard.html",
        page_title="الرئيسية",
        page_sub=f"أهلًا بك، {service.employee['full_name']}",
        summary=summary,
        monthly=monthly,
        monthly_total=monthly_total,
        recent_stores=recent_stores,
        recent_audit=recent_audit,
        pending_requests=pending_requests,
        action_labels=ACTION_LABELS,
        field_labels=FIELD_LABELS,
    )
