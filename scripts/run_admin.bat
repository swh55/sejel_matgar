@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo تشغيل تطبيق الإدارة
python admin_app\main.py
pause
