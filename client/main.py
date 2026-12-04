"""نقطة تشغيل عميل سطح المكتب — نظام سجل المتجر."""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from client.ui.login_window import LoginWindow  # noqa: E402
from client.ui.main_window import MainWindow  # noqa: E402

STYLE = """
QWidget {
    font-family: "Segoe UI", "Arial", "Noto Sans Arabic";
    font-size: 13px;
    color: #0f172a;
}
QMainWindow, QDialog { background: #f1f5f9; }
QLabel#h1 { font-size: 24px; font-weight: 700; color: #1f4e78; }
QLabel#h2 { font-size: 17px; font-weight: 700; color: #1f4e78; }
QLabel#h3 { font-size: 14px; font-weight: 600; color: #1f2937; }
QLabel#muted { color: #64748b; font-size: 12px; }
QLabel#error { color: #b91c1c; font-size: 12px; }
QLabel#ok { color: #15803d; }
QLabel#stat { font-size: 22px; font-weight: 700; color: #1f4e78; }
QLabel#brand { font-size: 20px; font-weight: 700; color: #ffffff; }
QLabel#sidebar_user { color: #ffffff; font-weight: 600; }
QLabel#warning { color: #b45309; }

QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QSpinBox {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: #1f4e78;
}
QLineEdit:focus, QComboBox:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 2px solid #1f4e78;
}
QComboBox::drop-down { border: none; width: 22px; }

QPushButton {
    background: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 7px 14px;
}
QPushButton:hover { background: #e2e8f0; }
QPushButton:pressed { background: #cbd5e1; }
QPushButton#primary {
    background: #1f4e78; color: #ffffff; border: 1px solid #1f4e78; font-weight: 600;
}
QPushButton#primary:hover { background: #173d5e; }
QPushButton#danger { background: #b91c1c; color: #ffffff; border: 1px solid #b91c1c; }
QPushButton#danger:hover { background: #991b1b; }
QPushButton#nav {
    text-align: right;
    padding: 10px 12px;
    border: none;
    background: transparent;
    color: #ffffff;
    font-size: 14px;
}
QPushButton#nav:hover { background: #1e3a5f; }
QPushButton#nav[active="true"] { background: #2c5282; font-weight: 700; }

QFrame#sidebar { background: #102a43; }
QFrame#card {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
}
QGroupBox {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: 600;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; color: #1f4e78; }
QTableWidget {
    background: #ffffff;
    border: 1px solid #e2e8f0;
    gridline-color: #e2e8f0;
    selection-background-color: #dbeafe;
    selection-color: #0f172a;
}
QHeaderView::section {
    background: #e8f0f8;
    color: #1f4e78;
    font-weight: 700;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
}
QTabWidget::pane { border: 1px solid #e2e8f0; background: #ffffff; }
QTabBar::tab { padding: 8px 16px; background: #e2e8f0; margin-left: 2px; }
QTabBar::tab:selected { background: #ffffff; color: #1f4e78; font-weight: 700; }
QScrollBar:vertical { background: #e2e8f0; width: 12px; }
QScrollBar::handle:vertical { background: #94a3b8; border-radius: 6px; min-height: 24px; }
QMessageBox { background: #ffffff; }
"""


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("نظام سجل المتجر")
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(font)
    app.setStyleSheet(STYLE)

    def excepthook(exc_type, exc_value, exc_tb):
        traceback.print_exception(exc_type, exc_value, exc_tb)
        QMessageBox.critical(None, "خطأ غير متوقع", str(exc_value))

    sys.excepthook = excepthook

    login = LoginWindow()

    def open_main(client, data):
        window = MainWindow(client, data)
        window.logged_out.connect(login.show)
        window.show()
        login.hide()

    login.logged_in.connect(open_main)
    login.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
