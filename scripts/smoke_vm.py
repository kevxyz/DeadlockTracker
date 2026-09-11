"""Prueba rapida de la capa Python (sin QML): carga VMs y muestra estados."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

tmp = Path(tempfile.mkdtemp(prefix="dt-smoke-"))
os.environ["DEADLOCK_DATA_DIR"] = str(tmp)
os.environ["DEADLOCK_CACHE_DIR"] = str(tmp / "cache")
os.environ["DEADLOCK_EXPORTS_DIR"] = str(tmp / "exports")

from services.settings import AppSettings
from viewmodels.app_vm import AppVM
from viewmodels.dashboard_vm import DashboardVM
from viewmodels.detail_vm import DetailVM
from viewmodels.heroes_vm import HeroesVM
from viewmodels.history_vm import HistoryVM
from viewmodels.settings_vm import SettingsVM
from viewmodels.trends_vm import TrendsVM

app = QGuiApplication(sys.argv)
vm = AppVM(settings=AppSettings(tmp / "settings.ini"))
print("player:", vm.player, vm.playerText)
dash = DashboardVM(vm)
hist = HistoryVM(vm)
detail = DetailVM(vm)
heroes = HeroesVM(vm)
trends = TrendsVM(vm)
settings = SettingsVM(vm)
for v in (dash, hist, detail, heroes, trends):
    v.enter()

steps = []


def step1():
    print("dash:", dash.state, {k: dash.data.get(k) for k in ("matches", "winRateText", "kdaText", "soulsMinText", "streakText", "streakKind")})
    print("dash top:", [(h["name"], h["art"] != "") for h in dash.data.get("topHeroes", [])])
    print("dash last20:", len(dash.data.get("last20", [])), "spark:", len(dash.data.get("sparkline", [])))
    print("hist:", hist.state, hist.totalText, "rows:", hist.model.rowCount(), hist.model.canFetchMore(hist.model.index(-1, -1)))
    print("hero opts:", len(hist.heroOptions), "mode opts:", [m["label"] for m in hist.modeOptions])
    print("heroes:", heroes.state, heroes.data.get("shown"), heroes.data.get("heroes", [{}])[0].get("name"))
    print("trends:", trends.state, {k: len(trends.data.get(k, [])) for k in ("winRate", "souls", "weekly", "heatmap")})
    hist.loadMore()
    print("after loadMore rows:", hist.model.rowCount())
    hist.setSearchText("ha")
    hist.setResultIndex(1)
    steps.append(1)


def step2():
    print("hist filtered:", hist.state, hist.totalText, hist.model.rowCount(), hex(hist.model._rows[0]["won"]) if hist.model.rowCount() else None)
    hist.clearFilters()
    mid = dash.data["last20"][0]["matchId"]
    print("open match", mid, "art:", dash.data["topHeroes"][0]["art"][:40])
    vm.openMatch(mid)
    detail.enter()
    steps.append(2)


def step3():
    d = detail.data
    print("detail:", detail.state, detail.errorText)
    if d:
        print("detail keys:", sorted(d.keys()))
        print("timeline:", len(d["timeline"]), "build:", d["build"]["count"], [s["key"] + ":" + str(len(s["items"])) for s in d["build"]["slots"]])
        print("amber:", len(d["amber"]), "sapphire:", len(d["sapphire"]), "dmg:", [(x["label"], x["text"]) for x in d["damage"]])
    trends.setWindowIndex(0)
    steps.append(3)


def step4():
    print("trends window:", trends.data.get("window"), len(trends.data.get("winRate", [])))
    out = tmp / "exports"
    from services import export_service
    r = export_service.export_csv(str(vm.db_path()), vm.player, out)
    print("csv:", r["count"], Path(r["path"]).exists())
    r = export_service.export_json(str(vm.db_path()), vm.player, out)
    print("json:", r["count"], Path(r["path"]).exists())
    settings.clearCache()
    print("cache:", settings.cacheText)
    print("SMOKE OK")
    app.quit()


QTimer.singleShot(700, step1)
QTimer.singleShot(1400, step2)
QTimer.singleShot(4000, step3)
QTimer.singleShot(4600, step4)
QTimer.singleShot(30000, app.quit)
sys.exit(app.exec())
