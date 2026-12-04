"""شاشة الدخول المشتركة: اختيار قاعدة البيانات + دخول + فرض تغيير كلمة المرور."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import APP_NAMES, load_config, save_config
from ..db import Database
from ..employees import create_employee_record
from ..errors import DBError, ServiceError
from ..service import Service
from .widgets import error


class ChangePasswordDialog(QDialog):
    def __init__(self, service: Service, parent=None, forced: bool = True):
        super().__init__(parent)
        self.service = service
        self.setWindowTitle("تغيير كلمة المرور")
        self.setMinimumWidth(420)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)

        title = QLabel("يجب تغيير كلمة المرور قبل المتابعة" if forced else "تغيير كلمة المرور")
        title.setObjectName("h2")
        layout.addWidget(title)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.current_edit = QLineEdit()
        self.current_edit.setEchoMode(QLineEdit.Password)
        self.new_edit = QLineEdit()
        self.new_edit.setEchoMode(QLineEdit.Password)
        self.confirm_edit = QLineEdit()
        self.confirm_edit.setEchoMode(QLineEdit.Password)
        form.addRow("كلمة المرور الحالية", self.current_edit)
        form.addRow("كلمة المرور الجديدة", self.new_edit)
        form.addRow("تأكيد كلمة المرور", self.confirm_edit)
        layout.addLayout(form)

        hint = QLabel("8 أحرف على الأقل، وتحتوي حرفًا ورقمًا.")
        hint.setObjectName("muted")
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        save_btn = QPushButton("حفظ كلمة المرور")
        save_btn.setObjectName("primary")
        cancel = QPushButton("إلغاء")
        buttons.addWidget(save_btn)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)

        save_btn.clicked.connect(self._save)
        cancel.clicked.connect(self.reject)

    def _save(self) -> None:
        new = self.new_edit.text()
        if len(new) < 8 or not any(ch.isdigit() for ch in new) or not any(ch.isalpha() for ch in new):
            QMessageBox.warning(self, "تحقق", "كلمة المرور 8 أحرف على الأقل وتحتوي حرفًا ورقمًا.")
            return
        if new != self.confirm_edit.text():
            QMessageBox.warning(self, "تحقق", "تأكيد كلمة المرور غير مطابق.")
            return
        try:
            self.service.change_password(self.current_edit.text(), new)
        except Exception as exc:
            error(self, exc)
            return
        self.accept()


class FirstRunDialog(QDialog):
    """إنشاء حساب المدير الأول عند إنشاء قاعدة بيانات جديدة (تطبيق الإدارة)."""

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("إنشاء حساب المدير")
        self.setMinimumWidth(440)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)

        title = QLabel("قاعدة بيانات جديدة — أنشئ حساب المدير")
        title.setObjectName("h2")
        layout.addWidget(title)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.username = QLineEdit()
        self.full_name = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.Password)
        form.addRow("اسم الدخول", self.username)
        form.addRow("الاسم الثلاثي", self.full_name)
        form.addRow("كلمة المرور", self.password)
        form.addRow("تأكيد كلمة المرور", self.confirm)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        create_btn = QPushButton("إنشاء الحساب")
        create_btn.setObjectName("primary")
        cancel = QPushButton("إلغاء")
        buttons.addWidget(create_btn)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        create_btn.clicked.connect(self._create)
        cancel.clicked.connect(self.reject)

    def _create(self) -> None:
        if self.password.text() != self.confirm.text():
            QMessageBox.warning(self, "تحقق", "تأكيد كلمة المرور غير مطابق.")
            return
        try:
            result = create_employee_record(
                self.db,
                {
                    "username": self.username.text(),
                    "full_name": self.full_name.text(),
                    "role": "manager",
                    "password": self.password.text(),
                },
                actor=None,
                machine="first-run",
                app=APP_NAMES["admin"],
            )
        except Exception as exc:
            error(self, exc)
            return
        QMessageBox.information(
            self, "تم الإنشاء",
            f"تم إنشاء حساب المدير: {result['username']}\nسجّل الدخول الآن.",
        )
        self.accept()


class LoginWindow(QWidget):
    logged_in = Signal(object, dict)

    def __init__(self, app_kind: str):
        super().__init__()
        self.app_kind = app_kind
        self.app_name = APP_NAMES[app_kind]
        self.config = load_config(app_kind)
        self._service: Service | None = None
        self.setWindowTitle(f"نظام سجل المتجر — {self.app_name}")
        self.setMinimumSize(470, 640)
        self.setLayoutDirection(Qt.RightToLeft)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(14)

        title = QLabel("نظام سجل المتجر")
        title.setObjectName("h1")
        title.setAlignment(Qt.AlignCenter)
        subtitle = QLabel("أمانة السجل التجاري بحلب")
        subtitle.setObjectName("muted")
        subtitle.setAlignment(Qt.AlignCenter)
        app_label = QLabel(self.app_name)
        app_label.setObjectName("h3")
        app_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(app_label)

        db_box = QGroupBox("قاعدة البيانات")
        db_form = QFormLayout(db_box)
        db_form.setLabelAlignment(Qt.AlignRight)
        self.db_label = QLabel(self._short_path())
        self.db_label.setWordWrap(True)
        db_form.addRow("الملف:", self.db_label)
        row = QHBoxLayout()
        browse_btn = QPushButton("اختيار ملف قاعدة البيانات")
        browse_btn.clicked.connect(self._browse)
        self.new_db_btn = QPushButton("قاعدة بيانات جديدة")
        self.new_db_btn.setObjectName("primary")
        self.new_db_btn.clicked.connect(self._new_db)
        self.new_db_btn.setVisible(app_kind == "admin")
        row.addWidget(browse_btn)
        row.addWidget(self.new_db_btn)
        db_form.addRow(row)
        check_btn = QPushButton("فحص قاعدة البيانات")
        check_btn.clicked.connect(self._check)
        db_form.addRow(check_btn)
        layout.addWidget(db_box)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.username_edit = QLineEdit()
        if self.config.get("remember_username"):
            self.username_edit.setText(self.config.get("last_username", ""))
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.returnPressed.connect(self._login)
        form.addRow("اسم المستخدم", self.username_edit)
        form.addRow("كلمة المرور", self.password_edit)
        layout.addLayout(form)

        self.remember_check = QCheckBox("تذكّر اسم المستخدم")
        self.remember_check.setChecked(bool(self.config.get("remember_username", True)))
        layout.addWidget(self.remember_check)

        self.message = QLabel("")
        self.message.setObjectName("error")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)

        layout.addStretch(1)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.login_btn = QPushButton("دخول")
        self.login_btn.setObjectName("primary")
        self.login_btn.setMinimumHeight(38)
        self.login_btn.clicked.connect(self._login)
        buttons.addWidget(self.login_btn)
        layout.addLayout(buttons)

        footer = QLabel("قاعدة بيانات واحدة مشتركة — لا يحتاج النظام خادمًا ولا إنترنت")
        footer.setObjectName("muted")
        footer.setAlignment(Qt.AlignCenter)
        layout.addWidget(footer)

    def _short_path(self) -> str:
        return str(self.config.get("db_path", ""))

    def _save(self) -> None:
        save_config(self.app_kind, self.config)

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "اختيار ملف قاعدة البيانات", str(Path.home()),
            "قاعدة البيانات (*.db *.sqlite);;كل الملفات (*)",
        )
        if path:
            self.config["db_path"] = path
            self._save()
            self.db_label.setText(path)

    def _new_db(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "إنشاء قاعدة بيانات جديدة", str(Path.home() / "sejel.db"), "SQLite (*.db)"
        )
        if not path:
            return
        try:
            db = Database(path)
            db.open(create=True)
        except Exception as exc:
            error(self, exc)
            return
        dialog = FirstRunDialog(db, self)
        accepted = dialog.exec() == QDialog.Accepted
        db.close()
        if accepted:
            self.config["db_path"] = path
            self._save()
            self.db_label.setText(path)
            self.message.setText("تم إنشاء قاعدة البيانات وحساب المدير — سجّل الدخول الآن.")

    def _check(self) -> None:
        try:
            db = Database(self.config["db_path"])
            db.open()
            stores = db.scalar("SELECT COUNT(*) FROM stores") or 0
            employees = db.scalar("SELECT COUNT(*) FROM employees") or 0
            db.close()
        except (DBError, ServiceError) as exc:
            error(self, exc)
            return
        except Exception as exc:
            error(self, exc)
            return
        QMessageBox.information(
            self, "فحص قاعدة البيانات",
            f"قاعدة البيانات سليمة ومتصلة.\nعدد المتاجر: {stores}\nعدد الموظفين: {employees}",
        )

    def _login(self) -> None:
        self.message.setText("")
        username = self.username_edit.text().strip()
        if not username or not self.password_edit.text():
            self.message.setText("أدخل اسم المستخدم وكلمة المرور.")
            return

        db_path = Path(self.config["db_path"])
        if not db_path.exists():
            if self.app_kind == "admin":
                self.message.setText("ملف قاعدة البيانات غير موجود. أنشئ قاعدة جديدة أو اختر الملف الصحيح.")
            else:
                self.message.setText("ملف قاعدة البيانات غير موجود — راجع المسار مع المدير.")
            return

        try:
            db = Database(db_path)
            db.open()
            if db.scalar("SELECT COUNT(*) FROM employees") == 0:
                db.close()
                self.message.setText(
                    "لا توجد حسابات في قاعدة البيانات — شغّل تطبيق الإدارة لإنشاء حساب المدير أولًا."
                )
                return
            service = Service(db, self.app_name, self.config.get("device_name"))
            result = service.login(username, self.password_edit.text())
        except (DBError, ServiceError) as exc:
            self.message.setText(str(exc.message if isinstance(exc, ServiceError) else exc))
            return
        except Exception as exc:
            self.message.setText(str(exc))
            return

        if self.app_kind == "admin" and result["employee"]["role"] != "manager":
            service.logout()
            db.close()
            self.message.setText("تطبيق الإدارة للمدير فقط — استخدم تطبيق المستخدمين.")
            return

        if result["must_change"]:
            dialog = ChangePasswordDialog(service, self, forced=True)
            if dialog.exec() != QDialog.Accepted:
                service.logout()
                db.close()
                self.message.setText("يجب تغيير كلمة المرور للمتابعة.")
                return
            result = {"employee": service.employee, "must_change": False, "registry": result["registry"]}

        self.config["remember_username"] = self.remember_check.isChecked()
        self.config["last_username"] = username if self.remember_check.isChecked() else ""
        self._save()
        self.password_edit.clear()

        if self._service is not None:
            try:
                self._service.db.close()
            except Exception:
                pass
        self._service = service
        self.logged_in.emit(service, result)
