"""تشغيل خادم الويب على الشبكة المحلية.

يستخدم خادم Waitress الإنتاجي إن كان مثبتًا (موصى به على Windows)،
وإلا يعود إلى خادم التطوير المدمج في Flask.

أمثلة:
    python scripts/run_server.py
    python scripts/run_server.py --db database/sejel.db --port 5000
    python scripts/run_server.py --seed-demo --open
    python scripts/run_server.py --host 127.0.0.1 --log database/sejel.log
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.db import Database
from common.seed import seed_demo
from webapp import __version__, create_app
from webapp.settings import default_db_path, lan_ip


def build_server(app, host: str, port: int):
    """إرجاع callable جاهز للتشغيل: waitress إن توفر وإلا خادم Flask."""
    try:
        from waitress import serve  # noqa: PLC0415 — اختياري

        def run():
            print(f"  الخادم: Waitress (إنتاجي) — {host}:{port}")
            serve(app, host=host, port=port, threads=8, clear_untrusted_proxy_headers=True)

        return run
    except ImportError:
        def run():
            app.run(host=host, port=port, threaded=True, debug=False)

        return run


def main() -> int:
    parser = argparse.ArgumentParser(description="تشغيل نظام سجل المتجر على الشبكة المحلية")
    parser.add_argument("--db", default=str(default_db_path()), help="مسار ملف قاعدة البيانات")
    parser.add_argument("--port", type=int, default=5000, help="منفذ الخادم")
    parser.add_argument("--host", default="0.0.0.0", help="عنوان الاستماع (0.0.0.0 للشبكة المحلية)")
    parser.add_argument("--seed-demo", action="store_true", help="إضافة بيانات تجريبية إن كانت القاعدة فارغة")
    parser.add_argument("--open", action="store_true", help="فتح المتصفح بعد التشغيل")
    parser.add_argument("--log", default="", help="مسار ملف سجل الأحداث (افتراضيًا بجوار قاعدة البيانات)")
    parser.add_argument("--version", action="version", version=f"سجل المتجر {__version__}")
    args = parser.parse_args()

    db_path = Path(args.db)
    if not db_path.exists():
        db = Database(db_path)
        db.open(create=True)
        db.close()
        print(f"أُنشئت قاعدة بيانات جديدة: {db_path}")

    if args.seed_demo:
        db = Database(db_path)
        db.open()
        result = seed_demo(db)
        db.close()
        print(f"بيانات تجريبية: {result}")

    log_file = args.log or str(db_path.parent / "sejel_webapp.log")
    app = create_app({"db_path": str(db_path), "port": args.port, "log_file": log_file})
    url = f"http://127.0.0.1:{args.port}/"
    lan = f"http://{lan_ip()}:{args.port}/"
    print("=" * 56)
    print(f"  نظام سجل المتجر {__version__} — أمانة السجل التجاري بحلب")
    print(f"  محليًا:        {url}")
    print(f"  الشبكة المحلية: {lan}")
    print(f"  سجل الأحداث:   {log_file}")
    print("=" * 56)

    if args.open:
        import webbrowser

        webbrowser.open(url)

    run = build_server(app, args.host, args.port)
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
