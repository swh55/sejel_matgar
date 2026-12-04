"""مسارات الاستيراد من XLSX."""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse

from .. import config
from ..auth import get_current_employee
from ..permissions import ensure
from ..services import import_service

router = APIRouter(prefix="/api/import", tags=["الاستيراد"])


@router.get("/template")
def template(request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "view_reports", request.state.db, request)
    path = config.SAMPLE_DIR / "import_template.xlsx"
    if not path.exists():
        import_service.create_template(path)
    return FileResponse(
        path,
        filename="import_template.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.post("/xlsx")
def import_xlsx(request: Request, file: UploadFile = File(...), employee=Depends(get_current_employee)):
    ensure(employee, "import_data", request.state.db, request)
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail="الملف يجب أن يكون بصيغة XLSX")
    upload_dir = config.IMPORT_DIR / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    suffix = Path(file.filename).suffix.lower()
    saved = upload_dir / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{Path(file.filename).stem}{suffix}"
    with saved.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return import_service.import_workbook(saved, employee.id, employee.full_name, request)


@router.get("/reports/{filename}")
def download_report(filename: str, request: Request, employee=Depends(get_current_employee)):
    ensure(employee, "import_data", request.state.db, request)
    target = (config.IMPORT_DIR / Path(filename).name).resolve()
    if not str(target).startswith(str(config.IMPORT_DIR.resolve())) or not target.exists():
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="التقرير غير موجود")
    return FileResponse(target, filename=target.name, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
