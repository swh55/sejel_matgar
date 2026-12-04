@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo ============================================
echo  نظام سجل المتجر — تشغيل الخادم المركزي
echo  المنفذ: 8000
echo ============================================
python -m uvicorn server.app.main:app --host 0.0.0.0 --port 8000
pause
