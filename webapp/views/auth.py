"""الدخول والخروج وتغيير كلمة المرور — مع تحديد معدل المحاولات لكل IP."""
from __future__ import annotations

import contextlib
import logging
import time

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from common.errors import DBError, ServiceError
from common.service import Service

from ..deps import get_db, get_service, login_required
from ..ratelimit import RateLimiter

bp = Blueprint("auth", __name__)

logger = logging.getLogger("sejel.auth")

# مهلة قصيرة عند فشل الدخول لإبطاء التخمين الآلي
FAILED_LOGIN_DELAY = 0.25


def _limiter() -> RateLimiter | None:
    return current_app.extensions.get("login_limiter")


def _client_key() -> str:
    return f"login:{request.remote_addr or 'unknown'}"


@bp.route("/login", methods=["GET", "POST"])
def login():
    if getattr(g, "employee", None) is not None:
        return redirect(url_for("dashboard.index"))

    username = ""
    if request.method == "POST":
        limiter = _limiter()
        key = _client_key()
        if limiter is not None and not limiter.allow(key):
            retry = limiter.retry_after(key)
            logger.warning("تجاوز حد محاولات الدخول من %s", request.remote_addr)
            return render_template(
                "login.html",
                page_title="تسجيل الدخول",
                error=f"محاولات دخول كثيرة جدًا — انتظر {retry} ثانية ثم أعد المحاولة.",
                username=username,
            ), 429

        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        try:
            service = Service(get_db(), "واجهة الويب", current_app.config["MACHINE_NAME"])
            result = service.login(username, password)
        except ServiceError as exc:
            time.sleep(FAILED_LOGIN_DELAY)
            return render_template(
                "login.html",
                page_title="تسجيل الدخول",
                error=exc.message,
                username=username,
            )
        except DBError as exc:
            return render_template(
                "login.html",
                page_title="تسجيل الدخول",
                error=f"تعذّر الاتصال بقاعدة البيانات: {exc}",
                username=username,
            )

        if limiter is not None:
            limiter.reset(key)
        session.clear()
        session["user_id"] = result["employee"]["id"]
        session.permanent = True
        g.employee = result["employee"]
        if result.get("must_change"):
            return redirect(url_for("auth.change_password"))
        next_url = request.args.get("next") or url_for("dashboard.index")
        if not next_url.startswith("/") or next_url.startswith("//"):
            next_url = url_for("dashboard.index")
        return redirect(next_url)

    return render_template("login.html", page_title="تسجيل الدخول", username=username)


@bp.route("/logout", methods=["POST"])
def logout():
    if getattr(g, "employee", None) is not None:
        with contextlib.suppress(Exception):  # تنظيف الجلسة يجب ألا يمنع الخروج
            get_service().logout()
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    forced = bool(g.employee.get("must_change"))
    if request.method == "POST":
        current = request.form.get("current_password") or ""
        new = request.form.get("new_password") or ""
        confirm = request.form.get("confirm_password") or ""
        if new != confirm:
            return render_template(
                "change_password.html",
                page_title="تغيير كلمة المرور",
                forced=forced,
                error="تأكيد كلمة المرور غير مطابق.",
            )
        try:
            get_service().change_password(current, new)
            g.employee["must_change"] = False
        except ServiceError as exc:
            return render_template(
                "change_password.html",
                page_title="تغيير كلمة المرور",
                forced=forced,
                error=exc.message,
            )
        flash("تم تغيير كلمة المرور بنجاح.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template(
        "change_password.html",
        page_title="تغيير كلمة المرور",
        forced=forced,
    )
