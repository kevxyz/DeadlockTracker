# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller (--onedir) para Deadlock Tracker QML.

Incluye QML, traducciones y assets; excluye modulos Qt que la app no usa.
Uso: .venv\\Scripts\\python.exe -m PyInstaller --noconfirm "Deadlock Tracker.spec"
"""
from pathlib import Path

ROOT = Path(SPECPATH)

datas = []
for rel in ("ui/qml", "ui/translations", "assets/fonts", "assets/icons", "assets/textures", "assets/heroes", "assets/teams", "assets/themes", "assets/api", "assets/sounds"):
    src = ROOT / rel
    if src.is_dir():
        datas.append((str(src), rel))

EXCLUDES = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineQuickDelegatesQml", "PySide6.QtPdf", "PySide6.QtPdfQuick",
    "PySide6.QtPdfWidgets", "PySide6.QtCharts", "PySide6.QtGraphs", "PySide6.QtGraphsWidgets",
    "PySide6.QtQuick3D", "PySide6.QtMultimediaWidgets", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtUiTools",
    "tkinter", "matplotlib", "pandas", "streamlit", "numpy", "scipy", "unittest", "pydoc",
]

a = Analysis(
    ["desktop_app.py"],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Deadlock Tracker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / "assets" / "icons" / "app.ico"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Deadlock Tracker",
)
