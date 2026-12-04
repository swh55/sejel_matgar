"""إدارة الموظفين — للمدير."""
from __future__ import annotations

from flask import Blueprint, jsonify, render_template, request

from ..deps import get_service, permission_required

bp = Blueprint("employees", __name__)


@bp.route("/employees")
@permission_required("manage_employees")
def index():
    result = get_service().employees_list()
    return render_template(
        "employees/index.html",
        page_title="إدارة الموظفين",
        page_sub="إنشاء الحسابات وإدارة الصلاحيات وحالات القفل",
        employees=result["items"],
    )


@bp.route("/api/employees", methods=["POST"])
@permission_required("manage_employees")
def api_create():
    payload = request.get_json(silent=True) or request.form.to_dict()
    result = get_service().create_employee(payload)
    message = "تم إنشاء حساب الموظف."
    if result.get("temp_password"):
        message = f"تم إنشاء الحساب. كلمة المرور المؤقتة: {result['temp_password']}"
    return jsonify({"ok": True, "message": message, "employee": result})


@bp.route("/api/employees/<int:target_id>/<action>", methods=["POST"])
@permission_required("manage_employees")
def api_action(target_id: int, action: str):
    payload = request.get_json(silent=True) or request.form.to_dict()
    result = get_service().employee_action(target_id, action, payload)
    message = "تم تنفيذ العملية."
    if result.get("temp_password"):
        message = f"تم تنفيذ العملية. كلمة المرور المؤقتة: {result['temp_password']}"
    return jsonify({"ok": True, "message": message, "employee": result})


@bp.route("/api/employees/<int:target_id>/activity")
@permission_required("manage_employees")
def api_activity(target_id: int):
    result = get_service().employee_activity(target_id)
    return jsonify({"ok": True, **result})
