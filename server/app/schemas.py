"""مخططات Pydantic للتحقق من مدخلات API."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    # تجاهل الحقول غير المعروفة (مثل location_fingerprint) لحماية النظام
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=False)


class LoginRequest(StrictModel):
    username: str
    password: str


class PasswordChangeRequest(StrictModel):
    current_password: str
    new_password: str


class StoreCreate(StrictModel):
    store_number: str | int
    address: str
    real_estate_area: str = ""
    minutes_number: str = ""
    subdivision_number: str = ""
    doors: str = ""
    neighborhood: str = ""
    plot: str = ""
    street: str = ""
    shop_number: str = ""
    building: str = ""

    owner: str = ""
    owner_id_date: str = ""
    investors: str = ""
    investors_id_date: str = ""
    commercial_register_number: str = ""
    commercial_register_date: str = ""

    insurance: str = ""
    benefit: str = ""
    seizure: str = ""
    other_flags: str = ""
    lawsuit_indicators: str = ""

    folder: str = ""
    store_type: str = ""
    store_date: str = ""
    store_elements: str = ""
    store_branches: str = ""
    managers_and_authorized: str = ""
    notes: str = ""
    governorate: str = ""

    # تجاوز التطابق الجزئي (للمدير/المشرف فقط) مع سبب إلزامي
    override_reason: str = ""


class StoreUpdate(StrictModel):
    model_config = ConfigDict(extra="allow", str_strip_whitespace=False)

    expected_row_version: int
    owner: str | None = None
    owner_id_date: str | None = None
    investors: str | None = None
    investors_id_date: str | None = None
    commercial_register_number: str | None = None
    commercial_register_date: str | None = None
    insurance: str | None = None
    benefit: str | None = None
    seizure: str | None = None
    other_flags: str | None = None
    lawsuit_indicators: str | None = None
    folder: str | None = None
    store_type: str | None = None
    store_date: str | None = None
    store_elements: str | None = None
    store_branches: str | None = None
    managers_and_authorized: str | None = None
    notes: str | None = None
    governorate: str | None = None
    reason: str = ""


class DeactivateRequest(StrictModel):
    reason: str = Field(min_length=3)


class CorrectionRequestCreate(StrictModel):
    store_id: int
    field_name: str = "address"
    proposed_value: str = Field(min_length=1)
    reason: str = Field(min_length=3)


class CorrectionReviewRequest(StrictModel):
    note: str = ""


class EmployeeCreate(StrictModel):
    username: str = Field(min_length=3)
    full_name: str = Field(min_length=3)
    role: str
    password: str = ""


class PasswordResetRequest(StrictModel):
    new_password: str = ""


class ImportResult(StrictModel):
    file_name: str
    total_rows: int
    inserted: int
    rejected: int
    review: int
    errors: list[str]
    report_path: str = ""
