"""شاشة إدارة الموظفين — للمدير."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..api_client import ApiError
from .widgets import error, fill_table, info, make_table, selected_row

ROLES = [
    ("manager", "مدير"),
    ("supervisor", "مشرف"),
    ("entry", "موظف إدخال"),
    ("viewer", "مطالعة فقط"),
]


class AddEmployeeDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("إنشاء موظف")
        self.setMinimumWidth(420)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.username = QLineEdit()
        self.full_name = QLineEdit()
        self.role = QComboBox()
        for value, label in ROLES:
            self.role.addItem(label, value)
        self.password = QLineEdit()
        self.password.setPlaceholderText("اتركه فارغًا لتوليد كلمة مرور مؤقتة")
        form.addRow("اسم الدخول", self.username)
        form.addRow("الاسم الثلاثي", self.full_name)
        form.addRow("الدور", self.role)
        form.addRow("كلمة مرور اختيارية", self.password)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        save = QPushButton("إنشاء")
        save.setObjectName("primary")
        save.clicked.connect(self.accept)
        cancel = QPushButton("إلغاء")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)

    def payload(self) -> dict:
        return {
            "username": self.username.text().strip(),
            "full_name": self.full_name.text().strip(),
            "role": self.role.currentData(),
            "password": self.password.text(),
        }


class ActivityDialog(QDialog):
    def __init__(self, data: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"نشاط الموظف — {data.get('employee', {}).get('full_name', '')}")
        self.resize(1000, 600)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        summary = QLabel(f"محاولات الدخول الفاشلة: {data.get('failed_login_count', 0)}")
        layout.addWidget(summary)
        table = make_table(["الوقت", "العملية", "رقم المتجر", "الحقل", "قبل", "بعد", "السبب"])
        rows = []
        for item in data.get("audit", []):
            rows.append([
                item.get("occurred_at"), item.get("action"), item.get("store_number") or "—",
                item.get("field") or "—", item.get("old_value") or "—",
                item.get("new_value") or "—", item.get("reason") or "—",
            ])
        fill_table(table, rows)
        layout.addWidget(table)
        close = QPushButton("إغلاق")
        close.clicked.connect(self.accept)
        layout.addWidget(close)


class EmployeesWindow(QWidget):
    def __init__(self, client, main_window=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        buttons = QHBoxLayout()
        add_btn = QPushButton("إنشاء موظف")
        add_btn.setObjectName("primary")
        add_btn.clicked.connect(self.add_employee)
        activate_btn = QPushButton("تفعيل")
        activate_btn.clicked.connect(lambda: self.action("activate"))
        deactivate_btn = QPushButton("تعطيل")
        deactivate_btn.clicked.connect(lambda: self.action("deactivate"))
        reset_btn = QPushButton("إعادة تعيين كلمة مرور")
        reset_btn.clicked.connect(self.reset_password)
        force_btn = QPushButton("فرض تغيير كلمة المرور")
        force_btn.clicked.connect(lambda: self.action("force-change"))
        unlock_btn = QPushButton("فتح قفل الحساب")
        unlock_btn.clicked.connect(lambda: self.action("unlock"))
        activity_btn = QPushButton("عرض النشاط")
        activity_btn.clicked.connect(self.show_activity)
        refresh_btn = QPushButton("تحديث")
        refresh_btn.clicked.connect(self.refresh)
        for button in (
            add_btn, activate_btn, deactivate_btn, reset_btn,
            force_btn, unlock_btn, activity_btn, refresh_btn,
        ):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.table = make_table([
            "اسم الدخول", "الاسم", "الدور", "الحالة", "تغيير كلمة المرور",
            "محاولات فاشلة", "قفل حتى", "آخر دخول",
        ])
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        try:
            data = self.client.employees()
        except ApiError as exc:
            error(self, exc)
            return
        rows = []
        for emp in data.get("items", []):
            rows.append([
                emp.get("username"), emp.get("full_name"), emp.get("role_label"),
                "نشط" if emp.get("is_active") else "معطّل",
                "مطلوب" if emp.get("must_change") else "لا",
                emp.get("failed_attempts", 0), emp.get("locked_until") or "—",
                emp.get("last_login_at") or "—",
            ])
        fill_table(self.table, rows)
        for row_index, emp in enumerate(data.get("items", [])):
            item = self.table.item(row_index, 0)
            if item is not None:
                item.setData(Qt.UserRole, emp.get("id"))

    def _selected_id(self) -> int | None:
        row = selected_row(self.table)
        if row < 0:
            QMessageBox.warning(self, "تحقق", "اختر موظفًا من الجدول.")
            return None
        item = self.table.item(row, 0)
        return int(item.data(Qt.UserRole)) if item else None

    def add_employee(self) -> None:
        dialog = AddEmployeeDialog(self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            result = self.client.create_employee(dialog.payload())
        except ApiError as exc:
            error(self, exc)
            return
        temp = result.get("temp_password")
        if temp:
            QMessageBox.information(
                self, "تم إنشاء الموظف",
                f"اسم الدخول: {result.get('username')}\nكلمة المرور المؤقتة: {temp}\n\n"
                "سيُطلب من الموظف تغييرها عند أول دخول. احفظها الآن.",
            )
        self.refresh()

    def action(self, action: str) -> None:
        employee_id = self._selected_id()
        if employee_id is None:
            return
        if action in ("deactivate", "force-change"):
            reply = QMessageBox.question(
                self, "تأكيد", "هل تريد تنفيذ هذه العملية؟",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return
        try:
            result = self.client.employee_action(employee_id, action)
        except ApiError as exc:
            error(self, exc)
            return
        temp = result.get("temp_password")
        if temp:
            QMessageBox.information(self, "كلمة مرور مؤقتة", f"كلمة المرور الجديدة: {temp}")
        info(self, "تم", "تم تنفيذ العملية.")
        self.refresh()

    def reset_password(self) -> None:
        employee_id = self._selected_id()
        if employee_id is None:
            return
        try:
            result = self.client.employee_action(employee_id, "reset-password", {})
        except ApiError as exc:
            error(self, exc)
            return
        temp = result.get("temp_password")
        QMessageBox.information(
            self, "كلمة مرور مؤقتة",
            f"كلمة المرور المؤقتة: {temp}\n\nسيُطلب تغييرها عند أول دخول.",
        )
        self.refresh()

    def show_activity(self) -> None:
        employee_id = self._selected_id()
        if employee_id is None:
            return
        try:
            data = self.client.employee_activity(employee_id)
        except ApiError as exc:
            error(self, exc)
            return
        ActivityDialog(data, self).exec()
