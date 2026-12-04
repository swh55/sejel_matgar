"""شاشة التقارير المشتركة."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..errors import ServiceError
from .widgets import error, fill_table, make_table, warning


class ReportsWindow(QWidget):
    def __init__(self, service, employee: dict, parent=None):
        super().__init__(parent)
        self.service = service
        self.employee = employee
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        toolbar = QHBoxLayout()
        refresh_btn = QPushButton("تحديث التقارير")
        refresh_btn.setObjectName("primary")
        refresh_btn.clicked.connect(self.refresh)
        toolbar.addWidget(refresh_btn)
        toolbar.addStretch(1)
        layout.addLayout(toolbar)

        period = QHBoxLayout()
        self.date_from = QLineEdit()
        self.date_from.setPlaceholderText("من تاريخ YYYY-MM-DD")
        self.date_to = QLineEdit()
        self.date_to.setPlaceholderText("إلى تاريخ YYYY-MM-DD")
        created_btn = QPushButton("المتاجر المستحدثة خلال الفترة")
        created_btn.clicked.connect(self.created_in_period)
        self.created_label = QLabel("")
        period.addWidget(self.date_from)
        period.addWidget(self.date_to)
        period.addWidget(created_btn)
        period.addWidget(self.created_label, 1)
        layout.addLayout(period)

        self.cards: dict[str, QLabel] = {}
        grid = QGridLayout()
        cards = [
            ("total_stores", "إجمالي المتاجر"),
            ("active_stores", "المتاجر النشطة"),
            ("inactive_stores", "المتاجر المبطلة"),
            ("seizure", "عليها حجز"),
            ("insurance", "عليها تأمين"),
            ("benefit", "عليها انتفاع"),
            ("lawsuit", "عليها دعوى"),
            ("none", "بلا أي إشارة"),
            ("pending_corrections", "طلبات تصحيح معلّقة"),
            ("employees", "الموظفون"),
        ]
        for index, (key, label) in enumerate(cards):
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
            grid.addWidget(card, index // 5, index % 5)
            self.cards[key] = value
        layout.addLayout(grid)

        bottom = QGridLayout()
        type_box = QGroupBox("المتاجر حسب النوع")
        type_layout = QVBoxLayout(type_box)
        self.type_table = make_table(["النوع", "العدد"])
        type_layout.addWidget(self.type_table)
        bottom.addWidget(type_box, 0, 0)
        activity_box = QGroupBox("نشاط الموظفين")
        activity_layout = QVBoxLayout(activity_box)
        self.activity_table = make_table(["الموظف", "العملية", "العدد"])
        activity_layout.addWidget(self.activity_table)
        bottom.addWidget(activity_box, 0, 1)
        layout.addLayout(bottom)

        self.log_tabs = QTabWidget()
        rejected_box = QGroupBox("المحاولات المرفوضة (أحدث 100)")
        rejected_layout = QVBoxLayout(rejected_box)
        self.rejected_table = make_table(["الوقت", "الموظف", "العملية", "السبب"])
        rejected_layout.addWidget(self.rejected_table)
        self.log_tabs.addTab(rejected_box, "المحاولات المرفوضة")

        login_box = QGroupBox("سجل الدخول والخروج")
        login_layout = QVBoxLayout(login_box)
        self.login_table = make_table(["الوقت", "الموظف", "العملية", "السبب", "الجهاز"])
        login_layout.addWidget(self.login_table)
        self.log_tabs.addTab(login_box, "سجل الدخول")
        layout.addWidget(self.log_tabs, 1)

        role = employee.get("role")
        if role not in ("manager", "supervisor"):
            self.log_tabs.setTabVisible(0, False)
        if role != "manager":
            self.log_tabs.setTabVisible(1, False)
            self.log_tabs.setCurrentWidget(rejected_box)

    def created_in_period(self) -> None:
        if not self.date_from.text().strip() or not self.date_to.text().strip():
            warning(self, "تحقق", "أدخل تاريخي البداية والنهاية.")
            return
        try:
            result = self.service.report_created(self.date_from.text().strip(), self.date_to.text().strip())
        except ServiceError as exc:
            error(self, exc)
            return
        self.created_label.setText(f"عدد المتاجر المستحدثة: {result.get('count', 0)}")

    def refresh(self) -> None:
        try:
            summary = self.service.report_summary()
            activity = self.service.report_employee_activity()
        except ServiceError as exc:
            error(self, exc)
            return

        self.cards["total_stores"].setText(str(summary.get("total_stores", 0)))
        self.cards["active_stores"].setText(str(summary.get("active_stores", 0)))
        self.cards["inactive_stores"].setText(str(summary.get("inactive_stores", 0)))
        flags = summary.get("flags", {})
        for key in ("seizure", "insurance", "benefit", "lawsuit", "none"):
            self.cards[key].setText(str(flags.get(key, 0)))
        self.cards["pending_corrections"].setText(str(summary.get("pending_corrections", 0)))
        self.cards["employees"].setText(str(summary.get("employees", 0)))

        fill_table(self.type_table, [[k, v] for k, v in summary.get("by_store_type", {}).items()])
        fill_table(self.activity_table, [
            [x.get("employee_name"), x.get("action"), x.get("count")]
            for x in activity.get("items", [])
        ])

        if self.employee.get("role") in ("manager", "supervisor"):
            try:
                rejected = self.service.report_rejected()
                fill_table(self.rejected_table, [[
                    x.get("occurred_at"), x.get("employee_name"), x.get("action"), x.get("reason") or "—"
                ] for x in rejected.get("items", [])[:100]])
            except ServiceError:
                pass
        if self.employee.get("role") == "manager":
            try:
                login = self.service.report_login_log()
                fill_table(self.login_table, [[
                    x.get("occurred_at"), x.get("employee_name"), x.get("action"),
                    x.get("reason") or "—", x.get("machine_name") or "—",
                ] for x in login.get("items", [])[:100]])
            except ServiceError:
                pass
