@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Building "DJI MOV-TO-PIC EXPORT.exe" ...
if not exist app.ico (
  echo Generating icon ...
  python tools\make_icon.py
)
rem 打包参数(单文件/窗口程序/图标/排除 QtWebEngine 等/精简 QtNetwork 附带的模块)都在 .spec 里
python -m PyInstaller --noconfirm --clean ^
  --distpath dist --workpath build ^
  "DJI MOV-TO-PIC EXPORT.spec"
echo.
echo Done: dist\"DJI MOV-TO-PIC EXPORT.exe"
pause
