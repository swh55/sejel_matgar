"""شاشة تسجيل الدخول مع فحص الاتصال وفرض تغيير كلمة المرور."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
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

from ..api_client import ApiClient, ApiError, load_config, save_config
from .widgets import error


class ChangePasswordDialog(QDialog):
    def __init__(self, client: ApiClient, parent=None, forced: bool = True):
        super().__init__(parent)
        self.client = client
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
        self.save_btn = QPushButton("حفظ كلمة المرور")
        self.save_btn.setObjectName("primary")
        cancel = QPushButton("إلغاء")
        buttons.addWidget(self.save_btn)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)

        self.save_btn.clicked.connect(self._save)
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
            self.client.change_password(self.current_edit.text(), new)
        except Exception as exc:
            error(self, exc)
            return
        self.accept()


class LoginWindow(QWidget):
    logged_in = Signal(object, dict)

    def __init__(self):
        super().__init__()
        self.config = load_config()
        self.setWindowTitle("نظام سجل المتجر — تسجيل الدخول")
        self.setMinimumSize(460, 560)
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
        layout.addWidget(title)
        layout.addWidget(subtitle)

        server_box = QGroupBox("إعداد الاتصال بالخادم")
        server_form = QFormLayout(server_box)
        server_form.setLabelAlignment(Qt.AlignRight)
        self.server_edit = QLineEdit(self.config.get("server_url", "http://127.0.0.1:8000"))
        self.device_edit = QLineEdit(self.config.get("device_name", "PC-REGISTRY-01"))
        server_form.addRow("عنوان الخادم", self.server_edit)
        server_form.addRow("اسم الجهاز", self.device_edit)
        layout.addWidget(server_box)

        test_btn = QPushButton("اختبار الاتصال")
        test_btn.clicked.connect(self._test_connection)
        layout.addWidget(test_btn)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        self.username_edit = QLineEdit()
        self.username_edit.setText(self.config.get("last_username", "") if self.config.get("remember_username") else "")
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

        footer = QLabel("يعمل داخل الشبكة المحلية فقط — لا يُرسل أي شيء إلى الإنترنت")
        footer.setObjectName("muted")
        footer.setAlignment(Qt.AlignCenter)
        layout.addWidget(footer)

    def _client(self) -> ApiClient:
        config = {
            **self.config,
            "server_url": self.server_edit.text().strip().rstrip("/"),
            "device_name": self.device_edit.text().strip() or "desktop-client",
            "remember_username": self.remember_check.isChecked(),
        }
        if self.remember_check.isChecked():
            config["last_username"] = self.username_edit.text().strip()
        else:
            config["last_username"] = ""
        self.config = config
        save_config(config)
        return ApiClient(config["server_url"], config.get("timeout_seconds", 20), config.get("verify_ssl", True))

    def _test_connection(self) -> None:
        client = self._client()
        try:
            health = client.health()
            QMessageBox.information(self, "الاتصال", f"تم الاتصال بالخادم بنجاح.\n{health.get('app', '')}")
        except Exception as exc:
            error(self, exc)

    def _login(self) -> None:
        if not self.username_edit.text().strip() or not self.password_edit.text():
            self.message.setText("أدخل اسم المستخدم وكلمة المرور.")
            return
        client = self._client()
        try:
            data = client.login(self.username_edit.text().strip(), self.password_edit.text())
        except ApiError as exc:
            self.message.setText(exc.message)
            return
        except Exception as exc:
            self.message.setText(str(exc))
            return

        self.message.setText("")
        if data.get("must_change"):
            dialog = ChangePasswordDialog(client, self, forced=True)
            if dialog.exec() != QDialog.Accepted:
                try:
                    client.logout()
                except Exception:
                    pass
                self.message.setText("يجب تغيير كلمة المرور للمتابعة.")
                return
        self.logged_in.emit(client, data)
