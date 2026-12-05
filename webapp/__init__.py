"""تطبيق Flask لنظام سجل المتجر — واجهة ويب عربية على الشبكة المحلية."""
from __future__ import annotations

import logging
from datetime import date, datetime

from flask import (
    Flask,
    Response,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from markupsafe import Markup

from common.config import REGISTRY_NAME
from common.errors import DBError, ServiceError
from common.permissions import ROLE_LABELS, role_allowed
from common.security import now_str
from common.service import Service

from .deps import generate_csrf, get_db, get_list, wants_json
from .middleware import add_security_headers, gzip_response
from .ratelimit import RateLimiter, parse_limit
from .settings import load_settings

__version__ = "2.3.0"

logger = logging.getLogger("sejel.webapp")


def relative_time(value) -> str:
    """تحويل طابع زمني إلى عبارة نسبية قصيرة (قبل قليل / قبل ساعتين…)."""
    text = str(value or "").strip()
    if not text:
        return ""
    try:
        moment = datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        try:
            moment = datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S")
        except ValueError:
            return text[:16].replace("T", " ")
    seconds = (datetime.now() - moment).total_seconds()
    if seconds < 0:
        seconds = 0
    if seconds < 90:
        return "قبل قليل"
    minutes = int(seconds // 60)
    if minutes < 60:
        return f"قبل {minutes} دقيقة"
    hours = minutes // 60
    if hours < 24:
        return f"قبل {hours} ساعة"
    days = hours // 24
    if days < 30:
        return f"قبل {days} يوم"
    months = days // 30
    if months < 12:
        return f"قبل {months} شهر"
    return f"قبل {days // 365} سنة"


def create_app(overrides: dict | None = None, testing: bool = False) -> Flask:
    settings = load_settings(overrides)
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.config.update(
        DATABASE_PATH=settings["db_path"],
        SECRET_KEY=settings["secret_key"],
        MACHINE_NAME=settings.get("machine_name") or "PC",
        MAX_CONTENT_LENGTH=12 * 1024 * 1024,
        SESSION_COOKIE_NAME="sejel_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=bool(settings.get("cookie_secure", False)),
        PERMANENT_SESSION_LIFETIME=60 * 60 * max(1, int(settings.get("session_hours", 12))),
        BACKUP_KEEP=max(1, int(settings.get("backup_keep", 20))),
        IDLE_LOGOUT_MINUTES=max(0, int(settings.get("idle_logout_minutes", 0))),
        LOGIN_RATE_LIMIT=str(settings.get("login_rate_limit", "10/300")),
        CSRF_ENABLED=not testing,
        TESTING=testing,
        SEND_FILE_MAX_AGE_DEFAULT=3600,
    )
    app.json.ensure_ascii = False

    # سجل أحداث ملفي دوّار خارج وضع الاختبار
    if not testing:
        from common.logging_setup import setup_logging

        setup_logging(settings.get("log_file") or None)
        logger.info("تهيئة واجهة الويب — الإصدار %s (قاعدة البيانات: %s)", __version__, settings["db_path"])

    # محدّد معدل محاولات الدخول لكل عنوان IP
    attempts, window = parse_limit(app.config["LOGIN_RATE_LIMIT"])
    app.extensions["login_limiter"] = RateLimiter(attempts, window)

    @app.template_filter("dt")
    def dt(value):
        text = str(value or "")[:16].replace("T", " ")
        return Markup(f'<span dir="ltr" class="ltr">{text}</span>')

    @app.template_filter("reltime")
    def reltime(value):
        return relative_time(value)

    @app.template_filter("filesize")
    def filesize(value):
        try:
            size = float(value or 0)
        except (TypeError, ValueError):
            return "0 KB"
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} GB"

    from .views.audit import bp as audit_bp
    from .views.auth import bp as auth_bp
    from .views.corrections import bp as corrections_bp
    from .views.dashboard import bp as dashboard_bp
    from .views.employees import bp as employees_bp
    from .views.imports import bp as imports_bp
    from .views.lists import bp as lists_bp
    from .views.reports import bp as reports_bp
    from .views.stores import bp as stores_bp
    from .views.system import bp as system_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(stores_bp)
    app.register_blueprint(lists_bp)
    app.register_blueprint(employees_bp)
    app.register_blueprint(corrections_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(imports_bp)
    app.register_blueprint(system_bp)

    # ---------------------------------------------------------- نقاط عامة
    @app.route("/robots.txt")
    def robots() -> Response:
        """منع محركات الفهرسة — النظام داخلي ولا يجب ظهوره في نتائج البحث."""
        body = "User-agent: *\nDisallow: /\n"
        return Response(body, mimetype="text/plain; charset=utf-8")

    @app.route("/api/health")
    def health() -> Response:
        """فحص جاهزية خفيف — بلا مصادقة وبلا كشف معلومات حساسة."""
        return jsonify({"ok": True, "status": "ok", "version": __version__, "time": now_str()})

    @app.after_request
    def apply_middleware(response):
        add_security_headers(response)
        return gzip_response(response)

    @app.before_request
    def load_employee():
        g.employee = None
        g.db_error = None
        user_id = session.get("user_id")
        if user_id is None:
            return
        try:
            service = Service(get_db(), "واجهة الويب", app.config["MACHINE_NAME"])
            if service.load_session(int(user_id)):
                g.employee = service.employee
            else:
                session.clear()
        except DBError as exc:
            g.db_error = str(exc)
            session.clear()
        except ServiceError:
            session.clear()
        return

    @app.before_request
    def csrf_protect():
        if not app.config["CSRF_ENABLED"]:
            return None
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            from .deps import csrf_valid

            if not csrf_valid():
                if wants_json():
                    return jsonify({"error": "انتهت صلاحية النموذج — أعد تحميل الصفحة وحاول مجددًا."}), 400
                return render_template("errors/csrf.html"), 400
        return None

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.context_processor
    def inject_globals():
        employee = getattr(g, "employee", None)

        def can(permission: str) -> bool:
            return bool(employee and role_allowed(employee.get("role"), permission))

        # شارة عدد طلبات التصحيح المعلّقة للمدير في القائمة الجانبية
        pending_corrections = 0
        if employee and employee.get("role") == "manager":
            try:
                pending_corrections = get_db().scalar(
                    "SELECT COUNT(*) FROM correction_requests WHERE status = 'pending'"
                ) or 0
            except DBError:
                pending_corrections = 0

        return {
            "can": can,
            "current_user": employee,
            "role_labels": ROLE_LABELS,
            "registry_name": REGISTRY_NAME,
            "app_version": __version__,
            "csrf_token": generate_csrf,
            "list_values": lambda key: [item["value"] for item in get_list(key)],
            "list_items": get_list,
            "today": date.today().isoformat(),
            "pending_corrections": pending_corrections,
            "idle_logout_minutes": app.config["IDLE_LOGOUT_MINUTES"],
        }

    @app.errorhandler(ServiceError)
    def handle_service_error(exc: ServiceError):
        if wants_json():
            return jsonify({"error": exc.message, "code": exc.code}), exc.status
        from flask import flash

        flash(exc.message, "error")
        return redirect(request.referrer or url_for("dashboard.index"))

    @app.errorhandler(DBError)
    def handle_db_error(exc: DBError):
        if wants_json():
            return jsonify({"error": str(exc)}), 500
        return render_template(
            "errors/setup.html",
            message=str(exc),
            db_path=app.config["DATABASE_PATH"],
        ), 500

    @app.errorhandler(403)
    def forbidden(_exc):
        if wants_json():
            return jsonify({"error": "لا تملك صلاحية الوصول إلى هذه الصفحة."}), 403
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_exc):
        if wants_json():
            return jsonify({"error": "الصفحة غير موجودة."}), 404
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def too_large(_exc):
        if wants_json():
            return jsonify({"error": "حجم الملف يتجاوز الحد المسموح (12 ميجابايت)."}), 413
        from flask import flash

        flash("حجم الملف يتجاوز الحد المسموح (12 ميجابايت).", "error")
        return redirect(request.referrer or url_for("dashboard.index"))

    @app.errorhandler(500)
    def server_error(exc):
        logger.error("خطأ غير متوقع: %s %s", request.method, request.path, exc_info=exc)
        if wants_json():
            return jsonify({"error": "حدث خطأ غير متوقع في الخادم."}), 500
        return render_template("errors/500.html"), 500

    return app
