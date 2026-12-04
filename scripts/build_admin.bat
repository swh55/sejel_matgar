@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo بناء تطبيق الإدارة (SejelAdmin.exe)
python -m PyInstaller --noconfirm --clean --windowed --name SejelAdmin ^
  --add-data "database;database" --paths . --collect-all argon2-cffi ^
  admin_app\main.py
if errorlevel 1 (
  echo فشل البناء.
  pause
  exit /b 1
)
echo تم البناء في: dist\SejelAdmin\SejelAdmin.exe
pause
