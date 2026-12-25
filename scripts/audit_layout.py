import os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["QT_QUICK_BACKEND"] = "software"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# ensure ROOT importable when run as scripts/audit_layout.py
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
out_dir = Path(sys.argv[1]); out_dir.mkdir(parents=True, exist_ok=True)
tmp = Path(os.environ.get("PROBE_TMP") or tempfile.mkdtemp(prefix="dt-audit2-"))
tmp.mkdir(parents=True, exist_ok=True)
ini = tmp / "settings.ini"
if not ini.exists():
    ini.write_text("[General]\nplayer=139513668\nlanguage=en\n", encoding="utf-8")
os.environ.setdefault("DEADLOCK_DATA_DIR", str(tmp))
os.environ.setdefault("DEADLOCK_CACHE_DIR", str(tmp / "cache"))
os.environ.setdefault("DEADLOCK_EXPORTS_DIR", str(tmp / "exports"))

from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, qmlRegisterSingletonInstance
from services.logging_setup import setup_logging
from services.settings import AppSettings
from services.paths import QML_DIR
from ui.app import I18n, register_fonts
from ui.icons import DLAvatarProvider, DLIconProvider
from viewmodels.app_vm import AppVM
from viewmodels.dashboard_vm import DashboardVM
from viewmodels.detail_vm import DetailVM
from viewmodels.heroes_vm import HeroesVM
from viewmodels.history_vm import HistoryVM
from viewmodels.settings_vm import SettingsVM
from viewmodels.trends_vm import TrendsVM
from viewmodels.friends_vm import FriendsVM
from viewmodels.patches_vm import PatchesVM
from viewmodels.gallery_vm import GalleryVM

setup_logging()
QQuickStyle.setStyle("Basic")
app = QGuiApplication(sys.argv)
register_fonts()
app_vm = AppVM(settings=AppSettings(ini))
vms = {"App": app_vm, "Dashboard": DashboardVM(app_vm), "History": HistoryVM(app_vm),
       "Detail": DetailVM(app_vm), "Heroes": HeroesVM(app_vm), "Trends": TrendsVM(app_vm),
       "Settings": SettingsVM(app_vm), "Friends": FriendsVM(app_vm), "Patches": PatchesVM(app_vm),
       "Audio": app_vm.audio(), "Gallery": GalleryVM(app_vm)}
for name, obj in vms.items():
    qmlRegisterSingletonInstance(type(obj), "Deadlock", 1, 0, name, obj)
engine = QQmlApplicationEngine()
engine.addImageProvider("dlicons", DLIconProvider())
engine.addImageProvider("dlavatar", DLAvatarProvider())
warnings = []
engine.warnings.connect(lambda ws: [warnings.append(w.toString()) for w in ws])
i18n = I18n(app, engine)
i18n.apply(app_vm.language)
app_vm.set_translator_hook(i18n.apply)
engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
root = engine.rootObjects()[0]
root.setWidth(1440); root.setHeight(900)

def is_content(item):
    t = type(item).__name__
    return t in ("QQuickText", "QQuickImage")

def audit(parent, path="", issues=None):
    if issues is None: issues = []
    try:
        pw = parent.property("width"); ph = parent.property("height")
        children = list(parent.childItems())
    except Exception:
        return issues
    content = [c for c in children if is_content(c)]
    # overflow check for content items
    for c in content:
        x = c.property("x"); y = c.property("y"); w = c.property("width"); h = c.property("height")
        if x is None or w is None: continue
        if x < -1 or y < -1 or x + w > pw + 2 or y + h > ph + 2:
            issues.append(("overflow", path, type(c).__name__, round(x,1), round(y,1), round(w,1), round(h,1), "parent", round(pw,1), round(ph,1)))
    # overlap among content siblings
    for i in range(len(content)):
        for j in range(i+1, len(content)):
            a = content[i]; b = content[j]
            ax,ay,aw,ah = a.property("x"),a.property("y"),a.property("width"),a.property("height")
            bx,by,bw,bh = b.property("x"),b.property("y"),b.property("width"),b.property("height")
            if None in (ax,ay,aw,ah,bx,by,bw,bh): continue
            ix = max(0, min(ax+aw, bx+bw) - max(ax, bx))
            iy = max(0, min(ay+ah, by+bh) - max(ay, by))
            if ix > 3 and iy > 3:
                issues.append(("overlap", path, type(a).__name__, type(b).__name__, round(ix,1), round(iy,1)))
    for c in children:
        audit(c, path + "/" + type(c).__name__, issues)
    return issues

def run_screen(name, nav, open_match=False):
    if app_vm.navIndex != nav:
        app_vm.setNav(nav)
    if open_match:
        rows = (vms["Dashboard"].data or {}).get("last20", [])
        if rows:
            app_vm.openMatch(rows[0]["matchId"])
    # wait
    import time
    for _ in range(20):
        app.processEvents()
        time.sleep(0.1)
    content = root.contentItem()
    issues = audit(content)
    print(f"=== {name} === items issues={len(issues)}")
    for it in issues[:40]:
        print("  ", it)
    root.grabWindow().save(str(out_dir / f"{name}.png"))
    return issues

def settle(rounds=12, pause=0.1):
    import time
    for _ in range(rounds):
        app.processEvents()
        time.sleep(pause)


def audit_current(name):
    issues = audit(root.contentItem())
    print(f"=== {name} === items issues={len(issues)}")
    for it in issues[:40]:
        print("  ", it)
    root.grabWindow().save(str(out_dir / f"{name}.png"))
    return issues


def find_item(parent, prop):
    try:
        if parent.property(prop) is not None:
            return parent
        for child in parent.childItems():
            found = find_item(child, prop)
            if found is not None:
                return found
    except Exception:
        return None
    return None


