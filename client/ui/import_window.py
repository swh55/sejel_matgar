"""شاشة الاستيراد من Excel — للمدير."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..api_client import ApiError
from .widgets import error, fill_table, make_table


class ImportWindow(QWidget):
    def __init__(self, client, main_window=None, parent=None):
        super().__init__(parent)
        self.client = client
        self.file_path = ""
        self.report_filename = ""
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        note = QLabel(
            "استورد ملفًا بقالب ثابت. تتم المعالجة على دفعات 500 سجلًا، "
            "والسجلات المرفوضة أو التي تحتاج مراجعة لا تُدرج وتظهر في تقرير الأخطاء."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        layout.addWidget(note)

        row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("لم يتم اختيار ملف")
        browse_btn = QPushButton("اختيار ملف XLSX")
        browse_btn.clicked.connect(self.browse)
        import_btn = QPushButton("بدء الاستيراد")
        import_btn.setObjectName("primary")
        import_btn.clicked.connect(self.run_import)
        template_btn = QPushButton("تنزيل القالب")
        template_btn.clicked.connect(self.download_template)
        row.addWidget(self.path_edit, 1)
        row.addWidget(browse_btn)
        row.addWidget(import_btn)
        row.addWidget(template_btn)
        layout.addLayout(row)

        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        self.summary.setObjectName("h3")
        layout.addWidget(self.summary)

        self.errors_table = make_table(["رقم الصف", "رقم المتجر", "السبب"])
        layout.addWidget(self.errors_table, 1)

        report_row = QHBoxLayout()
        self.report_label = QLabel("")
        self.report_label.setWordWrap(True)
        report_row.addWidget(self.report_label, 1)
        self.download_report_btn = QPushButton("تنزيل تقرير الأخطاء")
        self.download_report_btn.setEnabled(False)
        self.download_report_btn.clicked.connect(self.download_report)
        report_row.addWidget(self.download_report_btn)
        layout.addLayout(report_row)

    def browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "اختيار ملف الاستيراد", str(Path.home()), "Excel (*.xlsx *.xlsm)"
        )
        if path:
            self.file_path = path
            self.path_edit.setText(path)

    def download_template(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "حفظ قالب الاستيراد", str(Path.home() / "import_template.xlsx"), "Excel (*.xlsx)"
        )
        if not path:
            return
        try:
            content = self.client.download_template()
        except ApiError as exc:
            error(self, exc)
            return
        Path(path).write_bytes(content)
        QMessageBox.information(self, "تم", f"تم حفظ القالب:\n{path}")

    def run_import(self) -> None:
        if not self.file_path:
            QMessageBox.warning(self, "تحقق", "اختر ملف XLSX أولًا.")
            return
        try:
            result = self.client.import_xlsx(self.file_path)
        except ApiError as exc:
            error(self, exc)
            return
        self.summary.setText(
            f"الملف: {result.get('file_name')}\n"
            f"إجمالي السجلات: {result.get('total_rows')} — المدرجة: {result.get('inserted')} — "
            f"المرفوضة: {result.get('rejected')} — تحتاج مراجعة: {result.get('review')} — "
            f"الدفعات: {result.get('batches')}"
        )
        rows = []
        for line in result.get("errors", [])[:500]:
            rows.append(["", "", line])
        for line in result.get("review_items", [])[:500]:
            rows.append(["", "", "مراجعة: " + line])
        fill_table(self.errors_table, rows)

        report_path = result.get("report_path", "")
        self.report_filename = Path(report_path).name if report_path else ""
        self.report_label.setText(f"تقرير الاستيراد: {self.report_filename or '—'}")
        self.download_report_btn.setEnabled(bool(self.report_filename))
        QMessageBox.information(self, "اكتمل الاستيراد", "راجع الملخص وتقرير الأخطاء.")

    def download_report(self) -> None:
        if not self.report_filename:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "حفظ تقرير الاستيراد",
            str(Path.home() / self.report_filename), "Excel (*.xlsx)"
        )
        if not path:
            return
        try:
            content = self.client.download_import_report(self.report_filename)
        except ApiError as exc:
            error(self, exc)
            return
        Path(path).write_bytes(content)
        QMessageBox.information(self, "تم", f"تم حفظ التقرير:\n{path}")

    def refresh(self) -> None:
        return
