"""نماذج قاعدة البيانات — تطابق database/schema.sql حرفيًا."""
from __future__ import annotations

from sqlalchemy import Column, Integer, Text

from .database import Base


class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(Text, unique=True, nullable=False)
    full_name = Column(Text, nullable=False)
    role = Column(Text, nullable=False)
    password_hash = Column(Text, nullable=False)
    must_change = Column(Integer, nullable=False, default=1)
    is_active = Column(Integer, nullable=False, default=1)
    failed_attempts = Column(Integer, nullable=False, default=0)
    locked_until = Column(Text)
    last_login_at = Column(Text)
    created_at = Column(Text, nullable=False)
    updated_at = Column(Text, nullable=False)


class Store(Base):
    __tablename__ = "stores"

    id = Column(Integer, primary_key=True, autoincrement=True)
    registry_id = Column(Integer, nullable=False, default=1)

    store_number = Column(Integer, nullable=False)
    address = Column(Text, nullable=False)
    real_estate_area = Column(Text, nullable=False, default="")
    minutes_number = Column(Text, nullable=False, default="")
    subdivision_number = Column(Text, nullable=False, default="")
    doors = Column(Text, nullable=False, default="")
    neighborhood = Column(Text, nullable=False, default="")
    plot = Column(Text, nullable=False, default="")
    street = Column(Text, nullable=False, default="")
    shop_number = Column(Text, nullable=False, default="")
    building = Column(Text, nullable=False, default="")

    owner = Column(Text, nullable=False, default="")
    owner_id_date = Column(Text, nullable=False, default="")
    investors = Column(Text, nullable=False, default="")
    investors_id_date = Column(Text, nullable=False, default="")

    commercial_register_number = Column(Text, nullable=False, default="")
    commercial_register_date = Column(Text, nullable=False, default="")

    insurance = Column(Text, nullable=False, default="")
    benefit = Column(Text, nullable=False, default="")
    seizure = Column(Text, nullable=False, default="")
    other_flags = Column(Text, nullable=False, default="")
    lawsuit_indicators = Column(Text, nullable=False, default="")

    folder = Column(Text, nullable=False, default="")
    store_type = Column(Text, nullable=False, default="")
    store_date = Column(Text, nullable=False, default="")
    store_elements = Column(Text, nullable=False, default="")
    store_branches = Column(Text, nullable=False, default="")
    managers_and_authorized = Column(Text, nullable=False, default="")
    notes = Column(Text, nullable=False, default="")
    governorate = Column(Text, nullable=False, default="")

    location_fingerprint = Column(Text, nullable=False, default="")
    address_norm = Column(Text, nullable=False, default="")
    owner_norm = Column(Text, nullable=False, default="")
    investors_norm = Column(Text, nullable=False, default="")
    commercial_register_number_norm = Column(Text, nullable=False, default="")
    notes_norm = Column(Text, nullable=False, default="")
    lawsuit_indicators_norm = Column(Text, nullable=False, default="")
    other_flags_norm = Column(Text, nullable=False, default="")
    seizure_norm = Column(Text, nullable=False, default="")
    insurance_norm = Column(Text, nullable=False, default="")
    benefit_norm = Column(Text, nullable=False, default="")

    created_by = Column(Integer, nullable=False)
    is_active = Column(Integer, nullable=False, default=1)
    deactivated_reason = Column(Text)
    deactivated_by = Column(Integer)
    deactivated_at = Column(Text)
    created_at = Column(Text, nullable=False)
    updated_at = Column(Text, nullable=False)
    row_version = Column(Integer, nullable=False, default=1)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    occurred_at = Column(Text, nullable=False)
    employee_id = Column(Integer)
    employee_name = Column(Text, nullable=False, default="")
    action = Column(Text, nullable=False)
    table_name = Column(Text, nullable=False, default="")
    store_id = Column(Integer)
    store_number = Column(Text)
    registry_id = Column(Integer)
    field = Column(Text)
    old_value = Column(Text)
    new_value = Column(Text)
    reason = Column(Text)
    ip_address = Column(Text)
    user_agent = Column(Text)
    details_json = Column(Text)


class AccessLog(Base):
    __tablename__ = "access_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    occurred_at = Column(Text, nullable=False)
    employee_id = Column(Integer)
    employee_name = Column(Text, nullable=False, default="")
    action = Column(Text, nullable=False)
    target_type = Column(Text, nullable=False, default="")
    target_id = Column(Integer)
    store_number = Column(Text)
    registry_id = Column(Integer)
    query_json = Column(Text)
    ip_address = Column(Text)
    user_agent = Column(Text)


class CorrectionRequest(Base):
    __tablename__ = "correction_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(Integer, nullable=False)
    store_number = Column(Text, nullable=False)
    registry_id = Column(Integer, nullable=False, default=1)
    field_name = Column(Text, nullable=False, default="address")
    old_value_snapshot = Column(Text, nullable=False, default="")
    proposed_value = Column(Text, nullable=False)
    reason = Column(Text, nullable=False)
    requested_by = Column(Integer, nullable=False)
    requested_at = Column(Text, nullable=False)
    status = Column(Text, nullable=False, default="pending")
    reviewed_by = Column(Integer)
    reviewed_at = Column(Text)
    review_note = Column(Text)


class IdentityCorrectionGrant(Base):
    __tablename__ = "identity_correction_grants"

    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(Integer, nullable=False)
    request_id = Column(Integer)
    approved_by = Column(Integer, nullable=False)
    reason = Column(Text, nullable=False, default="")
    expires_at = Column(Text, nullable=False)
    used = Column(Integer, nullable=False, default=0)
    created_at = Column(Text, nullable=False)


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    token_hash = Column(Text, unique=True, nullable=False)
    employee_id = Column(Integer, nullable=False)
    created_at = Column(Text, nullable=False)
    expires_at = Column(Text, nullable=False)
    revoked_at = Column(Text)
    ip_address = Column(Text)
    user_agent = Column(Text)


class ImportJob(Base):
    __tablename__ = "import_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    file_name = Column(Text, nullable=False)
    employee_id = Column(Integer)
    employee_name = Column(Text, nullable=False, default="")
    total_rows = Column(Integer, nullable=False, default=0)
    inserted = Column(Integer, nullable=False, default=0)
    rejected = Column(Integer, nullable=False, default=0)
    review = Column(Integer, nullable=False, default=0)
    report_path = Column(Text)
    created_at = Column(Text, nullable=False)
