@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo تشغيل نظام سجل المتجر على الشبكة المحلية
python scripts\run_server.py %*
pause
