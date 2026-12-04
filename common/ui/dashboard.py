"""لوحة التحكم الرئيسية المشتركة."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget


class DashboardPage(QWidget):
    def __init__(self, service, employee: dict, parent=None):
        super().__init__(parent)
        self.service = service
        self.employee = employee
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel(f"أهلًا بك، {employee.get('full_name', '')}")
        title.setObjectName("h1")
        layout.addWidget(title)
        subtitle = QLabel(
            f"الدور: {employee.get('role_label', '')} — أمانة السجل التجاري بحلب"
        )
        subtitle.setObjectName("muted")
        layout.addWidget(subtitle)

        self.cards: dict[str, QLabel] = {}
        grid = QGridLayout()
        cards = [
            ("total", "إجمالي المتاجر"),
            ("active", "المتاجر النشطة"),
            ("inactive", "المتاجر المبطلة"),
            ("pending", "طلبات تصحيح معلّقة"),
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
            grid.addWidget(card, index // 4, index % 4)
            self.cards[key] = value
        layout.addLayout(grid)

        hint = QLabel("اختر من القائمة الجانبية: بحث المتاجر أو إضافة متجر أو المراجعة.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        layout.addStretch(1)

    def refresh(self) -> None:
        try:
            summary = self.service.report_summary()
        except Exception:
            return
        self.cards["total"].setText(str(summary.get("total_stores", "—")))
        self.cards["active"].setText(str(summary.get("active_stores", "—")))
        self.cards["inactive"].setText(str(summary.get("inactive_stores", "—")))
        self.cards["pending"].setText(str(summary.get("pending_corrections", "—")))
