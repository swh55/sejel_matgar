from __future__ import annotations

import pytest



def _conn(svc):
    return svc.db.conn


def _store_id(svc, number: int = 1007) -> int:
    return svc.db.scalar("SELECT id FROM stores WHERE store_number = ?", (number,))


def test_delete_store_is_blocked_by_trigger(svc):
    with pytest.raises(Exception) as exc:
        _conn(svc).execute("DELETE FROM stores WHERE id = ?", (_store_id(svc),))
    assert "يمنع حذف" in str(exc.value)


def test_update_address_without_grant_is_blocked(svc):
    with pytest.raises(Exception) as exc:
        _conn(svc).execute("UPDATE stores SET address = 'عنوان جديد' WHERE id = ?", (_store_id(svc),))
    assert "يمنع تعديل" in str(exc.value)


def test_update_store_number_is_blocked(svc):
    with pytest.raises(Exception):
        _conn(svc).execute("UPDATE stores SET store_number = 999999 WHERE id = ?", (_store_id(svc),))


@pytest.mark.parametrize("field,value", [
    ("real_estate_area", "منطقة جديدة"),
    ("minutes_number", "99999"),
    ("plot", "999"),
    ("shop_number", "999"),
])
def test_update_identity_fields_is_blocked(svc, field, value):
    with pytest.raises(Exception):
        _conn(svc).execute(f"UPDATE stores SET {field} = ? WHERE id = ?", (value, _store_id(svc)))


def test_unique_store_number_constraint(svc):
    with pytest.raises(Exception) as exc:
        _conn(svc).execute(
            "INSERT INTO stores (store_number, address, created_by) VALUES (1007, 'عنوان مكرر', 1)"
        )
    assert "UNIQUE" in str(exc.value).upper()


def test_unique_fingerprint_partial_index(svc):
    conn = _conn(svc)
    conn.execute(
        "INSERT INTO stores (store_number, address, created_by, location_fingerprint) "
        "VALUES (6001, 'عنوان 1', 1, 'same-fingerprint')"
    )
    conn.commit()
    with pytest.raises(Exception) as exc:
        conn.execute(
            "INSERT INTO stores (store_number, address, created_by, location_fingerprint) "
            "VALUES (6002, 'عنوان 2', 1, 'same-fingerprint')"
        )
    assert "UNIQUE" in str(exc.value).upper()


def test_audit_log_is_append_only(svc):
    conn = _conn(svc)
    conn.execute("INSERT INTO audit_log (employee_name, action, table_name) VALUES ('اختبار', 'update', 'stores')")
    conn.commit()
    audit_id = svc.db.scalar("SELECT MAX(id) FROM audit_log")
    with pytest.raises(Exception):
        conn.execute("UPDATE audit_log SET reason = 'تعديل' WHERE id = ?", (audit_id,))
    with pytest.raises(Exception):
        conn.execute("DELETE FROM audit_log WHERE id = ?", (audit_id,))


def test_access_log_is_append_only(svc):
    conn = _conn(svc)
    conn.execute("INSERT INTO access_log (employee_name, action) VALUES ('اختبار', 'view_store')")
    conn.commit()
    access_id = svc.db.scalar("SELECT MAX(id) FROM access_log")
    with pytest.raises(Exception):
        conn.execute("UPDATE access_log SET machine_name = 'x' WHERE id = ?", (access_id,))
    with pytest.raises(Exception):
        conn.execute("DELETE FROM access_log WHERE id = ?", (access_id,))


def test_employees_cannot_be_deleted(svc):
    with pytest.raises(Exception):
        _conn(svc).execute("DELETE FROM employees WHERE id = 1")


def test_wal_and_busy_timeout(svc):
    conn = _conn(svc)
    assert str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower() == "wal"
    assert int(conn.execute("PRAGMA busy_timeout").fetchone()[0]) == 15000
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
