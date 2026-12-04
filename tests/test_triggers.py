from __future__ import annotations

import pytest
from sqlalchemy import text

from server.app import database


def _engine():
    return database.engine


def _store_id(number: int = 1007) -> int:
    with _engine().connect() as conn:
        return conn.execute(text("SELECT id FROM stores WHERE store_number = :n"), {"n": number}).scalar_one()


def test_delete_store_is_blocked_by_trigger():
    with pytest.raises(Exception) as exc:
        with _engine().begin() as conn:
            conn.execute(text("DELETE FROM stores WHERE id = :id"), {"id": _store_id()})
    assert "يمنع حذف" in str(exc.value)


def test_update_address_without_grant_is_blocked():
    with pytest.raises(Exception) as exc:
        with _engine().begin() as conn:
            conn.execute(text("UPDATE stores SET address = 'عنوان جديد' WHERE id = :id"), {"id": _store_id()})
    assert "يمنع تعديل" in str(exc.value)


def test_update_store_number_is_blocked():
    with pytest.raises(Exception):
        with _engine().begin() as conn:
            conn.execute(text("UPDATE stores SET store_number = 999999 WHERE id = :id"), {"id": _store_id()})


@pytest.mark.parametrize("field,value", [
    ("real_estate_area", "منطقة جديدة"),
    ("minutes_number", "99999"),
    ("plot", "999"),
    ("shop_number", "999"),
])
def test_update_identity_fields_is_blocked(field, value):
    with pytest.raises(Exception):
        with _engine().begin() as conn:
            conn.execute(text(f"UPDATE stores SET {field} = :v WHERE id = :id"), {"v": value, "id": _store_id()})


def test_unique_store_number_constraint():
    with pytest.raises(Exception) as exc:
        with _engine().begin() as conn:
            conn.execute(text(
                "INSERT INTO stores (store_number, address, created_by) VALUES (1007, 'عنوان مكرر', 1)"
            ))
    assert "UNIQUE" in str(exc.value).upper()


def test_unique_fingerprint_partial_index():
    with _engine().begin() as conn:
        conn.execute(text(
            "INSERT INTO stores (store_number, address, created_by, location_fingerprint) "
            "VALUES (6001, 'عنوان 1', 1, 'same-fingerprint')"
        ))
    with pytest.raises(Exception) as exc:
        with _engine().begin() as conn:
            conn.execute(text(
                "INSERT INTO stores (store_number, address, created_by, location_fingerprint) "
                "VALUES (6002, 'عنوان 2', 1, 'same-fingerprint')"
            ))
    assert "UNIQUE" in str(exc.value).upper()


def test_audit_log_is_append_only():
    with _engine().begin() as conn:
        conn.execute(text(
            "INSERT INTO audit_log (employee_name, action, table_name) VALUES ('اختبار', 'update', 'stores')"
        ))
    audit_id = None
    with _engine().connect() as conn:
        audit_id = conn.execute(text("SELECT MAX(id) FROM audit_log")).scalar_one()

    with pytest.raises(Exception):
        with _engine().begin() as conn:
            conn.execute(text("UPDATE audit_log SET reason = 'تعديل' WHERE id = :id"), {"id": audit_id})
    with pytest.raises(Exception):
        with _engine().begin() as conn:
            conn.execute(text("DELETE FROM audit_log WHERE id = :id"), {"id": audit_id})


def test_access_log_is_append_only():
    with _engine().begin() as conn:
        conn.execute(text(
            "INSERT INTO access_log (employee_name, action) VALUES ('اختبار', 'view_store')"
        ))
    with _engine().connect() as conn:
        access_id = conn.execute(text("SELECT MAX(id) FROM access_log")).scalar_one()
    with pytest.raises(Exception):
        with _engine().begin() as conn:
            conn.execute(text("UPDATE access_log SET user_agent = 'x' WHERE id = :id"), {"id": access_id})
    with pytest.raises(Exception):
        with _engine().begin() as conn:
            conn.execute(text("DELETE FROM access_log WHERE id = :id"), {"id": access_id})


def test_wal_and_busy_timeout():
    with _engine().connect() as conn:
        mode = conn.execute(text("PRAGMA journal_mode")).scalar()
        timeout = conn.execute(text("PRAGMA busy_timeout")).scalar()
    assert str(mode).lower() == "wal"
    assert int(timeout) == 15000