def find_named(parent, name):
    try:
        if parent.property("objectName") == name:
            return parent
        for child in parent.childItems():
            found = find_named(child, name)
            if found is not None:
                return found
    except Exception:
        return None
    return None


all_issues = {}
# --- pantalla de arranque (se fuerza visible para auditarla)
boot = find_named(root.contentItem(), "bootScreen")
if boot is not None:
    boot.setProperty("visible", True)
    boot.setProperty("opacity", 1)
    boot.setProperty("active", True)
    settle(4, 0.05)
    all_issues["boot_loading"] = audit_current("boot_loading")
    boot.setProperty("opacity", 0)
    boot.setProperty("visible", False)
    boot.setProperty("active", False)
    settle(2, 0.05)

all_issues["dashboard"] = run_screen("dashboard", 0)
all_issues["history"] = run_screen("history", 1)
all_issues["detail"] = run_screen("detail", 1, open_match=True)
all_issues["heroes"] = run_screen("heroes", 2)
# --- galeria de heroes e items (pestana dentro de Heroes)
app_vm.setNav(2)
settle(8)
gallery_item = find_item(root.contentItem(), "galleryOpen")
if gallery_item is not None:
    gallery_item.setProperty("galleryOpen", True)
    vms["Gallery"].setTab(0)
    settle(8)
    all_issues["gallery_heroes"] = audit_current("gallery_heroes")
    vms["Gallery"].setTab(1)
    settle(8)
    all_issues["gallery_items"] = audit_current("gallery_items")
    vms["Gallery"].setTab(0)
    gallery_item.setProperty("galleryOpen", False)
    settle(4)
all_issues["trends"] = run_screen("trends", 3)
all_issues["friends"] = run_screen("friends", 4)
all_issues["patches"] = run_screen("patches", 5)
all_issues["settings"] = run_screen("settings", 6)

# --- ficha de heroe (estado abierto)
app_vm.setNav(2)
settle(10)
heroes_data = vms["Heroes"].data or {}
hero_rows = heroes_data.get("heroes") or []
if hero_rows:
    vms["Heroes"].openHero(hero_rows[0]["heroId"])
    settle(18)
    all_issues["hero_detail"] = audit_current("hero_detail")
    vms["Heroes"].closeHero()
    settle(4)

# --- ficha de heroe en estado de carga (esqueleto animado)
app_vm.setNav(2)
settle(4)
vms["Heroes"]._detail_loading = True
vms["Heroes"]._detail = {}
vms["Heroes"].changed.emit()
settle(4, 0.05)
all_issues["hero_detail_loading"] = audit_current("hero_detail_loading")
vms["Heroes"].closeHero()
settle(4)

# --- detalle con modo comparar activo
app_vm.setNav(1)
rows = (vms["Dashboard"].data or {}).get("last20", [])
if rows:
    app_vm.openMatch(rows[0]["matchId"])
settle(20)
detail_item = find_item(root.contentItem(), "compareMode")
if detail_item is not None and isinstance(vms["Detail"].data, dict):
    teams = vms["Detail"].data.get("teams") or []
    other = None
    for team in teams:
        for pl in team.get("players") or []:
            if not pl.get("isPlayer"):
                other = pl
                break
        if other:
            break
    detail_item.setProperty("compareMode", True)
    if other is not None:
        detail_item.setProperty("comparePlayer", other)
    settle(8)
    all_issues["detail_compare"] = audit_current("detail_compare")
    detail_item.setProperty("compareMode", False)
    detail_item.setProperty("comparePlayer", None)
    settle(3)
# --- detalle en estado de carga (esqueleto animado)
if rows:
    vms["Detail"]._data = {}
    vms["Detail"]._set_state("loading")
    settle(4, 0.05)
    all_issues["detail_loading"] = audit_current("detail_loading")
    vms["Detail"].loadFor(rows[0]["matchId"])
    settle(18)
app_vm.closeMatch()

# --- bienvenida (asistente inicial) en sus dos pasos
onboarding = find_item(root.contentItem(), "step")
if onboarding is not None and find_item(root.contentItem(), "attempted") is onboarding:
    before = onboarding.property("visible")
    onboarding.setProperty("visible", True)
    for step, name in ((0, "onboarding_welcome"), (1, "onboarding_search")):
        onboarding.setProperty("step", step)
        settle(5, 0.05)
        all_issues[name] = audit_current(name)
    onboarding.setProperty("visible", before)
    onboarding.setProperty("step", 0)

# --- barra lateral colapsada (solo iconos)
app_vm.setNav(0)
settle(6)
before_collapsed = app_vm.sidebarCollapsed
app_vm.toggleSidebar()
settle(14)
all_issues["sidebar_collapsed"] = audit_current("sidebar_collapsed")
app_vm.toggleSidebar()
if app_vm.sidebarCollapsed != before_collapsed:
    app_vm.toggleSidebar()
settle(6)

# --- vista compacta (densidad reducida) en Resumen, Historial y Ajustes
before_compact = app_vm.compactMode
if not before_compact:
    app_vm.setCompactMode(True)
for nav, name in ((0, "compact_dashboard"), (1, "compact_history"), (6, "compact_settings")):
    app_vm.setNav(nav)
    settle(12)
    all_issues[name] = audit_current(name)
if app_vm.compactMode != before_compact:
    app_vm.setCompactMode(before_compact)
app_vm.setNav(0)
settle(4)

total = sum(len(v) for v in all_issues.values())
print("\nTOTAL ISSUES:", total)
if warnings:
    print("QML WARNINGS:", len(warnings))
    for w in warnings[:10]:
        print("  ", w)
app.quit()
import sys as _sys
if total > 0 or warnings:
    _sys.exit(1)
print("LAYOUT OK")
_sys.exit(0)
