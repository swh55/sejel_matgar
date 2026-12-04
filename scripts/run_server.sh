#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
echo "تشغيل الخادم المركزي على المنفذ 8000"
exec python3 -m uvicorn server.app.main:app --host 0.0.0.0 --port 8000
