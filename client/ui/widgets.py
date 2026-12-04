"""عناصر واجهة مشتركة — RTL، جداول، رسائل، ترقيم صفحات."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from ..api_client import ApiError


def make_table(headers: list[str], parent=None, stretch_last: bool = True) -> QTableWidget:
    table = QTableWidget(0, len(headers), parent)
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setStretchLastSection(stretch_last)
    table.setWordWrap(False)
    table.setLayoutDirection(Qt.RightToLeft)
    return table


def fill_table(table: QTableWidget, rows: list[list], tooltips: list[str] | None = None) -> None:
    table.setRowCount(0)
    table.setRowCount(len(rows))
    for row_idx, row in enumerate(rows):
        for col_idx, value in enumerate(row):
            item = QTableWidgetItem("" if value is None else str(value))
            item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if tooltips and row_idx < len(tooltips) and tooltips[row_idx]:
                item.setToolTip(tooltips[row_idx])
            table.setItem(row_idx, col_idx, item)
    table.resizeColumnsToContents()


def selected_row(table: QTableWidget) -> int:
    indexes = table.selectionModel().selectedRows()
    return indexes[0].row() if indexes else -1


def info(parent, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def warning(parent, title: str, text: str) -> None:
    QMessageBox.warning(parent, title, text)


def error(parent, exc: Exception) -> None:
    if isinstance(exc, ApiError):
        QMessageBox.critical(parent, "خطأ", exc.message)
    else:
        QMessageBox.critical(parent, "خطأ غير متوقع", str(exc))


def confirm(parent, title: str, text: str) -> bool:
    reply = QMessageBox.question(
        parent, title, text,
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    return reply == QMessageBox.Yes


class PageNav(QWidget):
    """شريط تنقل بين الصفحات."""

    def __init__(self, parent=None, on_change=None):
        super().__init__(parent)
        self.on_change = on_change
        self.page = 1
        self.pages = 1
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setDirection(QHBoxLayout.RightToLeft)
        self.prev_btn = QPushButton("السابق")
        self.next_btn = QPushButton("التالي")
        self.label = QLabel("صفحة 1 من 1")
        layout.addWidget(self.prev_btn)
        layout.addWidget(self.label)
        layout.addWidget(self.next_btn)
        layout.addStretch(1)
        self.prev_btn.clicked.connect(lambda: self.go(-1))
        self.next_btn.clicked.connect(lambda: self.go(1))

    def set_state(self, page: int, pages: int) -> None:
        self.page = page
        self.pages = max(1, pages)
        self.label.setText(f"صفحة {self.page} من {self.pages}")
        self.prev_btn.setEnabled(self.page > 1)
        self.next_btn.setEnabled(self.page < self.pages)

    def go(self, delta: int) -> None:
        target = self.page + delta
        if 1 <= target <= self.pages and self.on_change:
            self.page = target
            self.on_change(target)


class FormRow:
    """مساعد لإنشاء صف عنوان + حقل."""

    @staticmethod
    def add(layout, label: str, widget, span: int = 1) -> None:
        layout.addRow(label, widget)


def add_column_toggles(table: QTableWidget, layout, text: str = "الأعمدة") -> QPushButton:
    """زر قائمة لعرض/إخفاء أعمدة الجدول."""
    button = QPushButton(text)
    menu = QMenu(button)
    for column in range(table.columnCount()):
        header = table.horizontalHeaderItem(column)
        action = menu.addAction(header.text() if header else f"عمود {column + 1}")
        action.setCheckable(True)
        action.setChecked(not table.isColumnHidden(column))
        action.toggled.connect(lambda checked, col=column: table.setColumnHidden(col, not checked))
    button.setMenu(menu)
    layout.addWidget(button)
    return button
