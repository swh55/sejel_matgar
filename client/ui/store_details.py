"""صفحة المتجر: بيانات، خط زمني، طلبات تصحيح، تحرير مدار، طباعة."""
from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPageSize, QTextDocument
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..api_client import ApiError
from .widgets import error, fill_table, make_table

MANAGED_FIELDS = [
    ("owner", "صاحب المتجر", "text"),
    ("owner_id_date", "ثبوتية المالك", "line"),
    ("investors", "المستثمر", "text"),
    ("investors_id_date", "ثبوتية المستثمر", "line"),
    ("commercial_register_number", "رقم السجل التجاري", "line"),
    ("commercial_register_date", "تاريخ السجل التجاري", "line"),
    ("insurance", "التأمين", "text"),
    ("benefit", "الانتفاع", "text"),
    ("seizure", "الحجز", "text"),
    ("other_flags", "أخرى", "text"),
    ("lawsuit_indicators", "إشارات الدعوى", "text"),
    ("folder", "مجلد", "line"),
    ("store_type", "نوع المتجر", "line"),
    ("store_date", "تاريخه", "line"),
    ("store_elements", "عناصر المتجر", "text"),
    ("store_branches", "فروع المتجر", "text"),
    ("managers_and_authorized", "المديرون والمفوضون", "text"),
    ("notes", "الملاحظات", "text"),
    ("governorate", "المحافظة", "line"),
]

IDENTITY_FIELDS = [
    ("store_number", "رقم المتجر"),
    ("address", "العنوان"),
    ("real_estate_area", "المنطقة العقارية"),
    ("minutes_number", "رقم المحضر"),
    ("subdivision_number", "رقم المقسم"),
    ("plot", "القطعة"),
    ("neighborhood", "الحي"),
    ("street", "الشارع"),
    ("shop_number", "رقم الحانوت"),
    ("building", "البناء"),
    ("doors", "الأبواب"),
]


def _value(store: dict, key: str) -> str:
    value = store.get(key, "")
    if value is None or value == "":
        return "—"
    return str(value)


FLAG_FIELDS = [
    ("insurance", "التأمين"),
    ("benefit", "الانتفاع"),
    ("seizure", "الحجز"),
    ("other_flags", "أخرى"),
    ("lawsuit_indicators", "إشارات الدعوى"),
]


