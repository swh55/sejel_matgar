"""شاشة البحث والتصفية مع ترقيم الصفحات والفرز والتصدير."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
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

HEADERS = [
    ("store_number", "رقم المتجر"),
    ("address", "العنوان"),
    ("owner", "صاحب المتجر"),
    ("investors", "المستثمر"),
    ("commercial_register_number", "السجل التجاري"),
    ("store_type", "نوع المتجر"),
    ("is_active", "الحالة"),
    ("flags", "الإشارات"),
]


class SearchWindow(QWidget):
    def __init__(self, client, main_window, parent=None):
        super().__init__(parent if parent is not None else main_window)
        self.client = client
        self.main_window = main_window
        self.page = 1
        self.sort_by = "store_number"
        self.sort_dir = "asc"
        self.setLayoutDirection(Qt.RightToLeft)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)

        filters_box = QGroupBox("معايير البحث")
        grid = QGridLayout(filters_box)
        grid.setContentsMargins(12, 16, 12, 12)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.store_number = QLineEdit()
        self.owner = QLineEdit()
        self.investors = QLineEdit()
        self.address = QLineEdit()
        self.cr_number = QLineEdit()
        self.notes = QLineEdit()
        self.area = QLineEdit()
        self.governorate = QLineEdit()
        self.date_from = QLineEdit()
        self.date_from.setPlaceholderText("YYYY-MM-DD")
        self.date_to = QLineEdit()
        self.date_to.setPlaceholderText("YYYY-MM-DD")
        self.store_type = QComboBox()
        self.store_type.addItems(["", "متجر نهائي", "يحتاج تدقيق", "غير محدد"])
        self.status = QComboBox()
        self.status.addItem("نشط", "active")
        self.status.addItem("مبطل", "inactive")
        self.status.addItem("الكل", "all")
        self.page_size = QComboBox()
        self.page_size.addItems(["20", "50", "100"])

        fields = [
            ("رقم المتجر", self.store_number, 0, 0),
            ("صاحب المتجر", self.owner, 0, 2),
            ("المستثمر", self.investors, 0, 4),
            ("العنوان", self.address, 1, 0),
            ("رقم السجل التجاري", self.cr_number, 1, 2),
            ("الملاحظات", self.notes, 1, 4),
            ("المنطقة العقارية", self.area, 2, 0),
            ("المحافظة", self.governorate, 2, 2),
            ("نوع المتجر", self.store_type, 2, 4),
            ("من تاريخ", self.date_from, 3, 0),
            ("إلى تاريخ", self.date_to, 3, 2),
            ("الحالة", self.status, 3, 4),
        ]
        for label, widget, row, col in fields:
            caption = QLabel(label)
            caption.setObjectName("field_label")
            grid.addWidget(caption, row * 2, col)
            grid.addWidget(widget, row * 2 + 1, col)

        flags_layout = QHBoxLayout()
        self.flag_checks: dict[str, QCheckBox] = {}
        for key, label in [
            ("seizure", "عليها حجز"),
            ("insurance", "عليها تأمين"),
            ("benefit", "عليها انتفاع"),
            ("lawsuit", "عليها دعوى"),
            ("other", "أخرى"),
            ("none", "بلا أي إشارة"),
        ]:
            check = QCheckBox(label)
            self.flag_checks[key] = check
            flags_layout.addWidget(check)
        grid.addWidget(QLabel("الإشارات"), 8, 0)
        grid.addLayout(flags_layout, 9, 0, 1, 6)

        layout.addWidget(filters_box)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        search_btn = QPushButton("بحث")
        search_btn.setObjectName("primary")
        search_btn.clicked.connect(lambda: self.search(1))
        reset_btn = QPushButton("مسح الفلاتر")
        reset_btn.clicked.connect(self.reset_filters)
        export_btn = QPushButton("تصدير النتائج إلى Excel")
        export_btn.clicked.connect(self.export_results)
        buttons.addWidget(search_btn)
        buttons.addWidget(reset_btn)
        buttons.addWidget(export_btn)
        layout.addLayout(buttons)

        self.result_label = QLabel("")
        self.result_label.setObjectName("muted")
        layout.addWidget(self.result_label)
        self.fuzzy_label = QLabel("")
        self.fuzzy_label.setObjectName("warning")
        layout.addWidget(self.fuzzy_label)

        self.table = make_table([label for _, label in HEADERS], stretch_last=True)
        self.columns_btn = add_column_toggles(self.table, buttons)
        self.table.horizontalHeader().sectionClicked.connect(self._sort_clicked)
        self.table.doubleClicked.connect(self._open_selected)
        layout.addWidget(self.table, 1)

        self.nav = PageNav(self, on_change=self.search)
        layout.addWidget(self.nav)

    def _flags_param(self) -> str:
        if self.flag_checks["none"].isChecked():
            return "none"
        return ",".join(key for key, check in self.flag_checks.items() if key != "none" and check.isChecked())

    def params(self) -> dict:
        return {
            "page": self.page,
            "page_size": self.page_size.currentText(),
            "sort_by": self.sort_by,
            "sort_dir": self.sort_dir,
            "store_number": self.store_number.text().strip(),
            "owner": self.owner.text().strip(),
            "investors": self.investors.text().strip(),
            "address": self.address.text().strip(),
            "commercial_register_number": self.cr_number.text().strip(),
            "notes": self.notes.text().strip(),
            "real_estate_area": self.area.text().strip(),
            "governorate": self.governorate.text().strip(),
            "store_type": self.store_type.currentText(),
            "status": self.status.currentData(),
            "date_from": self.date_from.text().strip(),
            "date_to": self.date_to.text().strip(),
            "flags": self._flags_param(),
        }

    def search(self, page: int | None = None) -> None:
        if page is not None:
            self.page = page
        try:
            data = self.client.search_stores(self.params())
        except ApiError as exc:
            error(self, exc)
            return
        rows = []
        tooltips = []
        for store in data.get("items", []):
            flags = "، ".join(
                label for key, label in [
                    ("seizure", "حجز"), ("insurance", "تأمين"), ("benefit", "انتفاع"),
                    ("lawsuit_indicators", "دعوى"), ("other_flags", "أخرى"),
                ] if store.get(key)
            ) or "—"
            rows.append([
                store.get("store_number"),
                store.get("address"),
                store.get("owner"),
                store.get("investors"),
                store.get("commercial_register_number"),
                store.get("store_type"),
                "نشط" if store.get("is_active") else "مبطل",
                flags,
            ])
            tooltips.append(store.get("notes", ""))
        fill_table(self.table, rows, tooltips)
        for row_index, store in enumerate(data.get("items", [])):
            item = self.table.item(row_index, 0)
            if item is not None:
                item.setData(Qt.UserRole, store.get("id"))
        self.result_label.setText(f"إجمالي النتائج: {data.get('total', 0)}")
        self.fuzzy_label.setText("تم استخدام بحث تقريبي بسبب عدم وجود تطابق حرفي." if data.get("fuzzy_used") else "")
        self.nav.set_state(data.get("page", 1), data.get("pages", 1))

    def refresh(self) -> None:
        self.search(1)

    def reset_filters(self) -> None:
        for edit in (
            self.store_number, self.owner, self.investors, self.address,
            self.cr_number, self.notes, self.area, self.governorate,
            self.date_from, self.date_to,
        ):
            edit.clear()
        self.store_type.setCurrentIndex(0)
        self.status.setCurrentIndex(0)
        for check in self.flag_checks.values():
            check.setChecked(False)
        self.sort_by = "store_number"
        self.sort_dir = "asc"
        self.search(1)

    def _sort_clicked(self, column: int) -> None:
        key = HEADERS[column][0]
        if key in ("flags",):
            return
        if key == "is_active":
            key = "is_active"
        if self.sort_by == key:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_by = key
            self.sort_dir = "asc"
        self.search(1)

    def _open_selected(self, index) -> None:
        row = index.row()
        item = self.table.item(row, 0)
        if item is not None:
            store_id = item.data(Qt.UserRole)
            if store_id:
                self.main_window.open_store(int(store_id))

    def export_results(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "حفظ ملف Excel", str(Path.home() / "نتائج_البحث.xlsx"), "Excel (*.xlsx)"
        )
        if not path:
            return
        try:
            content = self.client.export_search({k: v for k, v in self.params().items() if k not in ("page", "page_size", "sort_by", "sort_dir")})
        except ApiError as exc:
            error(self, exc)
            return
        Path(path).write_bytes(content)
        from .widgets import info
        info(self, "تم التصدير", f"تم حفظ الملف:\n{path}")
