"""الخدمة المركزية المشتركة بين تطبيق الإدارة وتطبيق المستخدمين."""
from __future__ import annotations

import contextlib
import socket
from datetime import datetime
from pathlib import Path

from . import (
    attachments,
    corrections,
    employees,
    exporter,
    importer,
    legal_actions,
    stores,
    value_lists,
)
from .audit import audit_scope, build_filters, log, log_access
from .config import (
    LOCK_MINUTES,
    MAX_FAILED_ATTEMPTS,
    REGISTRY_ID,
    REGISTRY_NAME,
)
from .errors import ServiceError
from .permissions import ROLE_LABELS, ensure
from .security import (
    future_timestamp,
    hash_password,
    minutes_until,
    needs_rehash,
    now_str,
    verify_password,
)
from .validators import validate_password

REGISTRY_INFO = {"id": REGISTRY_ID, "name": REGISTRY_NAME}


def _employee_public(row: dict) -> dict:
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
    }


class Service:
    """واجهة واحدة لكل عمليات النظام — يستخدمها التطبيقان."""

    def __init__(self, db, app_name: str = "تطبيق المستخدمين", machine_name: str | None = None):
        self.db = db
        self.app_name = app_name
        self.machine_name = machine_name or socket.gethostname() or "PC"
        self.employee: dict | None = None

    # ------------------------------------------------------------ فحص عام
    def health(self) -> dict:
        return {
            "status": "ok",
            "db_path": str(self.db.path),
            "wal": self.db.wal,
            "stores": self.db.scalar("SELECT COUNT(*) FROM stores") or 0,
            "employees": self.db.scalar("SELECT COUNT(*) FROM employees") or 0,
            "registry": REGISTRY_INFO,
            "time": now_str(),
        }

    def me(self) -> dict:
        if self.employee is None:
            raise ServiceError(401, "انتهت الجلسة — سجّل الدخول من جديد")
        row = self.db.one("SELECT * FROM employees WHERE id = ?", (self.employee["id"],))
        if row is None or not row["is_active"]:
            raise ServiceError(401, "الحساب غير متاح")
        self.employee = _employee_public(row)
        return {"employee": self.employee, "registry": REGISTRY_INFO, "time": now_str()}

    def load_session(self, user_id: int) -> bool:
        """استعادة الجلسة من قاعدة البيانات — تُستخدم في واجهة الويب."""
        row = self.db.one("SELECT * FROM employees WHERE id = ?", (user_id,))
        if row is None or not row["is_active"]:
            self.employee = None
            return False
        self.employee = _employee_public(row)
        return True

    # ------------------------------------------------------------ الدخول
    def login(self, username: str, password: str) -> dict:
        username = (username or "").strip()
        row = self.db.one(
            "SELECT * FROM employees WHERE lower(username) = lower(?)", (username,)
        )
        if row is None:
            log(self.db.conn, None, "login_failed", table_name="employees",
                reason=f"اسم مستخدم غير موجود: {username}",
                machine=self.machine_name, app=self.app_name)
            self.db.commit()
            raise ServiceError(401, "اسم المستخدم أو كلمة المرور غير صحيحة")

        locked = minutes_until(row["locked_until"])
        if locked > 0:
            log(self.db.conn, _employee_public(row), "login_failed", table_name="employees",
                reason=f"محاولة دخول أثناء قفل الحساب ({locked} دقيقة متبقية)",
                machine=self.machine_name, app=self.app_name)
            self.db.commit()
            raise ServiceError(423, f"الحساب مقفل مؤقتًا. يمكنك المحاولة بعد {locked} دقيقة")

        if not row["is_active"]:
            log(self.db.conn, _employee_public(row), "login_failed", table_name="employees",
                reason="الحساب معطّل", machine=self.machine_name, app=self.app_name)
            self.db.commit()
            raise ServiceError(403, "الحساب معطّل — راجع المدير")

        if not verify_password(row["password_hash"], password or ""):
            failed = (row["failed_attempts"] or 0) + 1
            if failed >= MAX_FAILED_ATTEMPTS:
                self.db.execute(
                    """UPDATE employees SET failed_attempts = 0, locked_until = ?,
                       updated_at = ? WHERE id = ?""",
                    (future_timestamp(LOCK_MINUTES), now_str(), row["id"]),
                )
                log(self.db.conn, _employee_public(row), "login_failed", table_name="employees",
                    reason=f"كلمة مرور خاطئة — تم قفل الحساب {LOCK_MINUTES} دقيقة",
                    machine=self.machine_name, app=self.app_name)
                self.db.commit()
                raise ServiceError(423, f"تم قفل الحساب لمدة {LOCK_MINUTES} دقيقة بسبب تكرار محاولات الدخول الفاشلة")
            self.db.execute(
                "UPDATE employees SET failed_attempts = ?, updated_at = ? WHERE id = ?",
                (failed, now_str(), row["id"]),
            )
            log(self.db.conn, _employee_public(row), "login_failed", table_name="employees",
                reason="كلمة مرور خاطئة", machine=self.machine_name, app=self.app_name)
            self.db.commit()
            remaining = MAX_FAILED_ATTEMPTS - failed
            raise ServiceError(401, f"كلمة المرور غير صحيحة. متبقٍ {remaining} محاولات قبل قفل الحساب")

        self.db.execute(
            """UPDATE employees SET failed_attempts = 0, locked_until = NULL,
               last_login_at = ?, updated_at = ? WHERE id = ?""",
            (now_str(), now_str(), row["id"]),
        )
        # إعادة تجزئة كلمة المرور تلقائيًا إذا كانت بمعايير Argon2 قديمة
        if needs_rehash(row["password_hash"]):
            with contextlib.suppress(Exception):  # فشل الترقية لا يمنع الدخول
                self.db.execute(
                    "UPDATE employees SET password_hash = ?, updated_at = ? WHERE id = ?",
                    (hash_password(password), now_str(), row["id"]),
                )
        self.employee = _employee_public(row)
        log(self.db.conn, self.employee, "login", table_name="employees",
            reason="تسجيل دخول ناجح", machine=self.machine_name, app=self.app_name)
        self.db.commit()
        return {
            "employee": self.employee,
            "must_change": bool(row["must_change"]),
            "registry": REGISTRY_INFO,
        }

    def logout(self) -> None:
        if self.employee is not None:
            log(self.db.conn, self.employee, "logout", table_name="employees",
                reason="تسجيل خروج", machine=self.machine_name, app=self.app_name)
            self.db.commit()
            self.employee = None

    def change_password(self, current_password: str, new_password: str) -> None:
        if self.employee is None:
            raise ServiceError(401, "انتهت الجلسة — سجّل الدخول من جديد")
        row = self.db.one("SELECT * FROM employees WHERE id = ?", (self.employee["id"],))
        if row is None or not verify_password(row["password_hash"], current_password or ""):
            log(self.db.conn, self.employee, "permission_denied", table_name="employees",
                reason="محاولة تغيير كلمة مرور بكلمة مرور حالية خاطئة",
                machine=self.machine_name, app=self.app_name)
            self.db.commit()
            raise ServiceError(400, "كلمة المرور الحالية غير صحيحة")
        errors = validate_password(
            new_password or "",
            username=self.employee["username"],
            full_name=self.employee["full_name"],
        )
        if errors:
            raise ServiceError(422, " ".join(errors))
        self.db.execute(
            "UPDATE employees SET password_hash = ?, must_change = 0, updated_at = ? WHERE id = ?",
            (hash_password(new_password), now_str(), row["id"]),
        )
        log(self.db.conn, self.employee, "password_change", table_name="employees",
            reason="تغيير كلمة المرور", machine=self.machine_name, app=self.app_name)
        self.db.commit()
        self.employee = _employee_public(
            self.db.one("SELECT * FROM employees WHERE id = ?", (row["id"],))
        )

    # ------------------------------------------------------------ المتاجر
    def next_store_number(self) -> int:
        return stores.next_store_number(self)

    def suggest(self, field: str, term: str) -> list[str]:
        """اقتراحات تلقائية لاسم المالك/المستثمر أو قيمة حقل من السجلات السابقة."""
        allowed = {
            "owner": "owner", "investors": "investors", "neighborhood": "neighborhood",
            "street": "street", "building": "building", "owner_doc_authority": "owner_doc_authority",
        }
        column = allowed.get(field)
        if not column:
            return []
        term = str(term or "").strip()
        params = [f"%{term}%"] if term else []
        where = f"WHERE {column} != '' AND {column} LIKE ?" if term else f"WHERE {column} != ''"
        rows = self.db.query(
            f"SELECT DISTINCT {column} AS value FROM stores {where} ORDER BY value ASC LIMIT 20",
            params,
        )
        return [row["value"] for row in rows if row["value"]]

    def search_stores(self, params: dict) -> dict:
        return stores.search_stores(self, params)

    def get_store(self, store_id: int, log_view: bool = True) -> dict:
        return stores.get_store(self, store_id, log_view=log_view)

    def duplicate_check(self, payload: dict) -> dict:
        return stores.duplicate_check(self, payload)

    def create_store(self, payload: dict) -> dict:
        return stores.create_store(self, payload)

    def update_store(self, store_id: int, payload: dict) -> dict:
        return stores.update_store(self, store_id, payload)

    def deactivate_store(self, store_id: int, reason: str) -> dict:
        return stores.deactivate_store(self, store_id, reason)

    def store_audit(self, store_id: int) -> dict:
        return stores.store_timeline(self, store_id)

    def store_corrections(self, store_id: int) -> dict:
        return corrections.for_store(self, store_id)

    def export_search(self, filters: dict, fmt: str = "xlsx") -> bytes:
        rows = stores.list_for_export(self, filters)
        log(self.db.conn, self.employee, "export", table_name="stores",
            reason=f"تصدير نتائج البحث ({len(rows)} سجلًا)",
            machine=self.machine_name, app=self.app_name)
        log_access(self.db.conn, self.employee, "export_search", target_type="store",
                   registry_id=REGISTRY_ID, machine=self.machine_name, app=self.app_name)
        self.db.commit()
        if fmt == "csv":
            return exporter.build_stores_csv(rows)
        return exporter.build_stores_workbook(rows)

    # ------------------------------------------------------------ قوائم القيم
    def value_list(self, key: str) -> list[dict]:
        return value_lists.values(self.db, key)

    def value_lists_summary(self) -> list[dict]:
        return value_lists.lists_summary(self.db)

    def create_list_value(self, key: str, value: str, label: str = "") -> dict:
        return value_lists.create_value(self, key, value, label)

    def update_list_value(self, value_id: int, **fields) -> dict:
        return value_lists.update_value(self, value_id, **fields)

    def deactivate_list_value(self, value_id: int) -> dict:
        return value_lists.deactivate_value(self, value_id)

    # ------------------------------------------------------------ المرفقات
    def attachments(self, store_id: int) -> list[dict]:
        return attachments.list_attachments(self, store_id)

    def add_attachment(self, store_id: int, file) -> dict:
        return attachments.add_attachment(self, store_id, file)

    def delete_attachment(self, attachment_id: int) -> dict:
        return attachments.delete_attachment(self, attachment_id)

    def resolve_attachment(self, attachment_id: int):
        return attachments.resolve_attachment(self, attachment_id)

    # ------------------------------------------------------------ الإجراءات القانونية
    def legal_actions(self, store_id: int) -> list[dict]:
        return legal_actions.list_actions(self, store_id)

    def add_legal_action(self, store_id: int, payload: dict) -> dict:
        return legal_actions.add_action(self, store_id, payload)

    def delete_legal_action(self, action_id: int) -> dict:
        return legal_actions.delete_action(self, action_id)

    # ------------------------------------------------------------ السجلات
    def audit(self, params: dict) -> dict:
        ensure(self, "view_audit")
        scope = audit_scope(self.employee["role"])
        page = max(1, int(params.get("page") or 1))
        page_size = min(100, max(1, int(params.get("page_size") or 20)))
        where, sql_params = build_filters(params)
        if scope == "own":
            where.append("employee_id = ?")
            sql_params.append(self.employee["id"])
        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        total = self.db.scalar(f"SELECT COUNT(*) FROM audit_log {where_sql}", sql_params)
        rows = self.db.query(
            f"SELECT * FROM audit_log {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
            [*sql_params, page_size, (page - 1) * page_size],
        )
        log_access(self.db.conn, self.employee, "view_audit", target_type="audit",
                   registry_id=REGISTRY_ID, machine=self.machine_name, app=self.app_name)
        self.db.commit()
        return {
            "items": rows,
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": max(1, (total + page_size - 1) // page_size),
        }

    def export_audit(self, params: dict, fmt: str = "xlsx") -> bytes:
        from .config import MAX_EXPORT_ROWS

        ensure(self, "export_audit")
        scope = audit_scope(self.employee["role"])
        where, sql_params = build_filters(params)
        if scope == "own":
            where.append("employee_id = ?")
            sql_params.append(self.employee["id"])
        where_sql = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.query(
            f"SELECT * FROM audit_log {where_sql} ORDER BY id DESC LIMIT ?",
            [*sql_params, MAX_EXPORT_ROWS],
        )
        log(self.db.conn, self.employee, "export", table_name="audit_log",
            reason=f"تصدير سجل التغييرات ({len(rows)} سطرًا)",
            machine=self.machine_name, app=self.app_name)
        log_access(self.db.conn, self.employee, "export_audit", target_type="audit",
                   registry_id=REGISTRY_ID, machine=self.machine_name, app=self.app_name)
        self.db.commit()
        if fmt == "csv":
            return exporter.build_audit_csv(rows)
        return exporter.build_audit_workbook(rows)

    # ------------------------------------------------------------ التصحيح
    def correction_requests(self, status: str = "pending") -> dict:
        return corrections.list_requests(self, status)

    def create_correction(self, payload: dict) -> dict:
        return corrections.create_request(self, payload)

    def approve_correction(self, request_id: int, note: str = "") -> dict:
        return corrections.approve_request(self, request_id, note)

    def reject_correction(self, request_id: int, note: str = "") -> dict:
        return corrections.reject_request(self, request_id, note)

    # ------------------------------------------------------------ الموظفون
    def employees_list(self) -> dict:
        return employees.list_employees(self)

    def create_employee(self, payload: dict) -> dict:
        return employees.create_employee(self, payload)

    def employee_action(self, target_id: int, action: str, payload: dict | None = None) -> dict:
        payload = payload or {}
        if action == "activate":
            return employees.set_active(self, target_id, True)
        if action == "deactivate":
            return employees.set_active(self, target_id, False)
        if action == "reset-password":
            return employees.reset_password(self, target_id, payload.get("new_password", ""))
        if action == "force-change":
            return employees.force_change(self, target_id)
        if action == "unlock":
            return employees.unlock(self, target_id)
        raise ServiceError(422, "عملية غير معروفة")

    def employee_activity(self, target_id: int) -> dict:
        return employees.employee_activity(self, target_id)

    # ------------------------------------------------------------ التقارير
    def report_summary(self) -> dict:
        ensure(self, "view_reports")
        log_access(self.db.conn, self.employee, "view_report", target_type="report",
                   machine=self.machine_name, app=self.app_name)
        self.db.commit()
        # استعلام واحد لكل الإحصاءات المجمّعة بدل عشرة استعلامات منفصلة
        totals = self.db.one(
            """SELECT COUNT(*) AS total,
                      SUM(is_active = 1) AS active,
                      SUM(seizure_norm != '') AS seizure,
                      SUM(insurance_norm != '') AS insurance,
                      SUM(benefit_norm != '') AS benefit,
                      SUM(lawsuit_indicators_norm != '') AS lawsuit,
                      SUM(other_flags_norm != '') AS other,
                      SUM(insurance_norm = '' AND benefit_norm = '' AND seizure_norm = ''
                          AND lawsuit_indicators_norm = '' AND other_flags_norm = '') AS none_flags
               FROM stores"""
        ) or {}
        total = int(totals.get("total") or 0)
        active = int(totals.get("active") or 0)
        by_type_rows = self.db.query(
            "SELECT COALESCE(NULLIF(store_type, ''), 'غير محدد') AS t, COUNT(*) AS c "
            "FROM stores GROUP BY t"
        )
        by_folder_rows = self.db.query(
            """SELECT COALESCE(NULLIF(folder, ''), 'غير محدد') AS f, COUNT(*) AS c
               FROM stores GROUP BY f ORDER BY c DESC, f ASC LIMIT 12"""
        )
        by_governorate_rows = self.db.query(
            """SELECT COALESCE(NULLIF(governorate, ''), 'غير محدد') AS g, COUNT(*) AS c
               FROM stores GROUP BY g ORDER BY c DESC, g ASC LIMIT 8"""
        )
        monthly_rows = self.db.query(
            """SELECT substr(created_at, 1, 7) AS ym, COUNT(*) AS c
               FROM stores
               WHERE created_at >= date('now', 'localtime', '-11 months', 'start of month')
               GROUP BY ym ORDER BY ym ASC"""
        )
        return {
            "total_stores": total,
            "active_stores": active,
            "inactive_stores": total - active,
            "by_store_type": {row["t"]: row["c"] for row in by_type_rows},
            "by_folder": {row["f"]: row["c"] for row in by_folder_rows},
            "by_governorate": {row["g"]: row["c"] for row in by_governorate_rows},
            "monthly": [
                {"month": row["ym"], "count": row["c"]} for row in monthly_rows
            ],
            "flags": {
                "seizure": int(totals.get("seizure") or 0),
                "insurance": int(totals.get("insurance") or 0),
                "benefit": int(totals.get("benefit") or 0),
                "lawsuit": int(totals.get("lawsuit") or 0),
                "other": int(totals.get("other") or 0),
                "none": int(totals.get("none_flags") or 0),
            },
            "employees": self.db.scalar("SELECT COUNT(*) FROM employees") or 0,
            "pending_corrections": self.db.scalar(
                "SELECT COUNT(*) FROM correction_requests WHERE status = 'pending'"
            ) or 0,
        }

    def report_created(self, date_from: str, date_to: str) -> dict:
        ensure(self, "view_reports")
        end = date_to + " 23:59:59" if len(date_to) == 10 else date_to
        count = self.db.scalar(
            "SELECT COUNT(*) FROM stores WHERE created_at >= ? AND created_at <= ?",
            (date_from, end),
        ) or 0
        return {"count": count}

    def report_employee_activity(self) -> dict:
        ensure(self, "view_reports")
        rows = self.db.query(
            """SELECT employee_name, action, COUNT(*) AS c FROM audit_log
               GROUP BY employee_name, action ORDER BY employee_name ASC"""
        )
        return {"items": [{"employee_name": r["employee_name"], "action": r["action"], "count": r["c"]} for r in rows]}

    def report_login_log(self) -> dict:
        ensure(self, "manage_employees")
        rows = self.db.query(
            """SELECT * FROM audit_log WHERE action IN ('login', 'login_failed', 'logout')
               ORDER BY id DESC LIMIT 500"""
        )
        return {"items": rows}

    def report_rejected(self) -> dict:
        ensure(self, "view_audit")
        rows = self.db.query(
            """SELECT * FROM audit_log WHERE action IN
               ('blocked_delete', 'blocked_identity_edit', 'blocked_duplicate',
                'permission_denied', 'login_failed')
               ORDER BY id DESC LIMIT 500"""
        )
        return {"items": rows}

    # ------------------------------------------------------------ الاستيراد والنسخ
    def import_xlsx(self, path: str) -> dict:
        return importer.import_workbook(self, path)

    def save_template(self, path: str) -> str:
        return importer.create_template(path)

    def backup(self, folder: str, keep: int | None = None) -> Path:
        """إنشاء نسخة احتياطية مع حذف النسخ القديمة تجاوز العدد المحفوظ."""
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target = folder / f"sejel_{stamp}.db"
        # تفادي التزاحم عند إنشاء أكثر من نسخة في نفس الثانية
        sequence = 1
        while target.exists():
            target = folder / f"sejel_{stamp}_{sequence}.db"
            sequence += 1
        self.db.backup_to(target)
        removed = self._cleanup_backups(folder, keep)
        reason = f"نسخة احتياطية: {target.name}"
        if removed:
            reason += f" — حُذفت {removed} نسخة قديمة تجاوز الحد المحفوظ"
        # فعل backup متاح بعد ترقية قيد سجل التغييرات، وإلا يُسجَّل كـ export
        action = "backup" if getattr(self.db, "audit_supports_backup", True) else "export"
        log(self.db.conn, self.employee, action, table_name="stores",
            reason=reason, machine=self.machine_name, app=self.app_name,
            details={"file": target.name, "removed_old": removed})
        self.db.commit()
        try:
            with open(folder / "backup.log", "a", encoding="utf-8") as handle:
                handle.write(
                    f"{now_str()}\t{target}\t{target.stat().st_size} bytes\t"
                    f"removed_old={removed}\n"
                )
        except OSError:
            pass
        return target

    def _cleanup_backups(self, folder: Path, keep: int | None) -> int:
        """حذف أقدم النسخ عند تجاوز العدد المحفوظ (افتراضيًا 20)."""
        if keep is None:
            keep = 20
        keep = max(1, int(keep))
        backups = sorted(
            (path for path in folder.glob("sejel_*.db") if path.is_file()),
            key=lambda path: path.stat().st_mtime,
            reverse=True,
        )
        removed = 0
        for stale in backups[keep:]:
            try:
                stale.unlink()
                removed += 1
            except OSError:
                pass
        return removed
