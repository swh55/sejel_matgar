@echo off
chcp 65001 >nul
cd /d "%~dp0.."
echo بناء عميل سطح المكتب لويندوز باستخدام PyInstaller
python -m PyInstaller --noconfirm --windowed --name SejelMatgar ^
  --add-data "client\config\client_config.json.example;client\config" ^
  client\main.py
echo.
echo تم بناء التطبيق في: dist\SejelMatgar\SejelMatgar.exe
pause
