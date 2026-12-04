"""تشغيل تطبيق الإدارة — للمدير فقط."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.ui.login import LoginWindow  # noqa: E402
from common.ui.theme import create_app  # noqa: E402

from admin_app.window import AdminWindow  # noqa: E402


def main() -> int:
    app = create_app("نظام سجل المتجر — تطبيق الإدارة")
    login = LoginWindow("admin")

    if "--smoke" in sys.argv:
        # اختبار بدء التشغيل الآلي (GitHub Actions): يتحقق من أن الملف التنفيذي
        # يحمّل Qt والواجهات بنجاح ثم يخرج دون فتح نافذة.
        login.close()
        return 0

    def open_window(service, result):
        window = AdminWindow(service, result)
        window.logged_out.connect(login.show)
        window.show()
        login.hide()

    login.logged_in.connect(open_window)
    login.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
