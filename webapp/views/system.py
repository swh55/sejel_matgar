"""النسخ الاحتياطي ومعلومات النظام."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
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
    )


@bp.route("/backup/create", methods=["POST"])
@permission_required("manage_employees")
def create_backup():
    folder = (request.form.get("folder") or "").strip() or str(backup_dir())
    target = get_service().backup(folder)
    flash(f"تم إنشاء النسخة الاحتياطية: {target.name}", "success")
    return redirect(url_for("system.backup"))


@bp.route("/backup/download/<path:name>")
@permission_required("manage_employees")
def download(name: str):
    safe = Path(name).name
    target = (backup_dir() / safe).resolve()
    if target.parent != backup_dir().resolve() or not target.exists():
        from flask import abort

        abort(404)
    return send_file(
        str(target),
        as_attachment=True,
        download_name=safe,
        mimetype="application/octet-stream",
    )
