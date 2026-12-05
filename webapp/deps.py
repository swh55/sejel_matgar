"""مساعدات الطلبات: قاعدة بيانات لكل طلب، صلاحيات، حماية النماذج."""
from __future__ import annotations

import hmac
import secrets
from functools import wraps

from flask import current_app, flash, g, jsonify, redirect, request, session, url_for

from common.db import Database
from common.permissions import ensure
from common.service import Service
from common.value_lists import values as list_values_raw

APP_NAME = "واجهة الويب"


def get_db():
    """اتصال قاعدة بيانات واحد لكل طلب، يُنشأ عند أول حاجة فقط."""
    if "db" not in g:
        db = Database(current_app.config["DATABASE_PATH"])
        db.open()
        g.db = db
    return g.db


def get_list(key: str) -> list[dict]:
    """قراءة قائمة قيم مع تخزين مؤقت لكل طلب."""
    cache = getattr(g, "value_lists", None)
    if cache is None:
        cache = {}
        g.value_lists = cache
    if key not in cache:
        cache[key] = list_values_raw(get_db(), key)
    return cache[key]


def get_service() -> Service:
    if "service" not in g:
        service = Service(get_db(), APP_NAME, current_app.config["MACHINE_NAME"])
        if getattr(g, "employee", None):
            service.employee = g.employee
        g.service = service
    return g.service


def wants_json() -> bool:
    return (
        request.path.startswith("/api/")
        or request.is_json
        or request.headers.get("X-Requested-With") == "fetch"
    )


def generate_csrf() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(24)
    return session["_csrf"]


def csrf_valid() -> bool:
    token = session.get("_csrf")
    sent = request.headers.get("X-CSRF-Token") or request.form.get("_csrf")
    return bool(token and sent and hmac.compare_digest(token, sent))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if getattr(g, "employee", None) is None:
            if wants_json():
                return jsonify({"error": "انتهت الجلسة — سجّل الدخول من جديد."}), 401
            return redirect(url_for("auth.login", next=request.path))
        if g.employee.get("must_change") and request.endpoint not in (
            "auth.change_password",
            "auth.logout",
        ):
            flash("يجب تغيير كلمة المرور قبل المتابعة.", "warning")
            return redirect(url_for("auth.change_password"))
        return view(*args, **kwargs)

    return wrapped


def permission_required(permission: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            ensure(get_service(), permission)
            return view(*args, **kwargs)

        return login_required(wrapped)

    return decorator
