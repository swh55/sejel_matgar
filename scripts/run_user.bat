@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo تشغيل تطبيق المستخدمين
python user_app\main.py
pause
