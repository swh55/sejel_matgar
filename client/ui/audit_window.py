"""شاشة سجل التغييرات مع فلاتر وتصدير."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..api_client import ApiError
from .widgets import PageNav, add_column_toggles, error, fill_table, make_table

ACTIONS = [
    ("", "كل العمليات"),
    ("insert", "إضافة"),
    ("update", "تعديل"),
    ("correction", "تصحيح"),
    ("deactivate", "إبطال"),
    ("blocked_delete", "حذف ممنوع"),
    ("blocked_identity_edit", "تعديل هوية ممنوع"),
    ("blocked_duplicate", "تكرار ممنوع"),
    ("login", "دخول"),
    ("login_failed", "دخول فاشل"),
    ("logout", "خروج"),
    ("export", "تصدير"),
    ("import", "استيراد"),
    ("import_batch", "دفعة استيراد"),
    ("permission_denied", "صلاحية مرفوضة"),
    ("password_change", "تغيير كلمة مرور"),
    ("password_reset", "إعادة تعيين كلمة مرور"),
    ("employee_create", "إنشاء موظف"),
    ("employee_disable", "تعطيل موظف"),
    ("employee_enable", "تفعيل موظف"),
]


class AuditWindow(QWidget):
    def __init__(self, client, employee, parent=None):
        super().__init__(parent)
        self.client = client
        self.employee = employee
        self.page = 1
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        filters_box = QGroupBox("فلاتر سجل التغييرات")
        form = QFormLayout(filters_box)
        form.setLabelAlignment(Qt.AlignRight)
        self.date_from = QLineEdit()
        self.date_from.setPlaceholderText("YYYY-MM-DD")
        self.date_to = QLineEdit()
        self.date_to.setPlaceholderText("YYYY-MM-DD")
        self.employee_name = QLineEdit()
        self.employee_name.setPlaceholderText("اسم الموظف")
        self.store_number = QLineEdit()
        self.action = QComboBox()
        for value, label in ACTIONS:
            self.action.addItem(label, value)
        self.field = QLineEdit()
        self.old_value = QLineEdit()
        self.new_value = QLineEdit()
        self.reason = QLineEdit()
        self.page_size = QComboBox()
        self.page_size.addItems(["20", "50", "100"])

        form.addRow("من تاريخ", self.date_from)
        form.addRow("إلى تاريخ", self.date_to)
        form.addRow("الموظف", self.employee_name)
        form.addRow("رقم المتجر", self.store_number)
        form.addRow("نوع العملية", self.action)
        form.addRow("الحقل", self.field)
        form.addRow("القيمة قبل", self.old_value)
        form.addRow("القيمة بعد", self.new_value)
        form.addRow("السبب", self.reason)
        layout.addWidget(filters_box)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        search_btn = QPushButton("بحث")
        search_btn.setObjectName("primary")
        search_btn.clicked.connect(lambda: self.search(1))
        reset_btn = QPushButton("مسح")
        reset_btn.clicked.connect(self.reset)
        export_btn = QPushButton("تصدير Excel")
        export_btn.clicked.connect(lambda: self.export("xlsx"))
        csv_btn = QPushButton("تصدير CSV")
        csv_btn.clicked.connect(lambda: self.export("csv"))
        buttons.addWidget(search_btn)
        buttons.addWidget(reset_btn)
        buttons.addWidget(export_btn)
        buttons.addWidget(csv_btn)
        layout.addLayout(buttons)

        self.total_label = QLabel("")
        self.total_label.setObjectName("muted")
        layout.addWidget(self.total_label)

        self.table = make_table([
            "الوقت", "الموظف", "العملية", "رقم المتجر", "الحقل",
            "القيمة قبل", "القيمة بعد", "السبب", "IP",
        ])
        self.columns_btn = add_column_toggles(self.table, buttons)
        layout.addWidget(self.table, 1)
        self.nav = PageNav(self, on_change=self.search)
        layout.addWidget(self.nav)

    def params(self) -> dict:
        return {
            "page": self.page,
            "page_size": self.page_size.currentText(),
            "date_from": self.date_from.text().strip(),
            "date_to": self.date_to.text().strip(),
            "store_number": self.store_number.text().strip(),
            "employee_name": self.employee_name.text().strip(),
            "action": self.action.currentData() or "",
            "field": self.field.text().strip(),
            "old_value": self.old_value.text().strip(),
            "new_value": self.new_value.text().strip(),
            "reason": self.reason.text().strip(),
        }

    def search(self, page: int | None = None) -> None:
        if page is not None:
            self.page = page
        try:
            data = self.client.audit(self.params())
        except ApiError as exc:
            error(self, exc)
            return
        action_labels = {value: label for value, label in ACTIONS}
        rows = []
        for item in data.get("items", []):
            rows.append([
                item.get("occurred_at"), item.get("employee_name"),
                action_labels.get(item.get("action"), item.get("action")),
                item.get("store_number") or "—", item.get("field") or "—",
                item.get("old_value") or "—", item.get("new_value") or "—",
                item.get("reason") or "—", item.get("ip_address") or "—",
            ])
        fill_table(self.table, rows)
        self.total_label.setText(f"إجمالي السجلات: {data.get('total', 0)}")
        self.nav.set_state(data.get("page", 1), data.get("pages", 1))

    def refresh(self) -> None:
        self.search(1)

    def reset(self) -> None:
        for edit in (
            self.date_from, self.date_to, self.employee_name, self.store_number,
            self.field, self.old_value, self.new_value, self.reason,
        ):
            edit.clear()
        self.action.setCurrentIndex(0)
        self.search(1)

    def export(self, fmt: str) -> None:
        suffix = "xlsx" if fmt == "xlsx" else "csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "حفظ سجل التغييرات",
            str(Path.home() / f"سجل_التغييرات.{suffix}"),
            "Excel (*.xlsx)" if fmt == "xlsx" else "CSV (*.csv)",
        )
        if not path:
            return
        params = {k: v for k, v in self.params().items() if k not in ("page", "page_size")}
        try:
            content, _ = self.client.export_audit(params, fmt)
        except ApiError as exc:
            error(self, exc)
            return
        Path(path).write_bytes(content)
        from .widgets import info
        info(self, "تم التصدير", f"تم حفظ الملف:\n{path}")
