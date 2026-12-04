@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo بناء تطبيق المستخدمين (SejelUser.exe)
python -m PyInstaller --noconfirm --windowed --name SejelUser ^
  --add-data "database;database" --paths . user_app\main.py
echo تم البناء في: dist\SejelUser\SejelUser.exe
pause
