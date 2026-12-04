"""تشغيل خادم الويب على الشبكة المحلية.

أمثلة:
    python scripts/run_server.py
    python scripts/run_server.py --db database/sejel.db --port 5000
    python scripts/run_server.py --seed-demo --open
"""
from __future__ import annotations

import argparse
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.db import Database
from common.seed import seed_demo
from webapp import create_app
from webapp.settings import default_db_path, lan_ip


def main() -> int:
    parser = argparse.ArgumentParser(description="تشغيل نظام سجل المتجر على الشبكة المحلية")
    parser.add_argument("--db", default=str(default_db_path()), help="مسار ملف قاعدة البيانات")
    parser.add_argument("--port", type=int, default=5000, help="منفذ الخادم")
    parser.add_argument("--seed-demo", action="store_true", help="إضافة بيانات تجريبية إن كانت القاعدة فارغة")
    parser.add_argument("--open", action="store_true", help="فتح المتصفح بعد التشغيل")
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

    app = create_app({"db_path": str(db_path), "port": args.port})
    url = f"http://127.0.0.1:{args.port}/"
    lan = f"http://{lan_ip()}:{args.port}/"
    print("=" * 56)
    print("  نظام سجل المتجر — أمانة السجل التجاري بحلب")
    print(f"  محليًا:        {url}")
    print(f"  الشبكة المحلية: {lan}")
    print("=" * 56)

    if args.open:
        webbrowser.open(url)
    app.run(host="0.0.0.0", port=args.port, threaded=True, debug=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
