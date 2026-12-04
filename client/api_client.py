"""عميل API موحّد: مصادقة، طلبات، رفع ملفات، تنزيل تصدير."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

_BUNDLED_CONFIG = Path(__file__).resolve().parent / "config"
if getattr(sys, "frozen", False):
    CONFIG_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / "SejelMatgar"
else:
    CONFIG_DIR = _BUNDLED_CONFIG
CONFIG_FILE = CONFIG_DIR / "client_config.json"
EXAMPLE_FILE = _BUNDLED_CONFIG / "client_config.json.example"


def load_config() -> dict:
    if not CONFIG_FILE.exists() and EXAMPLE_FILE.exists():
        CONFIG_FILE.write_text(EXAMPLE_FILE.read_text(encoding="utf-8"), encoding="utf-8")
    config = {}
    if CONFIG_FILE.exists():
        try:
            config = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            config = {}
    config.setdefault("server_url", "http://127.0.0.1:8000")
    config.setdefault("device_name", "PC-REGISTRY-01")
    config.setdefault("timeout_seconds", 20)
    config.setdefault("verify_ssl", True)
    config.setdefault("remember_username", True)
    config.setdefault("last_username", "")
    return config


def save_config(config: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str = "", payload: dict | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code
        self.payload = payload or {}


class ApiClient:
    def __init__(self, base_url: str, timeout: int = 20, verify_ssl: bool = True):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.verify_ssl = verify_ssl
        self.token = ""
        self.device_name = "desktop-client"

    def set_token(self, token: str) -> None:
        self.token = token

    def _headers(self) -> dict:
        headers = {"Accept": "application/json", "X-Device-Name": self.device_name}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _parse_error(self, response) -> str:
        try:
            data = response.json()
        except ValueError:
            return response.text[:500] or f"خطأ في الخادم ({response.status_code})"
        detail = data.get("detail", data)
        if isinstance(detail, dict):
            return detail.get("message") or detail.get("detail") or json.dumps(detail, ensure_ascii=False)
        return str(detail)

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        url = f"{self.base_url}{path}"
        kwargs.setdefault("headers", self._headers())
        kwargs.setdefault("timeout", self.timeout)
        kwargs.setdefault("verify", self.verify_ssl)
        try:
            response = requests.request(method, url, **kwargs)
        except requests.exceptions.SSLError as exc:
            raise ApiError(0, "فشل التحقق من شهادة الخادم. راجع إعداد verify_ssl أو الشهادة.", "ssl") from exc
        except requests.exceptions.ConnectionError as exc:
            raise ApiError(0, "تعذر الاتصال بالخادم. تأكد من تشغيل الخادم ومن عنوان الشبكة.", "connection") from exc
        except requests.exceptions.Timeout as exc:
            raise ApiError(0, "انتهت مهلة الاتصال بالخادم.", "timeout") from exc
        if response.status_code >= 400:
            try:
                payload = response.json()
            except ValueError:
                payload = {}
            code = ""
            if isinstance(payload.get("detail"), dict):
                code = payload["detail"].get("code", "")
            raise ApiError(response.status_code, self._parse_error(response), code, payload)
        return response

    # ---------- المصادقة ----------
    def login(self, username: str, password: str) -> dict:
        response = self._request("POST", "/api/auth/login", json={"username": username, "password": password})
        body = response.json()
        self.token = body.get("token", "")
        return body

    def logout(self) -> dict:
        return self._request("POST", "/api/auth/logout").json()

    def me(self) -> dict:
        return self._request("GET", "/api/auth/me").json()

    def change_password(self, current_password: str, new_password: str) -> dict:
        response = self._request(
            "POST",
            "/api/auth/change-password",
            json={"current_password": current_password, "new_password": new_password},
        )
        body = response.json()
        if body.get("token"):
            self.token = body["token"]
        return body

    # ---------- المتاجر ----------
    def search_stores(self, params: dict) -> dict:
        return self._request("GET", "/api/stores", params=params).json()

    def get_store(self, store_id: int) -> dict:
        return self._request("GET", f"/api/stores/{store_id}").json()

    def duplicate_check(self, payload: dict) -> dict:
        return self._request("POST", "/api/stores/duplicate-check", json=payload).json()

    def create_store(self, payload: dict) -> dict:
        return self._request("POST", "/api/stores", json=payload).json()

    def update_store(self, store_id: int, payload: dict) -> dict:
        return self._request("PUT", f"/api/stores/{store_id}", json=payload).json()

    def deactivate_store(self, store_id: int, reason: str) -> dict:
        return self._request("POST", f"/api/stores/{store_id}/deactivate", json={"reason": reason}).json()

    def store_audit(self, store_id: int) -> dict:
        return self._request("GET", f"/api/stores/{store_id}/audit").json()

    def store_corrections(self, store_id: int) -> dict:
        return self._request("GET", f"/api/stores/{store_id}/correction-requests").json()

    def export_search(self, params: dict) -> bytes:
        response = self._request("GET", "/api/stores/export", params=params)
        return response.content

    # ---------- السجلات ----------
    def audit(self, params: dict) -> dict:
        return self._request("GET", "/api/audit", params=params).json()

    def export_audit(self, params: dict, fmt: str = "xlsx") -> tuple[bytes, str]:
        response = self._request("GET", "/api/audit/export", params={**params, "format": fmt})
        return response.content, response.headers.get("content-type", "")

    def access_log(self, params: dict) -> dict:
        return self._request("GET", "/api/access-log", params=params).json()

    # ---------- التصحيح ----------
    def correction_requests(self, status: str = "pending", store_id: int | None = None) -> dict:
        params = {"status": status}
        if store_id is not None:
            params["store_id"] = store_id
        return self._request("GET", "/api/correction-requests", params=params).json()

    def create_correction(self, payload: dict) -> dict:
        return self._request("POST", "/api/correction-requests", json=payload).json()

    def approve_correction(self, request_id: int, note: str = "") -> dict:
        return self._request("POST", f"/api/correction-requests/{request_id}/approve", json={"note": note}).json()

    def reject_correction(self, request_id: int, note: str = "") -> dict:
        return self._request("POST", f"/api/correction-requests/{request_id}/reject", json={"note": note}).json()

    # ---------- الموظفون ----------
    def employees(self) -> dict:
        return self._request("GET", "/api/employees").json()

    def create_employee(self, payload: dict) -> dict:
        return self._request("POST", "/api/employees", json=payload).json()

    def employee_action(self, employee_id: int, action: str, payload: dict | None = None) -> dict:
        return self._request("POST", f"/api/employees/{employee_id}/{action}", json=payload or {}).json()

    def employee_activity(self, employee_id: int) -> dict:
        return self._request("GET", f"/api/employees/{employee_id}/activity").json()

    # ---------- التقارير والاستيراد ----------
    def report_summary(self) -> dict:
        return self._request("GET", "/api/reports/summary").json()

    def report_created(self, date_from: str, date_to: str) -> dict:
        return self._request("GET", "/api/reports/created", params={"date_from": date_from, "date_to": date_to}).json()

    def report_employee_activity(self) -> dict:
        return self._request("GET", "/api/reports/employee-activity").json()

    def report_login_log(self) -> dict:
        return self._request("GET", "/api/reports/login-log").json()

    def report_rejected(self) -> dict:
        return self._request("GET", "/api/reports/rejected").json()

    def import_xlsx(self, file_path: str) -> dict:
        with open(file_path, "rb") as handle:
            response = self._request(
                "POST",
                "/api/import/xlsx",
                files={"file": (Path(file_path).name, handle, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
        return response.json()

    def download_template(self) -> bytes:
        return self._request("GET", "/api/import/template").content

    def download_import_report(self, filename: str) -> bytes:
        from urllib.parse import quote
        return self._request("GET", f"/api/import/reports/{quote(filename)}").content

    def health(self) -> dict:
        return self._request("GET", "/api/health").json()
