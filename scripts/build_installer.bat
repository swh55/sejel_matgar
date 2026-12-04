@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo بناء مثبّت النظام (SejelMatgar.exe)
python -m PyInstaller --noconfirm --clean --windowed --name SejelMatgar ^
  --add-data "webapp/templates;webapp/templates" ^
  --add-data "webapp/static;webapp/static" ^
  --add-data "database;database" ^
  --paths . --collect-all argon2-cffi ^
  installer\main.py
if errorlevel 1 (
  echo فشل البناء.
  pause
  exit /b 1
)
echo تم البناء في: dist\SejelMatgar\SejelMatgar.exe
pause
