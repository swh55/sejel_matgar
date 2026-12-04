"""معالج إضافة متجر من ثلاث خطوات مع فحص تكرار حي."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTextEdit,
    QVBoxLayout,
    QWizard,
    QWizardPage,
)

from ..api_client import ApiError
from .widgets import error


class IdentityPage(QWizardPage):
    def __init__(self, wizard: "StoreWizard"):
        super().__init__(wizard)
        self.wizard = wizard
        self.setTitle("الخطوة 1: الهوية والعنوان")
        self.setSubTitle("حقول الهوية ثابتة بعد القيد — لا يمكن تعديلها إلا عبر تصحيح معتمد.")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        self.store_number = QLineEdit()
        self.address = QLineEdit()
        self.area = QLineEdit()
        self.minutes = QLineEdit()
        self.subdivision = QLineEdit()
        self.plot = QLineEdit()
        self.neighborhood = QLineEdit()
        self.street = QLineEdit()
        self.shop = QLineEdit()
        self.building = QLineEdit()
        self.doors = QLineEdit()
        self.override_reason = QLineEdit()
        self.override_reason.setEnabled(wizard.can_override)

        form.addRow("رقم المتجر *", self.store_number)
        form.addRow("العنوان التفصيلي *", self.address)
        form.addRow("المنطقة العقارية", self.area)
        form.addRow("رقم المحضر", self.minutes)
        form.addRow("رقم المقسم", self.subdivision)
        form.addRow("القطعة", self.plot)
        form.addRow("الحي", self.neighborhood)
        form.addRow("الشارع", self.street)
        form.addRow("رقم الحانوت", self.shop)
        form.addRow("البناء", self.building)
        form.addRow("الأبواب", self.doors)
        if wizard.can_override:
            form.addRow("سبب تجاوز التطابق الجزئي", self.override_reason)
        layout.addLayout(form)

        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setObjectName("muted")
        layout.addWidget(self.result_label)

        self.registerField("store_number*", self.store_number)
        self.registerField("address*", self.address)

    def validatePage(self) -> bool:
        data = self.wizard.page1_data()
        if not data["store_number"].strip():
            QMessageBox.warning(self, "تحقق", "رقم المتجر إلزامي.")
            return False
        if not data["address"].strip():
            QMessageBox.warning(self, "تحقق", "العنوان إلزامي.")
            return False
        try:
            check = self.wizard.client.duplicate_check(data)
        except ApiError as exc:
            error(self, exc)
            return False

        self.wizard.last_check = check
        if check.get("exact_number"):
            existing = check["exact_number"]
            QMessageBox.critical(
                self, "تكرار رقم المتجر",
                f"رقم المتجر موجود مسبقًا ضمن الأمانة (رقم {existing.get('store_number')}).\n"
                f"العنوان: {existing.get('address')}",
            )
            return False
        if check.get("exact_fingerprint"):
            existing = check["exact_fingerprint"]
            QMessageBox.critical(
                self, "تكرار بصمة الموقع",
                f"بصمة الموقع العقاري مطابقة للمتجر رقم {existing.get('store_number')}.\nلا يمكن الحفظ.",
            )
            return False

        notes = []
        if check.get("partial_matches"):
            matches = "\n".join(
                f"• رقم {m.get('store_number')}: {m.get('address')}" for m in check["partial_matches"][:5]
            )
            if not self.wizard.can_override:
                QMessageBox.warning(
                    self, "تطابق جزئي",
                    f"توجد مطابقات جزئية محتملة:\n{matches}\n\n"
                    "لا تملك صلاحية التجاوز. راجع المشرف أو المدير.",
                )
                return False
            if not self.override_reason.text().strip():
                QMessageBox.warning(
                    self, "تطابق جزئي",
                    f"توجد مطابقات جزئية محتملة:\n{matches}\n\nأدخل سبب عدم التطابق للمتابعة.",
                )
                return False
            notes.append(f"سيتم تجاوز التطابق الجزئي بسبب: {self.override_reason.text().strip()}")

        for warn in check.get("warnings", []):
            notes.append(warn)
        for warn in check.get("name_warnings", []):
            notes.append(warn.get("message", ""))
        self.result_label.setText("\n".join(notes))
        return True


class OwnershipPage(QWizardPage):
    def __init__(self, wizard: "StoreWizard"):
        super().__init__(wizard)
        self.setTitle("الخطوة 2: الملكية والاستثمار")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.owner = QTextEdit()
        self.owner.setMaximumHeight(60)
        self.owner_id_date = QLineEdit()
        self.investors = QTextEdit()
        self.investors.setMaximumHeight(60)
        self.investors_id_date = QLineEdit()
        self.cr_number = QLineEdit()
        self.cr_date = QLineEdit()
        form.addRow("صاحب المتجر", self.owner)
        form.addRow("ثبوتية المالك وتاريخها", self.owner_id_date)
        form.addRow("المستثمر", self.investors)
        form.addRow("ثبوتية المستثمر وتاريخها", self.investors_id_date)
        form.addRow("رقم السجل التجاري", self.cr_number)
        form.addRow("تاريخ السجل التجاري", self.cr_date)
        layout.addLayout(form)

    def initializePage(self) -> None:
        pass


class DescriptionPage(QWizardPage):
    def __init__(self, wizard: "StoreWizard"):
        super().__init__(wizard)
        self.setTitle("الخطوة 3: الوصف والإشارات")
        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.store_type = QComboBox()
        self.store_type.setEditable(True)
        self.store_type.addItems(["متجر نهائي", "يحتاج تدقيق", "غير محدد"])
        self.folder = QLineEdit()
        self.store_date = QLineEdit()
        self.insurance = QLineEdit()
        self.benefit = QLineEdit()
        self.seizure = QLineEdit()
        self.other_flags = QLineEdit()
        self.lawsuit = QLineEdit()
        self.elements = QTextEdit()
        self.elements.setMaximumHeight(70)
        self.branches = QLineEdit()
        self.managers = QLineEdit()
        self.notes = QTextEdit()
        self.notes.setMaximumHeight(90)
        self.governorate = QLineEdit()

        form.addRow("نوع المتجر", self.store_type)
        form.addRow("مجلد", self.folder)
        form.addRow("تاريخه", self.store_date)
        form.addRow("التأمين", self.insurance)
        form.addRow("الانتفاع", self.benefit)
        form.addRow("الحجز", self.seizure)
        form.addRow("أخرى", self.other_flags)
        form.addRow("إشارات الدعوى", self.lawsuit)
        form.addRow("عناصر المتجر", self.elements)
        form.addRow("فروع المتجر", self.branches)
        form.addRow("المديرون والمفوضون", self.managers)
        form.addRow("الملاحظات", self.notes)
        form.addRow("المحافظة", self.governorate)
        layout.addLayout(form)


class StoreWizard(QWizard):
    def __init__(self, client, employee, parent=None):
        super().__init__(parent)
        self.client = client
        self.employee = employee
        self.can_override = employee.get("role") in ("manager", "supervisor")
        self.last_check: dict = {}
        self.created_store_id: int | None = None
        self.setWindowTitle("إضافة متجر جديد")
        self.setMinimumSize(900, 700)
        self.setLayoutDirection(Qt.RightToLeft)
        self.setWizardStyle(QWizard.ClassicStyle)
        self.setButtonText(QWizard.FinishButton, "حفظ المتجر")
        self.setButtonText(QWizard.CancelButton, "إلغاء")
        self.setButtonText(QWizard.NextButton, "التالي")
        self.setButtonText(QWizard.BackButton, "السابق")

        self.page1 = IdentityPage(self)
        self.page2 = OwnershipPage(self)
        self.page3 = DescriptionPage(self)
        self.addPage(self.page1)
        self.addPage(self.page2)
        self.addPage(self.page3)

    def page1_data(self) -> dict:
        return {
            "store_number": self.page1.store_number.text().strip(),
            "address": self.page1.address.text(),
            "real_estate_area": self.page1.area.text(),
            "minutes_number": self.page1.minutes.text(),
            "subdivision_number": self.page1.subdivision.text(),
            "plot": self.page1.plot.text(),
            "neighborhood": self.page1.neighborhood.text(),
            "street": self.page1.street.text(),
            "shop_number": self.page1.shop.text(),
            "building": self.page1.building.text(),
            "doors": self.page1.doors.text(),
        }

    def payload(self) -> dict:
        data = self.page1_data()
        data.update({
            "owner": self.page2.owner.toPlainText(),
            "owner_id_date": self.page2.owner_id_date.text(),
            "investors": self.page2.investors.toPlainText(),
            "investors_id_date": self.page2.investors_id_date.text(),
            "commercial_register_number": self.page2.cr_number.text(),
            "commercial_register_date": self.page2.cr_date.text(),
            "store_type": self.page3.store_type.currentText(),
            "folder": self.page3.folder.text(),
            "store_date": self.page3.store_date.text(),
            "insurance": self.page3.insurance.text(),
            "benefit": self.page3.benefit.text(),
            "seizure": self.page3.seizure.text(),
            "other_flags": self.page3.other_flags.text(),
            "lawsuit_indicators": self.page3.lawsuit.text(),
            "store_elements": self.page3.elements.toPlainText(),
            "store_branches": self.page3.branches.text(),
            "managers_and_authorized": self.page3.managers.text(),
            "notes": self.page3.notes.toPlainText(),
            "governorate": self.page3.governorate.text(),
        })
        if self.can_override:
            data["override_reason"] = self.page1.override_reason.text()
        return data

    def accept(self) -> None:
        if not self.page1.validatePage():
            return
        try:
            result = self.client.create_store(self.payload())
        except ApiError as exc:
            error(self, exc)
            return
        self.created_store_id = result.get("store", {}).get("id")
        QMessageBox.information(self, "تم الحفظ", "تمت إضافة المتجر بنجاح وسيُفتح ملفه.")
        super().accept()
