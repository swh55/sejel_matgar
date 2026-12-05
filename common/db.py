"""الاتصال بقاعدة SQLite: WAL، مهلة انتظار، معاملات كتابة، تهيئة المخطط."""
from __future__ import annotations

import sqlite3
import sys
import threading
from contextlib import contextmanager
from pathlib import Path

from .config import ROOT
from .errors import DBError

SCHEMA_FILES = ("schema.sql", "indexes.sql", "triggers.sql")


def sql_dir() -> Path:
    """مجلد ملفات SQL — يعمل من المصدر ومن داخل ملف EXE."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
        return base / "database"
    return ROOT / "database"


class Database:
    """اتصال واحد لكل تطبيق مع قفل داخلي و معاملات كتابة ذرّية."""

    def __init__(self, path):
        self.path = Path(path)
        self.conn: sqlite3.Connection | None = None
        self.wal = False
        self._lock = threading.RLock()

    @property
    def exists(self) -> bool:
        return self.path.exists()

    def open(self, create: bool = False) -> Database:
        if not self.path.exists():
            if not create:
                raise DBError(f"ملف قاعدة البيانات غير موجود:\n{self.path}")
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path), timeout=15, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA busy_timeout=15000")
        self.conn.execute("PRAGMA foreign_keys=ON")
        try:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            self.wal = True
        except sqlite3.DatabaseError:
            try:
                self.conn.execute("PRAGMA journal_mode=TRUNCATE")
                self.wal = False
            except sqlite3.DatabaseError as exc:
                self.close()
                raise DBError("الملف المحدد ليس قاعدة بيانات SQLite صالحة") from exc
        # ضبط الأداء: ذاكرة صفحات أكبر وجداول مؤقتة في الذاكرة
        try:
            self.conn.execute("PRAGMA cache_size=-8000")  # ‏8 ميجابايت
            self.conn.execute("PRAGMA temp_store=MEMORY")
            self.conn.execute("PRAGMA mmap_size=134217728")  # ‏128 ميجابايت
        except sqlite3.DatabaseError:
            pass  # بعض الأنظمة/الملفات لا تدعم mmap — نتابع بالإعدادات الافتراضية
        try:
            if create or not self.has_tables():
                self.init_schema()
            from .migrations import ensure_schema
            ensure_schema(self)
        except sqlite3.DatabaseError as exc:
            self.close()
            raise DBError("تعذّر تهيئة قاعدة البيانات") from exc
        return self

    def has_tables(self) -> bool:
        row = self.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='employees'"
        ).fetchone()
        return row is not None

    def init_schema(self) -> None:
        for name in SCHEMA_FILES:
            sql = (sql_dir() / name).read_text(encoding="utf-8")
            self.conn.executescript(sql)
        self.conn.commit()

    # ---------- قراءة ----------
    def query(self, sql: str, params=()) -> list[dict]:
        with self._lock:
            rows = self.conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def one(self, sql: str, params=()):
        with self._lock:
            row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    def scalar(self, sql: str, params=()):
        with self._lock:
            row = self.conn.execute(sql, params).fetchone()
        return row[0] if row else None

    # ---------- كتابة ----------
    def execute(self, sql: str, params=()):
        with self._lock:
            cursor = self.conn.execute(sql, params)
            self.conn.commit()
        return cursor

    def commit(self) -> None:
        with self._lock:
            self.conn.commit()

    def rollback(self) -> None:
        with self._lock:
            self.conn.rollback()

    @contextmanager
    def write(self):
        """معاملة كتابة ذرّية واحدة: BEGIN IMMEDIATE ... COMMIT."""
        with self._lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
                self.conn.commit()
            except BaseException:
                self.conn.rollback()
                raise

    # ---------- نسخ احتياطي ----------
    def optimize(self) -> None:
        """تحديث إحصاءات المخطط لتحسين خطط الاستعلام (PRAGMA optimize)."""
        import contextlib

        with self._lock, contextlib.suppress(sqlite3.DatabaseError):
            self.conn.execute("PRAGMA optimize")

    def backup_to(self, target) -> Path:
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        self.optimize()
        destination = sqlite3.connect(str(target))
        try:
            with self._lock:
                self.conn.backup(destination)
            check = destination.execute("PRAGMA integrity_check").fetchone()[0]
            if check != "ok":
                raise DBError("فشل فحص سلامة النسخة الاحتياطية")
        finally:
            destination.close()
        return target

    def close(self) -> None:
        if self.conn is not None:
            try:
                self.conn.close()
            finally:
                self.conn = None
