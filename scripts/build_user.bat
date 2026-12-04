@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo بناء تطبيق المستخدمين (SejelUser.exe)
python -m PyInstaller --noconfirm --clean --windowed --name SejelUser ^
  --add-data "database;database" --paths . --collect-all argon2-cffi ^
  user_app\main.py
if errorlevel 1 (
  echo فشل البناء.
  pause
  exit /b 1
)
echo تم البناء في: dist\SejelUser\SejelUser.exe
pause
