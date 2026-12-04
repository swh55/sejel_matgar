"""النافذة الرئيسية: لوحة تحكم، تنقل حسب الدور، وفتح الشاشات."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .audit_window import AuditWindow
from .corrections_window import CorrectionsWindow
from .employees_window import EmployeesWindow
from .import_window import ImportWindow
from .reports_window import ReportsWindow
from .search_window import SearchWindow
from .store_details import StoreDetailsWindow
from .store_wizard import StoreWizard


class DashboardPage(QWidget):
    def __init__(self, client, employee, parent=None):
        super().__init__(parent)
        self.client = client
        self.employee = employee
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel(f"أهلًا بك، {employee.get('full_name', '')}")
        title.setObjectName("h1")
        layout.addWidget(title)
        subtitle = QLabel(f"الدور: {employee.get('role_label', '')} — الأمانة: أمانة السجل التجاري بحلب")
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)

        self.stats_row = QHBoxLayout()
        self.stat_labels: dict[str, QLabel] = {}
        for key, label in [
            ("total", "إجمالي المتاجر"),
            ("active", "المتاجر النشطة"),
            ("inactive", "المتاجر المبطلة"),
            ("pending", "طلبات تصحيح معلّقة"),
        ]:
            card = QFrame()
            card.setObjectName("card")
            box = QVBoxLayout(card)
            value = QLabel("—")
            value.setObjectName("stat")
            value.setAlignment(Qt.AlignCenter)
            caption = QLabel(label)
            caption.setObjectName("muted")
            caption.setAlignment(Qt.AlignCenter)
            box.addWidget(value)
            box.addWidget(caption)
            self.stats_row.addWidget(card)
            self.stat_labels[key] = value
        layout.addLayout(self.stats_row)

        hint = QLabel("اختر من القائمة الجانبية للبحث أو إضافة متجر أو مراجعة السجلات.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)

    def refresh(self) -> None:
        try:
            summary = self.client.report_summary()
        except Exception:
            return
        self.stat_labels["total"].setText(str(summary.get("total_stores", "—")))
        self.stat_labels["active"].setText(str(summary.get("active_stores", "—")))
        self.stat_labels["inactive"].setText(str(summary.get("inactive_stores", "—")))
        self.stat_labels["pending"].setText(str(summary.get("pending_corrections", "—")))


class MainWindow(QMainWindow):
    logged_out = Signal()

    def __init__(self, client, login_data: dict):
        super().__init__()
        self.client = client
        self.login_data = login_data
        self.employee = login_data.get("employee", {})
        self.registry = login_data.get("registry", {})
        self.setWindowTitle("نظام سجل المتجر — أمانة السجل التجاري بحلب")
        self.resize(1280, 820)
        self.setMinimumSize(1080, 700)
        self.setLayoutDirection(Qt.RightToLeft)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ------ الشريط الجانبي ------
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(240)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 20, 16, 20)
        side.setSpacing(8)
        self.side_layout = side

        brand = QLabel("سجل المتجر")
        brand.setObjectName("brand")
        brand.setAlignment(Qt.AlignCenter)
        side.addWidget(brand)
        reg = QLabel("أمانة السجل التجاري\nبحلب")
        reg.setObjectName("muted")
        reg.setAlignment(Qt.AlignCenter)
        side.addWidget(reg)
        side.addSpacing(18)

        self.user_label = QLabel(self.employee.get("full_name", ""))
        self.user_label.setWordWrap(True)
        self.user_label.setObjectName("sidebar_user")
        side.addWidget(self.user_label)
        role_label = QLabel(self.employee.get("role_label", ""))
        role_label.setObjectName("muted")
        side.addWidget(role_label)
        side.addSpacing(16)

        self.nav_buttons: list[QPushButton] = []
        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {}

        self._add_page("dashboard", "الرئيسية", DashboardPage(client, self.employee))
        self._add_page("search", "بحث المتاجر", SearchWindow(client, self))
        if self.employee.get("role") in ("manager", "supervisor", "entry"):
            self._add_nav_button("إضافة متجر جديد", self._open_wizard)
        if self.employee.get("role") in ("manager", "supervisor", "entry"):
            self._add_page("audit", "سجل التغييرات", AuditWindow(client, self.employee))
        if self.employee.get("role") == "manager":
            self._add_page("corrections", "طلبات التصحيح", CorrectionsWindow(client, self))
            self._add_page("employees", "إدارة الموظفين", EmployeesWindow(client, self))
            self._add_page("import", "الاستيراد من Excel", ImportWindow(client, self))
        self._add_page("reports", "التقارير", ReportsWindow(client, self.employee))

        side.addStretch(1)

        self.connection_label = QLabel("● متصل")
        self.connection_label.setObjectName("ok")
        side.addWidget(self.connection_label)
        logout_btn = QPushButton("تسجيل الخروج")
        logout_btn.setObjectName("danger")
        logout_btn.clicked.connect(self._logout)
        side.addWidget(logout_btn)

        root.addWidget(sidebar)
        root.addWidget(self.stack, 1)

        self._check_connection()
        self.show_page("dashboard")

    def _add_page(self, key: str, label: str, page: QWidget) -> None:
        self.pages[key] = page
        self.stack.addWidget(page)
        button = QPushButton(label)
        button.setObjectName("nav")
        button.clicked.connect(lambda _=False, k=key: self.show_page(k))
        self.nav_buttons.append(button)
        self.side_layout.addWidget(button)
        button.setProperty("page_key", key)

    def _add_nav_button(self, label: str, handler) -> None:
        button = QPushButton(label)
        button.setObjectName("nav")
        button.clicked.connect(handler)
        self.side_layout.addWidget(button)

    def show_page(self, key: str) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self.stack.setCurrentWidget(page)
        for button in self.nav_buttons:
            button.setProperty("active", button.property("page_key") == key)
            button.style().unpolish(button)
            button.style().polish(button)
        if hasattr(page, "refresh") and callable(page.refresh):
            page.refresh()

    def _open_wizard(self) -> None:
        wizard = StoreWizard(self.client, self.employee, self)
        if wizard.exec():
            store_id = wizard.created_store_id
            if store_id:
                self.open_store(store_id)
            if "search" in self.pages and hasattr(self.pages["search"], "refresh"):
                self.pages["search"].refresh()

    def open_store(self, store_id: int) -> None:
        dialog = StoreDetailsWindow(self.client, store_id, self.employee, self)
        dialog.exec()
        if "search" in self.pages and hasattr(self.pages["search"], "refresh"):
            self.pages["search"].refresh()

    def _check_connection(self) -> None:
        try:
            self.client.health()
            self.connection_label.setText("● متصل بالخادم")
            self.connection_label.setObjectName("ok")
        except Exception:
            self.connection_label.setText("● غير متصل")
            self.connection_label.setObjectName("error")
        self.connection_label.style().unpolish(self.connection_label)
        self.connection_label.style().polish(self.connection_label)

    def _logout(self) -> None:
        reply = QMessageBox.question(self, "تسجيل الخروج", "هل تريد تسجيل الخروج؟")
        if reply != QMessageBox.Yes:
            return
        try:
            self.client.logout()
        except Exception:
            pass
        self.logged_out.emit()
        self.close()
