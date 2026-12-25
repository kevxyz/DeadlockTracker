"""Utilidad de desarrollo: lanza la app (offscreen) y guarda capturas de cada pantalla.

    QT_QPA_PLATFORM=offscreen python scripts/smoke_qml.py out_dir
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="dt-shots-"))
out_dir.mkdir(parents=True, exist_ok=True)
tmp = Path(tempfile.mkdtemp(prefix="dt-qml-"))
os.environ["DEADLOCK_DATA_DIR"] = str(tmp)
os.environ["DEADLOCK_CACHE_DIR"] = str(tmp / "cache")
os.environ["DEADLOCK_EXPORTS_DIR"] = str(tmp / "exports")
os.environ["QT_QUICK_BACKEND"] = "software"

from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance

import logging
from services.logging_setup import setup_logging
from services.settings import AppSettings
from services.paths import QML_DIR
from ui.app import register_fonts
from ui.icons import DLIconProvider
from viewmodels.app_vm import AppVM
from viewmodels.dashboard_vm import DashboardVM
from viewmodels.detail_vm import DetailVM
from viewmodels.heroes_vm import HeroesVM
from viewmodels.history_vm import HistoryVM
from viewmodels.settings_vm import SettingsVM
from viewmodels.trends_vm import TrendsVM
from viewmodels.gallery_vm import GalleryVM
from viewmodels.patches_vm import PatchesVM

setup_logging()
QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
print("fonts:", sorted(set(register_fonts())), flush=True)
app_vm = AppVM(settings=AppSettings(tmp / "settings.ini"))
vms = {
    "App": app_vm,
    "Dashboard": DashboardVM(app_vm),
    "History": HistoryVM(app_vm),
    "Detail": DetailVM(app_vm),
    "Heroes": HeroesVM(app_vm),
    "Trends": TrendsVM(app_vm),
    "Patches": PatchesVM(app_vm),
    "Settings": SettingsVM(app_vm),
    "Audio": app_vm.audio(),
    "Gallery": GalleryVM(app_vm),
}
for name, obj in vms.items():
    qmlRegisterSingletonInstance(type(obj), "Deadlock", 1, 0, name, obj)
engine = QQmlApplicationEngine()
engine.addImageProvider("dlicons", DLIconProvider())
engine.warnings.connect(lambda ws: [print("QML WARN:", w.toString(), flush=True) for w in ws])
engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
roots = engine.rootObjects()
if not roots:
    print("NO ROOT", flush=True)
    sys.exit(1)
root = roots[0]

plan = [("dashboard", 0, 1800), ("history", 1, 1500), ("detail", 2, 3600), ("heroes", 3, 1400), ("trends", 4, 1200), ("patches", 5, 2400), ("settings", 6, 900)]
index = {"i": 0}


def goto_next():
    if index["i"] >= len(plan):
        print("DONE", flush=True)
        app.quit()
        return
    name, nav, wait = plan[index["i"]]
    if name == "detail":
        for m in vms["Dashboard"].data.get("last20", []):
            app_vm.openMatch(m["matchId"])
            break
    else:
        app_vm.setNav(nav)
    QTimer.singleShot(wait, shoot)


def shoot():
    name = plan[index["i"]][0]
    index["i"] += 1
    img = root.grabWindow()
    path = out_dir / f"{index['i']:02d}-{name}.png"
    ok = img.save(str(path))
    print("shot", path.name, ok, flush=True)
    QTimer.singleShot(300, goto_next)


QTimer.singleShot(1600, goto_next)
QTimer.singleShot(40000, app.quit)
sys.exit(app.exec())
