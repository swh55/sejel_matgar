"""إدارة الموظفين — إنشاء، تعطيل، إعادة كلمة مرور، فتح قفل، نشاط."""
from __future__ import annotations

from .audit import log
from .errors import ServiceError
from .permissions import ROLE_LABELS, ROLES, ensure
from .security import generate_temp_password, hash_password, now_str


def _public(row: dict) -> dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "full_name": row["full_name"],
        "role": row["role"],
        "role_label": ROLE_LABELS.get(row["role"], row["role"]),
        "must_change": bool(row["must_change"]),
        "is_active": bool(row["is_active"]),
        "failed_attempts": row["failed_attempts"],
        "locked_until": row["locked_until"],
        "last_login_at": row["last_login_at"],
        "created_at": row["created_at"],
    }


def list_employees(svc) -> dict:
    ensure(svc, "manage_employees")
    rows = svc.db.query("SELECT * FROM employees ORDER BY id ASC")
    return {"items": [_public(row) for row in rows]}


def create_employee_record(db, payload: dict, actor: dict | None, machine: str = "", app: str = "") -> dict:
    """إنشاء موظف — يُستخدم من تطبيق الإدارة ومن سكربت الإنشاء الأول."""
    from .validators import validate_password

    username = str(payload.get("username") or "").strip()
    full_name = str(payload.get("full_name") or "").strip()
    role = str(payload.get("role") or "").strip()
    if len(username) < 3:
        raise ServiceError(422, "اسم الدخول يجب ألا يقل عن 3 أحرف")
    if len(full_name) < 3:
        raise ServiceError(422, "الاسم الثلاثي إلزامي")
    if role not in ROLES:
        raise ServiceError(422, "الدور غير صالح")
    if db.one("SELECT id FROM employees WHERE username = ?", (username,)):
        raise ServiceError(409, "اسم الدخول مستخدم مسبقًا")

    password = str(payload.get("password") or "").strip()
    temp_password = None
    if password:
        errors = validate_password(password, username=username, full_name=full_name)
        if errors:
            raise ServiceError(422, " ".join(errors))
    else:
        password = generate_temp_password()
        temp_password = password

    now = now_str()
    with db.write() as conn:
        cursor = conn.execute(
            """INSERT INTO employees
               (username, full_name, role, password_hash, must_change, is_active,
                failed_attempts, created_at, updated_at)
               VALUES (?, ?, ?, ?, 1, 1, 0, ?, ?)""",
            (username, full_name, role, hash_password(password), now, now),
        )
        employee_id = cursor.lastrowid
        log(conn, actor, "employee_create", table_name="employees",
            reason=f"إنشاء موظف {full_name} ({username}) بدور {ROLE_LABELS[role]}",
            machine=machine, app=app, details={"target_id": employee_id})

    row = db.one("SELECT * FROM employees WHERE id = ?", (employee_id,))
    result = _public(row)
    result["temp_password"] = temp_password
    return result


def create_employee(svc, payload: dict) -> dict:
    ensure(svc, "manage_employees")
    return create_employee_record(svc.db, payload, svc.employee, svc.machine_name, svc.app_name)


def set_active(svc, target_id: int, active: bool) -> dict:
    ensure(svc, "manage_employees")
    target = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    if target is None:
        raise ServiceError(404, "الموظف غير موجود")
    if target["id"] == svc.employee["id"] and not active:
        raise ServiceError(400, "لا يمكن تعطيل حسابك الخاص")

    with svc.db.write() as conn:
        conn.execute(
            "UPDATE employees SET is_active = ?, updated_at = ? WHERE id = ?",
            (1 if active else 0, now_str(), target_id),
        )
        log(conn, svc.employee, "employee_enable" if active else "employee_disable",
            table_name="employees",
            reason=f"{'تفعيل' if active else 'تعطيل'} الموظف {target['full_name']} ({target['username']})",
            machine=svc.machine_name, app=svc.app_name, details={"target_id": target_id})

    row = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    return _public(row)


def reset_password(svc, target_id: int, new_password: str = "") -> dict:
    ensure(svc, "manage_employees")
    from .validators import validate_password
    target = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    if target is None:
        raise ServiceError(404, "الموظف غير موجود")

    temp_password = None
    if new_password:
        errors = validate_password(
            new_password, username=target["username"], full_name=target["full_name"]
        )
        if errors:
            raise ServiceError(422, " ".join(errors))
    else:
        new_password = generate_temp_password()
        temp_password = new_password

    with svc.db.write() as conn:
        conn.execute(
            """UPDATE employees SET password_hash = ?, must_change = 1, failed_attempts = 0,
               locked_until = NULL, updated_at = ? WHERE id = ?""",
            (hash_password(new_password), now_str(), target_id),
        )
        log(conn, svc.employee, "password_reset", table_name="employees",
            reason=f"إعادة تعيين كلمة مرور الموظف {target['full_name']}",
            machine=svc.machine_name, app=svc.app_name, details={"target_id": target_id})

    row = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    result = _public(row)
    result["temp_password"] = temp_password
    return result


def force_change(svc, target_id: int) -> dict:
    ensure(svc, "manage_employees")
    target = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    if target is None:
        raise ServiceError(404, "الموظف غير موجود")
    with svc.db.write() as conn:
        conn.execute(
            "UPDATE employees SET must_change = 1, updated_at = ? WHERE id = ?",
            (now_str(), target_id),
        )
        log(conn, svc.employee, "password_reset", table_name="employees",
            reason=f"فرض تغيير كلمة المرور للموظف {target['full_name']}",
            machine=svc.machine_name, app=svc.app_name, details={"target_id": target_id})
    row = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    return _public(row)


def unlock(svc, target_id: int) -> dict:
    ensure(svc, "manage_employees")
    target = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    if target is None:
        raise ServiceError(404, "الموظف غير موجود")
    with svc.db.write() as conn:
        conn.execute(
            "UPDATE employees SET failed_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
            (now_str(), target_id),
        )
        log(conn, svc.employee, "employee_enable", table_name="employees",
            reason=f"فتح قفل الحساب للموظف {target['full_name']}",
            machine=svc.machine_name, app=svc.app_name, details={"target_id": target_id})
    row = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    return _public(row)


def employee_activity(svc, target_id: int) -> dict:
    ensure(svc, "manage_employees")
    target = svc.db.one("SELECT * FROM employees WHERE id = ?", (target_id,))
    if target is None:
        raise ServiceError(404, "الموظف غير موجود")
    rows = svc.db.query(
        "SELECT * FROM audit_log WHERE employee_id = ? ORDER BY id DESC LIMIT 200",
        (target_id,),
    )
    failed = [row for row in rows if row["action"] == "login_failed"]
    return {
        "employee": _public(target),
        "audit": rows,
        "failed_login_count": len(failed),
    }
