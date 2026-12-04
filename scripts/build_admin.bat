@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo بناء تطبيق الإدارة (SejelAdmin.exe)
python -m PyInstaller --noconfirm --windowed --name SejelAdmin ^
  --add-data "database;database" --paths . admin_app\main.py
echo تم البناء في: dist\SejelAdmin\SejelAdmin.exe
pause
