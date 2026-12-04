"""اختبار دخاني للواجهة بدون عرض — يتحقق من إنشاء النوافذ والشاشات."""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from client.ui.audit_window import AuditWindow  # noqa: E402
from client.ui.corrections_window import CorrectionsWindow  # noqa: E402
from client.ui.employees_window import EmployeesWindow  # noqa: E402
from client.ui.import_window import ImportWindow  # noqa: E402
from client.ui.login_window import LoginWindow  # noqa: E402
from client.ui.main_window import MainWindow  # noqa: E402
from client.ui.reports_window import ReportsWindow  # noqa: E402
from client.ui.search_window import SearchWindow  # noqa: E402
from client.ui.store_details import StoreDetailsWindow  # noqa: E402
from client.ui.store_wizard import StoreWizard  # noqa: E402

STORE = {
    "id": 1, "store_number": 1007,
    "address": "حلب - الحمدانية - شارع تشرين - بناء النور",
    "real_estate_area": "الحمدانية", "minutes_number": "4521", "subdivision_number": "12",
    "plot": "117", "neighborhood": "الحمدانية", "street": "تشرين", "shop_number": "3",
    "building": "النور", "doors": "2", "owner": "محمد أحمد الخالد",
    "owner_id_date": "ب.ق 4521", "investors": "شركة الفورن", "investors_id_date": "سجل 123",
    "commercial_register_number": "12345", "commercial_register_date": "2020-03-01",
    "insurance": "", "benefit": "", "seizure": "حجز", "other_flags": "",
    "lawsuit_indicators": "دعوى", "folder": "مجلد 12", "store_type": "متجر نهائي",
    "store_date": "2019-05-10", "store_elements": "بضاعة", "store_branches": "بدون",
    "managers_and_authorized": "سامر", "notes": "ملاحظة", "governorate": "حلب",
    "is_active": True, "created_by": 1, "created_by_name": "المدير",
    "created_at": "2026-01-01 10:00:00", "updated_at": "2026-01-02 10:00:00",
    "row_version": 1, "deactivated_reason": "",
}


class FakeClient:
    token = "x"

    def health(self):
        return {"app": "test"}

    def report_summary(self):
        return {"total_stores": 3, "active_stores": 2, "inactive_stores": 1,
                "by_store_type": {"متجر نهائي": 2}, "flags": {"seizure": 1, "insurance": 1,
                "benefit": 0, "lawsuit": 1, "other": 0, "none": 1},
                "pending_corrections": 0, "employees": 4}

    def report_employee_activity(self):
        return {"items": [{"employee_name": "المدير", "action": "insert", "count": 3}]}

    def report_rejected(self):
        return {"items": []}

    def search_stores(self, params):
        return {"items": [STORE], "total": 1, "page": 1, "pages": 1, "fuzzy_used": False}

    def get_store(self, store_id):
        return STORE

    def store_audit(self, store_id):
        return {"items": [{"occurred_at": "2026-01-01", "employee_name": "المدير", "action": "insert",
                           "field": "", "old_value": "", "new_value": "", "reason": ""}]}

    def store_corrections(self, store_id):
        return {"items": []}

    def employees(self):
        return {"items": [{"id": 1, "username": "manager", "full_name": "المدير", "role_label": "مدير",
                           "is_active": True, "must_change": False, "failed_attempts": 0,
                           "locked_until": None, "last_login_at": "2026-01-01"}]}

    def employee_activity(self, employee_id):
        return {"employee": {"full_name": "المدير"}, "audit": [], "failed_login_count": 0}

    def correction_requests(self, status="pending", store_id=None):
        return {"items": []}

    def audit(self, params):
        return {"items": [], "total": 0, "page": 1, "pages": 1}

    def duplicate_check(self, payload):
        return {"exact_number": None, "exact_fingerprint": None, "partial_matches": [],
                "name_warnings": [], "warnings": []}


def main() -> int:
    app = QApplication([])
    login = LoginWindow()
    login.close()
    client = FakeClient()
    employee = {"id": 1, "full_name": "المدير", "role": "manager", "role_label": "مدير"}
    main = MainWindow(client, {"employee": employee, "registry": {"id": 1, "name": "حلب"}})
    main.show_page("search")
    main.pages["search"].search(1)
    main.pages["audit"].search(1)
    main.pages["employees"].refresh()
    main.pages["corrections"].refresh()
    main.pages["reports"].refresh()
    main.pages["import"].refresh()
    details = StoreDetailsWindow(client, 1, employee, main)
    wizard = StoreWizard(client, employee, main)
    print("smoke ok:", type(main).__name__, type(details).__name__, type(wizard).__name__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
