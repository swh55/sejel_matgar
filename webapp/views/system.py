"""النسخ الاحتياطي ومعلومات النظام."""
from __future__ import annotations

import platform
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from ..deps import get_service, permission_required

bp = Blueprint("system", __name__, url_prefix="/system")


def backup_dir() -> Path:
    return Path(current_app.config["DATABASE_PATH"]).parent / "backups"


def _system_info() -> dict:
    """معلومات تشغيلية عامة لصفحة النظام — للمدير فقط."""
    db_path = Path(current_app.config["DATABASE_PATH"])
    service = get_service()
    health = service.health()
    return {
        "python_version": platform.python_version(),
        "platform": f"{platform.system()} {platform.release()}",
        "db_path": str(db_path),
        "db_size": db_path.stat().st_size if db_path.exists() else 0,
        "db_wal": bool(health.get("wal")),
        "stores_count": health.get("stores", 0),
        "employees_count": health.get("employees", 0),
        "backup_keep": current_app.config.get("BACKUP_KEEP", 20),
        "session_hours": max(1, int(current_app.config["PERMANENT_SESSION_LIFETIME"] // 3600)),
    }


@bp.route("/backup")
@permission_required("manage_employees")
def backup():
    folder = backup_dir()
    files = []
    if folder.exists():
        for path in sorted(folder.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True):
            stat = path.stat()
            files.append(
                {
                    "name": path.name,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
                }
            )
    return render_template(
        "system/backup.html",
        page_title="النسخ الاحتياطي",
        page_sub="نسخة آمنة من قاعدة البيانات يمكن تنزيلها أو حفظها خارج الجهاز",
        files=files,
        folder=str(folder),
        info=_system_info(),
    )


@bp.route("/backup/create", methods=["POST"])
@permission_required("manage_employees")
def create_backup():
    folder = (request.form.get("folder") or "").strip() or str(backup_dir())
    target = get_service().backup(folder, keep=current_app.config.get("BACKUP_KEEP", 20))
    flash(f"تم إنشاء النسخة الاحتياطية: {target.name}", "success")
    return redirect(url_for("system.backup"))


@bp.route("/backup/download/<path:name>")
@permission_required("manage_employees")
def download(name: str):
    safe = Path(name).name
    target = (backup_dir() / safe).resolve()
    if target.parent != backup_dir().resolve() or not target.exists():
        abort(404)
    return send_file(
        str(target),
        as_attachment=True,
        download_name=safe,
        mimetype="application/octet-stream",
    )
