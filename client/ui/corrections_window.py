"""مراجعة طلبات تصحيح الهوية — للمدير."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..api_client import ApiError
from .widgets import error, fill_table, make_table, selected_row


class CorrectionsWindow(QWidget):
    def __init__(self, client, main_window=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        note = QLabel("اعتماد الطلب ينفّذ التصحيح مرة واحدة عبر منح مؤقت، ويُسجّل باسم المدير.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)

        controls = QHBoxLayout()
        self.status = QComboBox()
        self.status.addItem("قيد الانتظار", "pending")
        self.status.addItem("الكل", "")
        refresh_btn = QPushButton("تحديث")
        refresh_btn.clicked.connect(self.refresh)
        approve_btn = QPushButton("اعتماد")
        approve_btn.setObjectName("primary")
        approve_btn.clicked.connect(self.approve)
        reject_btn = QPushButton("رفض")
        reject_btn.setObjectName("danger")
        reject_btn.clicked.connect(self.reject)
        controls.addWidget(self.status)
        controls.addWidget(refresh_btn)
        controls.addStretch(1)
        controls.addWidget(approve_btn)
        controls.addWidget(reject_btn)
        layout.addLayout(controls)

        self.table = make_table([
            "رقم الطلب", "رقم المتجر", "الحقل", "القيمة الحالية", "القيمة المقترحة",
            "السبب", "طالب التصحيح", "تاريخ الطلب", "الحالة",
        ])
        layout.addWidget(self.table, 1)

    def refresh(self) -> None:
        try:
            data = self.client.correction_requests(status=self.status.currentData())
        except ApiError as exc:
            error(self, exc)
            return
        rows = []
        for item in data.get("items", []):
            rows.append([
                item.get("id"), item.get("store_number"), item.get("field_name"),
                item.get("old_value_snapshot"), item.get("proposed_value"),
                item.get("reason"), item.get("requested_by"),
                item.get("requested_at"), item.get("status"),
            ])
        fill_table(self.table, rows)
        for row_index, item in enumerate(data.get("items", [])):
            cell = self.table.item(row_index, 0)
            if cell is not None:
                cell.setData(Qt.UserRole, item.get("id"))

    def _selected(self) -> int | None:
        row = selected_row(self.table)
        if row < 0:
            QMessageBox.warning(self, "تحقق", "اختر طلبًا من الجدول.")
            return None
        cell = self.table.item(row, 0)
        return int(cell.data(Qt.UserRole)) if cell else None

    def approve(self) -> None:
        request_id = self._selected()
        if request_id is None:
            return
        note, ok = QInputDialog.getText(self, "اعتماد التصحيح", "ملاحظة المراجعة (اختياري):")
        if not ok:
            return
        try:
            result = self.client.approve_correction(request_id, note.strip())
        except ApiError as exc:
            error(self, exc)
            return
        QMessageBox.information(
            self, "تم الاعتماد",
            f"تم تنفيذ التصحيح وتسجيله.\nالعنوان الجديد: {result.get('store', {}).get('address', '')}",
        )
        self.refresh()

    def reject(self) -> None:
        request_id = self._selected()
        if request_id is None:
            return
        note, ok = QInputDialog.getText(self, "رفض التصحيح", "سبب الرفض:");
        if not ok:
            return
        try:
            self.client.reject_correction(request_id, note.strip())
        except ApiError as exc:
            error(self, exc)
            return
        QMessageBox.information(self, "تم", "تم رفض الطلب وتسجيل العملية.")
        self.refresh()
