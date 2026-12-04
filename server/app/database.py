"""إدارة محرك SQLite: WAL، مهلة انتظار، أقفال الكتابة، وتهيئة المخطط."""
from __future__ import annotations

import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker

from . import config

Base = declarative_base()

engine: Engine | None = None
SessionLocal: sessionmaker | None = None

# قفل كتابة واحد داخل الخادم لمنع تصادم المعاملات الكتابية
write_lock = threading.Lock()


def _apply_pragmas(dbapi_connection, connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=15000")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def init_db(db_path: str | Path | None = None) -> Engine:
    """إنشاء المحرك وضبط WAL. يمكن استدعاؤها مرة واحدة عند الإقلاع."""
    global engine, SessionLocal

    path = Path(db_path) if db_path else Path(config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        f"sqlite:///{path}",
        connect_args={"check_same_thread": False, "timeout": 15},
        pool_pre_ping=True,
        future=True,
    )
    event.listen(engine, "connect", _apply_pragmas)
    SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)
    return engine


def _sql_file(name: str) -> str:
    return (config.DATABASE_DIR / name).read_text(encoding="utf-8")


def init_schema() -> None:
    """تنفيذ schema ثم indexes ثم triggers (الترتيب مهم)."""
    if engine is None:
        raise RuntimeError("init_db must be called before init_schema")
    raw = engine.raw_connection()
    try:
        raw.executescript(_sql_file("schema.sql"))
        raw.executescript(_sql_file("indexes.sql"))
        raw.executescript(_sql_file("triggers.sql"))
        raw.commit()
    finally:
        raw.close()


def get_db() -> Iterator:
    if SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def write_session() -> Iterator:
    """جلسة كتابة متسلسلة: قفل داخلي + معاملة واحدة."""
    if SessionLocal is None:
        raise RuntimeError("Database is not initialized")
    with write_lock:
        db = SessionLocal()
        try:
            with db.begin():
                yield db
        finally:
            db.close()


def check_wal() -> bool:
    """التحقق من أن وضع WAL مفعّل (للاختبارات)."""
    with engine.connect() as conn:
        mode = conn.execute(text("PRAGMA journal_mode")).scalar()
        return str(mode).lower() == "wal"
