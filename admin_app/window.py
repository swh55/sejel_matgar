"""نافذة تطبيق الإدارة — للمدير."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from common.errors import ServiceError
from common.ui.audit_window import AuditWindow
from common.ui.corrections_window import CorrectionsWindow
from common.ui.dashboard import DashboardPage
from common.ui.employees_window import EmployeesWindow
from common.ui.import_window import ImportWindow
from common.ui.reports_window import ReportsWindow
from common.ui.search_window import SearchWindow
from common.ui.store_details import StoreDetailsWindow
from common.ui.widgets import error, info


class BackupPage(QWidget):
    def __init__(self, service, parent=None):
        super().__init__(parent)
        self.service = service
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel("النسخ الاحتياطي")
        title.setObjectName("h1")
        layout.addWidget(title)

        note = QLabel(
            "تُنشأ نسخة آمنة من قاعدة البيانات في المجلد الذي تختاره.\n"
            "احفظ النسخ على قرص خارجي أو مجلد منفصل، ويُنصح بنسخة يومية."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)

        row = QHBoxLayout()
        self.folder_edit = QLineEdit(str(service.db.path.parent / "backups"))
        browse = QPushButton("اختيار مجلد النسخ")
        browse.clicked.connect(self._browse)
        run_btn = QPushButton("إنشاء نسخة احتياطية الآن")
        run_btn.setObjectName("primary")
        run_btn.clicked.connect(self._run)
        row.addWidget(self.folder_edit, 1)
        row.addWidget(browse)
        row.addWidget(run_btn)
        layout.addLayout(row)

        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setObjectName("ok")
        layout.addWidget(self.result_label)
        layout.addStretch(1)

    def refresh(self) -> None:
        return

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "اختيار مجلد النسخ الاحتياطي")
        if folder:
            self.folder_edit.setText(folder)

    def _run(self) -> None:
        folder = self.folder_edit.text().strip()
        if not folder:
            QMessageBox.warning(self, "تحقق", "اختر مجلد النسخ أولًا.")
            return
        try:
            target = self.service.backup(folder)
        except Exception as exc:
            error(self, exc)
            return
        self.result_label.setText(f"تم إنشاء النسخة:\n{target}")
        info(self, "تم", f"تم إنشاء النسخة الاحتياطية:\n{target}")


class AdminWindow(QMainWindow):
    logged_out = Signal()

    def __init__(self, service, login_result: dict):
        super().__init__()
        self.service = service
        self.employee = login_result.get("employee", {})
        self.setWindowTitle("نظام سجل المتجر — تطبيق الإدارة")
        self.resize(1280, 820)
        self.setMinimumSize(1080, 700)
        self.setLayoutDirection(Qt.RightToLeft)

        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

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
        app_label = QLabel("تطبيق الإدارة")
        app_label.setObjectName("muted")
        app_label.setAlignment(Qt.AlignCenter)
        side.addWidget(app_label)
        side.addSpacing(18)

        user_label = QLabel(self.employee.get("full_name", ""))
        user_label.setWordWrap(True)
        user_label.setObjectName("sidebar_user")
        side.addWidget(user_label)
        role_label = QLabel(self.employee.get("role_label", ""))
        role_label.setObjectName("muted")
        side.addWidget(role_label)
        side.addSpacing(16)

        self.nav_buttons: list[QPushButton] = []
        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {}

        self._add_page("dashboard", "الرئيسية", DashboardPage(service, self.employee))
        self._add_page("search", "بحث المتاجر", SearchWindow(service, self))
        self._add_page("corrections", "طلبات التصحيح", CorrectionsWindow(service, self))
        self._add_page("employees", "إدارة الموظفين", EmployeesWindow(service, self))
        self._add_page("import", "الاستيراد من Excel", ImportWindow(service, self))
        self._add_page("audit", "سجل التغييرات", AuditWindow(service, self))
        self._add_page("reports", "التقارير", ReportsWindow(service, self.employee, self))
        self._add_page("backup", "النسخ الاحتياطي", BackupPage(service, self))

        side.addStretch(1)

        db_label = QLabel(f"قاعدة البيانات:\n{service.db.path}")
        db_label.setWordWrap(True)
        db_label.setObjectName("muted")
        side.addWidget(db_label)
        logout_btn = QPushButton("تسجيل الخروج")
        logout_btn.setObjectName("danger")
        logout_btn.clicked.connect(self._logout)
        side.addWidget(logout_btn)

        root.addWidget(sidebar)
        root.addWidget(self.stack, 1)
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

    def open_store(self, store_id: int) -> None:
        dialog = StoreDetailsWindow(self.service, store_id, self.employee, self)
        dialog.exec()
        if "search" in self.pages and hasattr(self.pages["search"], "refresh"):
            self.pages["search"].refresh()

    def _logout(self) -> None:
        reply = QMessageBox.question(self, "تسجيل الخروج", "هل تريد تسجيل الخروج؟")
        if reply != QMessageBox.Yes:
            return
        try:
            self.service.logout()
        except ServiceError:
            pass
        self.logged_out.emit()
        self.close()