class FlagsDialog(QDialog):
    """لوحة سريعة لوضع أو تبديل أو رفع إشارة على المتجر."""

    def __init__(self, client, store: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.store = store
        self.setWindowTitle(f"لوحة الإشارات — متجر رقم {store.get('store_number')}")
        self.setMinimumWidth(620)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.flag_type = QComboBox()
        for field, label in FLAG_FIELDS:
            self.flag_type.addItem(label, field)
        self.value = QPlainTextEdit()
        self.value.setMaximumHeight(100)
        form.addRow("نوع الإشارة", self.flag_type)
        form.addRow("نص الإشارة", self.value)
        layout.addLayout(form)

        hint = QLabel("الصيغة المقترحة: نوع الإشارة — الرقم — السنة — الجهة — التاريخ\nمثال: حجز تنفيذي — الأساس 123 لعام 2026 — محكمة حلب")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        layout.addWidget(hint)

        actions = QHBoxLayout()
        lift_btn = QPushButton("رفع الإشارة")
        lift_btn.clicked.connect(self._lift)
        clear_btn = QPushButton("إزالة الإشارة")
        clear_btn.clicked.connect(lambda: self.value.setPlainText(""))
        save_btn = QPushButton("حفظ الإشارة")
        save_btn.setObjectName("primary")
        save_btn.clicked.connect(self._save)
        cancel_btn = QPushButton("إلغاء")
        cancel_btn.clicked.connect(self.reject)
        for button in (lift_btn, clear_btn, save_btn, cancel_btn):
            actions.addWidget(button)
        layout.addLayout(actions)

        self.flag_type.currentIndexChanged.connect(self._load_value)
        self._load_value()

    def _load_value(self) -> None:
        field = self.flag_type.currentData()
        self.value.setPlainText(str(self.store.get(field, "") or ""))

    def _lift(self) -> None:
        from datetime import date
        self.value.setPlainText(f"مرفوعة بتاريخ {date.today().isoformat()}")

    def _save(self) -> None:
        field = self.flag_type.currentData()
        new_value = self.value.toPlainText()
        old_value = str(self.store.get(field, "") or "")
        if new_value == old_value:
            QMessageBox.information(self, "بدون تغيير", "لم تتغير قيمة الإشارة.")
            return
        try:
            self.client.update_store(self.store["id"], {
                "expected_row_version": self.store.get("row_version"),
                field: new_value,
                "reason": "تحديث من لوحة الإشارات",
            })
        except ApiError as exc:
            error(self, exc)
            return
        QMessageBox.information(self, "تم الحفظ", "تم تحديث الإشارة وتسجيل العملية.")
        self.accept()


class StoreEditDialog(QDialog):
    def __init__(self, client, store: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.store = store
        self.setWindowTitle(f"تحرير الحقول المدارة — متجر رقم {store.get('store_number')}")
        self.setMinimumSize(760, 680)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)

        note = QLabel("حقول الهوية والعنوان غير قابلة للتعديل من هنا.")
        note.setObjectName("muted")
        layout.addWidget(note)

        form_layout_widget = QWidget()
        form = QFormLayout(form_layout_widget)
        form.setLabelAlignment(Qt.AlignRight)
        self.inputs: dict[str, QWidget] = {}
        for key, label, kind in MANAGED_FIELDS:
            widget = QPlainTextEdit() if kind == "text" else QLineEdit()
            widget.setPlainText(str(store.get(key, "") or "")) if kind == "text" else widget.setText(str(store.get(key, "") or ""))
            widget.setMinimumHeight(55 if kind == "text" else 28)
            form.addRow(label, widget)
            self.inputs[key] = widget

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(form_layout_widget)
        layout.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        save = QPushButton("حفظ التغييرات")
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        cancel = QPushButton("إلغاء")
        cancel.clicked.connect(self.reject)
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)

    def _value_of(self, key: str) -> str:
        widget = self.inputs[key]
        return widget.toPlainText() if isinstance(widget, QPlainTextEdit) else widget.text()

    def _save(self) -> None:
        changes = []
        for key, label, _ in MANAGED_FIELDS:
            old = str(self.store.get(key, "") or "")
            new = self._value_of(key)
            if new != old:
                changes.append((key, label, old, new))
        if not changes:
            QMessageBox.information(self, "بدون تغييرات", "لم يتم تعديل أي حقل.")
            return
        lines = [f"سيتم تغيير {label}:\nمن: {old or '—'}\nإلى: {new or '—'}" for _, label, old, new in changes]
        reply = QMessageBox.question(
            self, "تأكيد التغييرات",
            "\n\n".join(lines) + "\n\nهل تريد الحفظ؟",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        payload = {"expected_row_version": self.store.get("row_version")}
        for key, _, _, new in changes:
            payload[key] = new
        try:
            self.client.update_store(self.store["id"], payload)
        except ApiError as exc:
            error(self, exc)
            return
        QMessageBox.information(self, "تم الحفظ", "تم حفظ التغييرات وتسجيلها في سجل التغييرات.")
        self.accept()


class StoreDetailsWindow(QDialog):
    def __init__(self, client, store_id: int, employee: dict, parent=None):
        super().__init__(parent)
        self.client = client
        self.store_id = store_id
        self.employee = employee
        self.store: dict = {}
        self.setWindowTitle("ملف المتجر")
        self.setMinimumSize(1050, 760)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)

        self.header = QLabel("")
        self.header.setObjectName("h2")
        self.header.setWordWrap(True)
        layout.addWidget(self.header)
        self.status_label = QLabel("")
        layout.addWidget(self.status_label)

        self.tabs = QTabWidget()
        self.data_tab = self._build_data_tab()
        self.timeline_tab = QWidget()
        self.corrections_tab = QWidget()
        self.tabs.addTab(self.data_tab, "البيانات")
        self.tabs.addTab(self.timeline_tab, "سجل التغييرات")
        self.tabs.addTab(self.corrections_tab, "طلبات التصحيح")
        layout.addWidget(self.tabs, 1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.edit_btn = QPushButton("تحرير الحقول المدارة")
        self.edit_btn.clicked.connect(self.edit_store)
        self.correct_btn = QPushButton("طلب تصحيح عنوان")
        self.correct_btn.clicked.connect(self.request_correction)
        self.flags_btn = QPushButton("لوحة الإشارات")
        self.flags_btn.clicked.connect(self.open_flags)
        self.print_btn = QPushButton("طباعة / تصدير PDF")
        self.print_btn.clicked.connect(self.print_store)
        self.excel_btn = QPushButton("تصدير Excel")
        self.excel_btn.clicked.connect(self.export_store)
        self.deactivate_btn = QPushButton("إبطال السجل")
        self.deactivate_btn.setObjectName("danger")
        self.deactivate_btn.clicked.connect(self.deactivate)
        self.refresh_btn = QPushButton("تحديث")
        self.refresh_btn.clicked.connect(self.load)
        for button in (
            self.edit_btn, self.flags_btn, self.correct_btn, self.print_btn,
            self.excel_btn, self.deactivate_btn, self.refresh_btn,
        ):
            buttons.addWidget(button)
        layout.addLayout(buttons)

        role = employee.get("role")
        self.edit_btn.setVisible(role in ("manager", "supervisor", "entry"))
        self.flags_btn.setVisible(role in ("manager", "supervisor", "entry"))
        self.correct_btn.setVisible(role in ("manager", "supervisor", "entry"))
        self.deactivate_btn.setVisible(role == "manager")

        self._build_timeline_tab()
        self._build_corrections_tab()
        self.load()

    def _build_data_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(8, 8, 8, 8)
        self.forms: dict[str, dict[str, QLabel]] = {}

        groups = [
            ("identity", "الهوية والعنوان — حقول هوية ثابتة لا تُعدَّل", IDENTITY_FIELDS),
            ("ownership", "الملكية والاستثمار", [
                ("owner", "صاحب المتجر"), ("owner_id_date", "ثبوتية المالك"),
                ("investors", "المستثمر"), ("investors_id_date", "ثبوتية المستثمر"),
            ]),
            ("commercial", "السجل التجاري", [
                ("commercial_register_number", "رقم السجل التجاري"),
                ("commercial_register_date", "تاريخ السجل التجاري"),
            ]),
            ("flags", "الإشارات", [
                ("insurance", "التأمين"), ("benefit", "الانتفاع"), ("seizure", "الحجز"),
                ("other_flags", "أخرى"), ("lawsuit_indicators", "إشارات الدعوى"),
            ]),
            ("description", "الوصف والإدارة", [
                ("folder", "مجلد"), ("store_type", "نوع المتجر"), ("store_date", "تاريخه"),
                ("store_elements", "عناصر المتجر"), ("store_branches", "فروع المتجر"),
                ("managers_and_authorized", "المديرون والمفوضون"), ("notes", "الملاحظات"),
                ("governorate", "المحافظة"),
            ]),
            ("system", "الحالة والنظام", [
                ("created_by_name", "أضافه"), ("created_at", "تاريخ الإضافة"),
                ("updated_at", "آخر تحديث"), ("row_version", "إصدار السجل"),
                ("deactivated_reason", "سبب الإبطال"),
            ]),
        ]
        for key, title, fields in groups:
            box = QGroupBox(title)
            form = QFormLayout(box)
            form.setLabelAlignment(Qt.AlignRight)
            self.forms[key] = {}
            for field, label in fields:
                value_label = QLabel("—")
                value_label.setWordWrap(True)
                value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
                form.addRow(label, value_label)
                self.forms[key][field] = value_label
            layout.addWidget(box)
        layout.addStretch(1)
        scroll.setWidget(content)
        return scroll

    def _build_timeline_tab(self) -> None:
        layout = QVBoxLayout(self.timeline_tab)
        self.timeline_table = make_table(["الوقت", "الموظف", "العملية", "الحقل", "قبل", "بعد", "السبب"])
        layout.addWidget(self.timeline_table)

    def _build_corrections_tab(self) -> None:
        layout = QVBoxLayout(self.corrections_tab)
        self.corrections_table = make_table(["رقم", "الحقل", "القيمة المقترحة", "السبب", "الحالة", "ملاحظة المراجعة"])
        layout.addWidget(self.corrections_table)

    def load(self) -> None:
        try:
            self.store = self.client.get_store(self.store_id)
            audit = self.client.store_audit(self.store_id)
            corrections = self.client.store_corrections(self.store_id)
        except ApiError as exc:
            error(self, exc)
            return

        store = self.store
        self.header.setText(
            f"متجر رقم {store.get('store_number')} — {store.get('address', '')}"
        )
        self.status_label.setText(
            ("الحالة: نشط" if store.get("is_active") else "الحالة: مبطل")
            + (f" — السبب: {store.get('deactivated_reason')}" if store.get("deactivated_reason") else "")
        )
        self.status_label.setObjectName("ok" if store.get("is_active") else "error")
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

        for group, fields in self.forms.items():
            for field, label in fields.items():
                label.setText(_value(store, field))

        rows = []
        for item in audit.get("items", []):
            rows.append([
                item.get("occurred_at"), item.get("employee_name"), item.get("action"),
                item.get("field") or "—", item.get("old_value") or "—",
                item.get("new_value") or "—", item.get("reason") or "—",
            ])
        fill_table(self.timeline_table, rows)

        crows = []
        for item in corrections.get("items", []):
            crows.append([
                item.get("id"), item.get("field_name"), item.get("proposed_value"),
                item.get("reason"), item.get("status"), item.get("review_note") or "—",
            ])
        fill_table(self.corrections_table, crows)

    def edit_store(self) -> None:
        if not self.store.get("is_active"):
            QMessageBox.warning(self, "غير مسموح", "لا يمكن تعديل سجل مبطل.")
            return
        dialog = StoreEditDialog(self.client, self.store, self)
        if dialog.exec() == QDialog.Accepted:
            self.load()

    def open_flags(self) -> None:
        if not self.store.get("is_active"):
            QMessageBox.warning(self, "غير مسموح", "لا يمكن تعديل إشارات سجل مبطل.")
            return
        dialog = FlagsDialog(self.client, self.store, self)
        if dialog.exec() == QDialog.Accepted:
            self.load()

    def request_correction(self) -> None:
        proposed, ok = QInputDialog.getText(
            self, "طلب تصحيح عنوان",
            f"العنوان الحالي:\n{self.store.get('address')}\n\nأدخل العنوان الصحيح:",
        )
        if not ok or not proposed.strip():
            return
        reason, ok = QInputDialog.getText(self, "سبب التصحيح", "سبب إلزامي:")
        if not ok or len(reason.strip()) < 3:
            QMessageBox.warning(self, "تحقق", "سبب التصحيح إلزامي (3 أحرف على الأقل).")
            return
        try:
            self.client.create_correction({
                "store_id": self.store_id,
                "field_name": "address",
                "proposed_value": proposed.strip(),
                "reason": reason.strip(),
            })
        except ApiError as exc:
            error(self, exc)
            return
        QMessageBox.information(self, "تم الإرسال", "أُرسل طلب التصحيح إلى المدير للاعتماد.")
        self.load()

    def print_store(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "حفظ صحيفة المتجر PDF",
            str(Path.home() / f"متجر_{self.store.get('store_number')}.pdf"),
            "PDF (*.pdf)",
        )
        if not path:
            return
        html_text = self._build_print_html()
        document = QTextDocument()
        document.setHtml(html_text)
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        document.print_(printer)
        QMessageBox.information(self, "تم", f"تم حفظ صحيفة المتجر:\n{path}")

    def _build_print_html(self) -> str:
        store = self.store
        def row(label: str, key: str) -> str:
            value = html.escape(str(store.get(key) or "—"))
            return f"<tr><td style='width:28%;background:#f1f5f9;font-weight:bold;'>{html.escape(label)}</td><td>{value}</td></tr>"

        identity = "".join(row(label, key) for key, label in IDENTITY_FIELDS)
        ownership = "".join(row(label, key) for key, label in [
            ("owner", "صاحب المتجر"), ("owner_id_date", "ثبوتية المالك"),
            ("investors", "المستثمر"), ("investors_id_date", "ثبوتية المستثمر"),
        ])
        flags = "".join(row(label, key) for key, label in [
            ("insurance", "التأمين"), ("benefit", "الانتفاع"), ("seizure", "الحجز"),
            ("other_flags", "أخرى"), ("lawsuit_indicators", "إشارات الدعوى"),
        ])
        extra = "".join(row(label, key) for key, label in [
            ("commercial_register_number", "رقم السجل التجاري"),
            ("commercial_register_date", "تاريخ السجل التجاري"),
            ("store_type", "نوع المتجر"), ("store_date", "تاريخه"),
            ("store_elements", "عناصر المتجر"), ("store_branches", "فروع المتجر"),
            ("managers_and_authorized", "المديرون والمفوضون"), ("notes", "الملاحظات"),
            ("created_at", "تاريخ الإضافة"), ("updated_at", "آخر تحديث"),
        ])
        status = "نشط" if store.get("is_active") else "مبطل"
        return f"""
        <html dir="rtl"><head><meta charset="utf-8">
        <style>
          body {{ font-family: 'Segoe UI', 'Arial'; font-size: 11px; direction: rtl; }}
          h1 {{ color:#1f4e78; font-size:18px; text-align:center; margin-bottom:2px; }}
          h2 {{ color:#1f4e78; font-size:13px; background:#e8f0f8; padding:6px; }}
          table {{ width:100%; border-collapse:collapse; margin-bottom:10px; }}
          td {{ border:1px solid #94a3b8; padding:5px; vertical-align:top; }}
          .muted {{ color:#64748b; text-align:center; font-size:10px; }}
        </style></head><body>
        <h1>صحيفة متجر — أمانة السجل التجاري بحلب</h1>
        <p class="muted">رقم المتجر: {store.get('store_number')} — الحالة: {status}</p>
        <h2>الهوية والعنوان</h2><table>{identity}</table>
        <h2>الملكية والاستثمار</h2><table>{ownership}</table>
        <h2>السجل التجاري والوصف</h2><table>{extra}</table>
        <h2>الإشارات</h2><table>{flags}</table>
        <p class="muted">طُبع من نظام سجل المتجر — {store.get('updated_at')}</p>
        </body></html>
        """

    def export_store(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "تصدير بيانات المتجر",
            str(Path.home() / f"متجر_{self.store.get('store_number')}.xlsx"),
            "Excel (*.xlsx)",
        )
        if not path:
            return
        try:
            content = self.client.export_search({
                "store_number": str(self.store.get("store_number")),
                "status": "all",
            })
        except ApiError as exc:
            error(self, exc)
            return
        Path(path).write_bytes(content)
        QMessageBox.information(self, "تم", f"تم تصدير بيانات المتجر:\n{path}")

    def deactivate(self) -> None:
        if self.employee.get("role") != "manager":
            QMessageBox.warning(self, "غير مسموح", "إبطال السجل للمدير فقط.")
            return
        if not self.store.get("is_active"):
            QMessageBox.warning(self, "تنبيه", "السجل مبطل مسبقًا.")
            return
        reason, ok = QInputDialog.getMultiLineText(self, "إبطال السجل", "سبب الإبطال (إلزامي):")
        if not ok or len(reason.strip()) < 3:
            QMessageBox.warning(self, "تحقق", "سبب الإبطال إلزامي.")
            return
        reply = QMessageBox.question(
            self, "تأكيد الإبطال",
            "سيتم إبطال السجل دون حذفه، مع تسجيل العملية باسمك.\nهل تريد المتابعة؟",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        try:
            self.client.deactivate_store(self.store_id, reason.strip())
        except ApiError as exc:
            error(self, exc)
            return
        QMessageBox.information(self, "تم", "تم إبطال السجل وتسجيل العملية.")
        self.load()
