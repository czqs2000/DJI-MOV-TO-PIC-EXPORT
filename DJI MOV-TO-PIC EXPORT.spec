# -*- mode: python ; coding: utf-8 -*-
# PyInstaller 打包配置: 单文件绿色版 exe(见 build.bat)

a = Analysis(
    ['mov_gps_exporter.py'],
    pathex=[],
    binaries=[],
    datas=[('app.ico', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets', 'PySide6.QtQml', 'PySide6.QtQuick', 'tkinter'],
    noarchive=False,
    optimize=0,
)

# 地图窗口用 QtNetwork 下载瓦片, 其钩子会顺带打入用不到的 Qt 模块(虚拟键盘/QML/PDF/SVG 等,
# 解包后约 20 MB)。这里在打包清单中剔除它们, 让单文件 exe 保持约 96 MB。
_DROP_BINARIES = (
    'PySide6\\Qt6Quick.dll',
    'PySide6\\Qt6Qml.dll',
    'PySide6\\Qt6QmlModels.dll',
    'PySide6\\Qt6QmlMeta.dll',
    'PySide6\\Qt6QmlWorkerScript.dll',
    'PySide6\\Qt6OpenGL.dll',
    'PySide6\\Qt6Pdf.dll',
    'PySide6\\Qt6Svg.dll',
    'PySide6\\Qt6VirtualKeyboard.dll',
    'PySide6\\plugins\\platforminputcontexts\\',
    'PySide6\\plugins\\iconengines\\',
    'PySide6\\plugins\\imageformats\\qsvg.dll',
    'PySide6\\plugins\\imageformats\\qpdf.dll',
    'PySide6\\plugins\\generic\\',
)


def _keep(entry):
    name = entry[0].replace('/', '\\')
    return not name.startswith(_DROP_BINARIES)


a.binaries = [b for b in a.binaries if _keep(b)]
a.datas = [d for d in a.datas if _keep(d)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='DJI MOV-TO-PIC EXPORT',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['app.ico'],
)
