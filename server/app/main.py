"""نقطة دخول الخادم المركزي — نظام سجل المتجر."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from . import config, database, models
from .api import (
    audit_routes,
    auth_routes,
    corrections_routes,
    employees_routes,
    import_routes,
    reports_routes,
    stores_routes,
)
from .services import audit_service
from .utils.security import hash_token, now_str, token_is_well_formed


@asynccontextmanager
async def lifespan(app: FastAPI):
    if database.engine is None:
        database.init_db()
        database.init_schema()
    yield


app = FastAPI(
    title=config.APP_NAME,
    version=config.APP_VERSION,
    description="خادم مركزي لشبكة محلية — SQLite WAL — صلاحيات وسجل تغييرات",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth_routes.router,
    stores_routes.router,
    audit_routes.router,
    corrections_routes.router,
    employees_routes.router,
    reports_routes.router,
    import_routes.router,
):
    app.include_router(router)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "detail": "تحقق من الحقول المطلوبة",
            "errors": [{"loc": list(e.get("loc", [])), "msg": e.get("msg", "")} for e in exc.errors()],
        },
    )


def _log_blocked_delete(request: Request) -> None:
    if database.SessionLocal is None:
        return
    db = database.SessionLocal()
    try:
        employee = None
        auth = request.headers.get("authorization", "")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        if token and token_is_well_formed(token):
            session = (
                db.query(models.Session)
                .filter(models.Session.token_hash == hash_token(token))
                .first()
            )
            if session and session.revoked_at is None:
                employee = db.query(models.Employee).filter(models.Employee.id == session.employee_id).first()
        store_id = request.url.path.rstrip("/").split("/")[-1]
        audit_service.log(
            db, employee, "blocked_delete", table_name="stores",
            store_id=int(store_id) if store_id.isdigit() else None,
            reason="محاولة حذف متجر — العملية مرفوضة نهائيًا", request=request,
        )
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


@app.middleware("http")
async def block_store_delete(request: Request, call_next):
    """لا يوجد مسار لحذف المتاجر؛ أي طلب DELETE يُرفض ويُسجّل."""
    if request.method == "DELETE" and request.url.path.startswith("/api/stores/"):
        await run_in_threadpool(_log_blocked_delete, request)
        return JSONResponse(
            status_code=403,
            content={"detail": "يمنع حذف سجل المتجر نهائيًا — المتجر عنصر واقعي ثابت"},
        )
    return await call_next(request)


@app.get("/api/health")
def health():
    wal = False
    try:
        wal = database.check_wal()
    except Exception:
        wal = False
    return {
        "status": "ok",
        "app": config.APP_NAME,
        "version": config.APP_VERSION,
        "registry": {"id": config.REGISTRY_ID, "name": config.REGISTRY_NAME},
        "wal_mode": wal,
        "time": now_str(),
    }
