@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Building "DJI MOV-TO-PIC EXPORT.exe" ...
if not exist app.ico (
  echo Generating icon ...
  python tools\make_icon.py
)
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "DJI MOV-TO-PIC EXPORT" ^
  --icon app.ico ^
  --add-data "app.ico;." ^
  --distpath dist --workpath build --specpath . ^
  --exclude-module PySide6.QtWebEngineCore ^
  --exclude-module PySide6.QtWebEngineWidgets ^
  --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick ^
  --exclude-module tkinter ^
  mov_gps_exporter.py
echo.
echo Done: dist\"DJI MOV-TO-PIC EXPORT.exe"
pause
