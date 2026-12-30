"""Arranque de la app de escritorio QML: fuentes, motores, viewmodels y benchmark."""
from __future__ import annotations

import ctypes
import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator, QUrl
from PySide6.QtGui import QFontDatabase, QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent, qmlRegisterSingletonInstance
from PySide6.QtWidgets import QApplication

import deadlock_tracker  # noqa: F401  (nucleo compartido con CLI y dashboard)
from services import cache, diagnostics
from services.logging_setup import setup_logging
from services.hotkey import GlobalHotkey
from services.paths import APP_DIR, ASSETS_DIR, QML_DIR, RES_DIR
from services.screen_reader import exclude_from_capture
from services.settings import AppSettings
from services.tray import TrayController
from ui.icons import DLAvatarProvider, DLIconProvider
from viewmodels.app_vm import AppVM
from viewmodels.dashboard_vm import DashboardVM
from viewmodels.detail_vm import DetailVM
from viewmodels.friends_vm import FriendsVM
from viewmodels.gallery_vm import GalleryVM
from viewmodels.patches_vm import PatchesVM
from viewmodels.heroes_vm import HeroesVM
from viewmodels.history_vm import HistoryVM
from viewmodels.settings_vm import SettingsVM
from viewmodels.trends_vm import TrendsVM

log = logging.getLogger("deadlock.ui")

FONT_FILES = (
    # Fuentes oficiales de Deadlock (Radiance / Radiance M), de v1/assets/fonts.
    "radiance-regular.otf",
    "radiance-semibold.otf",
    "radiance-bold.otf",
    "radiance-regularitalic.otf",
    "radiance-semibolditalic.otf",
    "radiance-bolditalic.otf",
    "radiancem-regular.otf",
    "radiancem-semibold.otf",
    "radiancem-bold.otf",
    "MarcellusSC-Regular.ttf",
    "Barlow-Regular.ttf",
    "Barlow-Medium.ttf",
    "Barlow-SemiBold.ttf",
    "Barlow-Bold.ttf",
    "BarlowCondensed-Medium.ttf",
    "BarlowCondensed-SemiBold.ttf",
    "BarlowCondensed-Bold.ttf",
)


def register_fonts() -> list[str]:
    """Registra las fuentes OFL embebidas y devuelve las familias cargadas."""
    loaded: list[str] = []
    for name in FONT_FILES:
        path = ASSETS_DIR / "fonts" / name
        if not path.is_file():
            log.warning("fuente no encontrada: %s", path)
            continue
        font_id = QFontDatabase.addApplicationFont(str(path))
        if font_id >= 0:
            loaded.extend(QFontDatabase.applicationFontFamilies(font_id))
    return loaded


def translations_dir() -> Path:
    for base in (RES_DIR / "ui" / "translations", APP_DIR / "ui" / "translations"):
        if base.is_dir():
            return base
    return APP_DIR / "ui" / "translations"


class I18n:
    """Carga el catalogo .qm del idioma elegido y re-traduce la UI al vuelo."""

    def __init__(self, qt_app: QGuiApplication, engine: QQmlApplicationEngine):
        self._app = qt_app
        self._engine = engine
        self._translator: QTranslator | None = None
        self._current = "es"

    def apply(self, language: str) -> bool:
        if self._translator is not None:
            self._app.removeTranslator(self._translator)
            self._translator = None
        self._current = "es"
        if language == "en":
            qm = translations_dir() / "deadlock_en.qm"
            if qm.is_file():
                translator = QTranslator(self._app)
                if translator.load(str(qm)):
                    self._app.installTranslator(translator)
                    self._translator = translator
                    self._current = "en"
        try:
            self._engine.retranslate()
        except AttributeError:
            pass
        return self._current == language


class _FILETIME(ctypes.Structure):
    _fields_ = [("low", ctypes.c_ulong), ("high", ctypes.c_ulong)]


class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def _handle() -> int:
    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    return int(kernel32.GetCurrentProcess() or 0)


def _rss_mb() -> float:
    """Memoria residente del proceso en MB (Windows; 0 si no se puede leer)."""
    try:
        counters = _PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.c_void_p(_handle()), ctypes.byref(counters), counters.cb
        )
        if not ok:
            return 0.0
        return counters.WorkingSetSize / (1024 * 1024)
    except Exception:  # noqa: BLE001
        return 0.0


def _cpu_seconds() -> float:
    """Tiempo de CPU (usuario + kernel) consumido por el proceso."""
    try:
        def to_seconds(ft: "_FILETIME") -> float:
            return ((ft.high << 32) | ft.low) / 10_000_000.0

        creation, exit_t, kernel, user = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
        ok = ctypes.windll.kernel32.GetProcessTimes(
            ctypes.c_void_p(_handle()), ctypes.byref(creation), ctypes.byref(exit_t),
            ctypes.byref(kernel), ctypes.byref(user),
        )
        if not ok:
            return 0.0
        return to_seconds(kernel) + to_seconds(user)
    except Exception:  # noqa: BLE001
        return 0.0


def _run_benchmark(qt_app: QGuiApplication, root: Any, app_vm: AppVM, start_time: float, first_frame: dict[str, float]) -> None:
    """Mide arranque, FPS/frame time durante scroll en Historial, CPU y RAM en reposo."""
    stats: dict[str, Any] = {"deltas": [], "last": None}

    def on_frame() -> None:
        now = time.perf_counter()
        if stats["last"] is not None:
            stats["deltas"].append((now - stats["last"]) * 1000.0)
        stats["last"] = now

    root.frameSwapped.connect(on_frame)
    result: dict[str, Any] = {"load_engine_ms": round((time.perf_counter() - start_time) * 1000.0, 1)}

    def reset() -> None:
        stats["deltas"].clear()
        stats["last"] = None

    def summarize(prefix: str) -> None:
        deltas = sorted(stats["deltas"])
        if not deltas:
            result[f"{prefix}_fps"] = 0
            result[f"{prefix}_avg_ms"] = 0
            result[f"{prefix}_p95_ms"] = 0
            result[f"{prefix}_max_ms"] = 0
            return
        avg = sum(deltas) / len(deltas)
        result[f"{prefix}_fps"] = round(1000.0 / avg, 1) if avg > 0 else 0
        result[f"{prefix}_avg_ms"] = round(avg, 2)
        result[f"{prefix}_p95_ms"] = round(deltas[int(len(deltas) * 0.95) - 1], 2)
        result[f"{prefix}_max_ms"] = round(deltas[-1], 2)
        result[f"{prefix}_frames"] = len(deltas)

    def step_start() -> None:
        result["first_frame_ms"] = first_frame.get("ms", 0.0)
        result["startup_ms"] = round((time.perf_counter() - start_time) * 1000.0, 1)
        result["rss_after_start_mb"] = round(_rss_mb(), 1)
        reset()
        QTimer.singleShot(6000, step_scroll_done)

    def step_scroll_done() -> None:
        summarize("scroll")
        app_vm.stopBenchScroll()
        result["rss_after_scroll_mb"] = round(_rss_mb(), 1)
        reset()
        result["_cpu0"] = _cpu_seconds()
        QTimer.singleShot(4000, step_idle_done)

    def step_idle_done() -> None:
        summarize("idle")
        result["idle_cpu_pct"] = round((_cpu_seconds() - result.pop("_cpu0")) / 4.0 * 100.0, 2)
        result["idle_rss_mb"] = round(_rss_mb(), 1)
        result["screen"] = "History (scroll 10k)" if os.environ.get("DEADLOCK_BENCH_SCROLL") != "0" else "History (idle)"
        print("BENCH " + json.dumps(result), flush=True)
        qt_app.quit()

    QTimer.singleShot(2500, step_start)


def _focus_window(root: Any) -> None:
    """Trae la ventana real al frente (Windows) para que el compositor pinte frames."""
    root.requestActivate()
    getattr(root, "raise")()
    try:
        user32 = ctypes.windll.user32
        hwnd = int(root.winId())
        user32.ShowWindow(ctypes.c_void_p(hwnd), 9)  # SW_RESTORE
        user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
        user32.BringWindowToTop(ctypes.c_void_p(hwnd))
    except Exception:  # noqa: BLE001
        pass


def _run_capture(qt_app: QGuiApplication, root: Any, app_vm: AppVM, dashboard_vm: DashboardVM, out_dir: str) -> None:
    """Recorre las 6 pantallas en la ventana real y guarda una captura de cada una."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    plan = [
        ("dashboard", 0, 3200), ("history", 1, 4200), ("detail", 1, 5200),
        ("heroes", 2, 1800), ("trends", 3, 1700), ("friends", 4, 1500),
        ("patches", 5, 2600), ("settings", 6, 1500),
    ]
    state = {"i": 0}

    def next_shot() -> None:
        if state["i"] >= len(plan):
            print("CAPTURE DONE", flush=True)
            qt_app.quit()
            return
        _focus_window(root)
        name, nav, wait = plan[state["i"]]
        if name == "detail":
            rows = (dashboard_vm.data or {}).get("last20", []) if isinstance(dashboard_vm.data, dict) else []
            if rows:
                app_vm.openMatch(rows[0]["matchId"])
            else:
                app_vm.setNav(1)
        else:
            app_vm.setNav(nav)
        QTimer.singleShot(wait, lambda: shoot(name))

    def shoot(name: str) -> None:
        state["i"] += 1
        img = root.grabWindow()
        path = out / f"{state['i']:02d}-{name}.png"
        ok = img.save(str(path))
        print(f"shot {path.name} ok={ok} {img.width()}x{img.height()} active={root.isActive()}", flush=True)
        QTimer.singleShot(350, next_shot)

    # la ventana real debe estar visible en pantalla y por delante
    root.setX(60)
    root.setY(40)
    _focus_window(root)
    QTimer.singleShot(1500, next_shot)
    QTimer.singleShot(45000, qt_app.quit)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    smoke = "--smoke" in args
    benchmark = "--benchmark" in args
    capture_dir = ""
    if "--capture" in args:
        idx = args.index("--capture")
        if idx + 1 < len(args):
            capture_dir = args[idx + 1]
            del args[idx:idx + 2]
        else:
            del args[idx]
    args = [a for a in args if a not in ("--smoke", "--benchmark")]
    start_time = time.perf_counter()

    setup_logging()
    diagnostics.install_excepthook()
    try:
        removed = cache.prune()
        if removed:
            log.info("cache antigua eliminada al arrancar: %s archivo(s)", removed)
    except Exception as err:  # noqa: BLE001 - la limpieza nunca impide arrancar
        log.info("no se pudo limpiar la cache: %s", err)
    QQuickStyle.setStyle("Basic")
    qt_app = QApplication([sys.argv[0]] + args)
    qt_app.setOrganizationName("DeadlockTracker")
    qt_app.setApplicationName("Deadlock Tracker")
    qt_app.setApplicationDisplayName("Deadlock Ledger")
    for icon_name in ("app.ico", "ledger.svg", "diamond.svg"):
        icon_path = RES_DIR / "assets" / "icons" / icon_name
        if icon_path.is_file():
            qt_app.setWindowIcon(QIcon(str(icon_path)))
            break

    families = register_fonts()
    log.info("fuentes registradas: %s", sorted(set(families)))
    log.info("timing: fuentes %.0f ms", (time.perf_counter() - start_time) * 1000.0)

    app_vm = AppVM(settings=AppSettings())
    if benchmark or os.environ.get("DEADLOCK_BENCH") == "1":
        app_vm.set_benchmark(True)

    dashboard_vm = DashboardVM(app_vm)
    history_vm = HistoryVM(app_vm)
    detail_vm = DetailVM(app_vm)
    heroes_vm = HeroesVM(app_vm)
    trends_vm = TrendsVM(app_vm)
    friends_vm = FriendsVM(app_vm)
    patches_vm = PatchesVM(app_vm)
    settings_vm = SettingsVM(app_vm)
    gallery_vm = GalleryVM(app_vm)

    # Viewmodels como singletons QML tipados (modulo Deadlock 1.0)
    for name, obj in (
        ("App", app_vm), ("Dashboard", dashboard_vm), ("History", history_vm),
        ("Detail", detail_vm), ("Heroes", heroes_vm), ("Trends", trends_vm),
        ("Friends", friends_vm), ("Patches", patches_vm), ("Settings", settings_vm),
        ("Audio", app_vm.audio()), ("Gallery", gallery_vm),
    ):
        qmlRegisterSingletonInstance(type(obj), "Deadlock", 1, 0, name, obj)

    log.info("timing: viewmodels %.0f ms", (time.perf_counter() - start_time) * 1000.0)
    engine = QQmlApplicationEngine()
    engine.addImageProvider("dlicons", DLIconProvider())
    engine.addImageProvider("dlavatar", DLAvatarProvider())

    def on_warnings(warnings: list) -> None:
        for warning in warnings:
            log.warning("QML: %s", warning.toString())

    engine.warnings.connect(on_warnings)
    qml_root = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.QmlImportsPath))
    log.info("QML imports: %s", qml_root)
    engine.addImportPath(str(QML_DIR))

    i18n = I18n(qt_app, engine)
    i18n.apply(app_vm.language)
    app_vm.set_translator_hook(i18n.apply)

    log.info("timing: engine listo %.0f ms", (time.perf_counter() - start_time) * 1000.0)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        log.error("no se pudo cargar Main.qml (%s)", QML_DIR)
        return 1
    root = engine.rootObjects()[0]
    log.info("ventana creada; primera carga en %.0f ms", (time.perf_counter() - start_time) * 1000.0)

    # Overlay externo: ventana aparte, sin foco y con clics atravesados. Nunca se
    # crea en smoke/benchmark/capturas para no ensuciar esas pruebas.
    overlay_window = None
    if not smoke and not app_vm.benchmarkMode and not capture_dir:
        overlay_component = QQmlComponent(engine, QUrl.fromLocalFile(str(QML_DIR / "OverlayWindow.qml")))
        if overlay_component.isReady():
            overlay_window = overlay_component.create()
            if overlay_window is None:
                log.warning("no se pudo crear el overlay: %s", overlay_component.errorString())
            else:
                # El overlay queda fuera de la captura de pantalla: puede estar
                # encima del HUD sin tapar los retratos que lee la app.
                def _exclude_overlay(*_args: Any) -> None:
                    try:
                        if overlay_window.isVisible():
                            exclude_from_capture(overlay_window.winId())
                    except Exception as err:  # noqa: BLE001
                        log.info("no se pudo excluir el overlay de la captura: %s", err)

                overlay_window.visibleChanged.connect(_exclude_overlay)
        else:
            log.warning("OverlayWindow.qml no compila: %s", overlay_component.errorString())

    first_frame: dict[str, float] = {}

    def on_first_frame() -> None:
        if "ms" not in first_frame:
            first_frame["ms"] = round((time.perf_counter() - start_time) * 1000.0, 1)

    root.frameSwapped.connect(on_first_frame)

    tray: TrayController | None = None
    hotkey: GlobalHotkey | None = None
    if not smoke and not app_vm.benchmarkMode and not capture_dir:
        def quit_from_tray() -> None:
            root.setProperty("forceQuit", True)
            root.close()
            qt_app.quit()

        tray = TrayController(qt_app, root, app_vm, on_quit=quit_from_tray)
        app_vm.startBackground()
        # F8 global: muestra u oculta el overlay mientras la app esta abierta.
        hotkey = GlobalHotkey(qt_app)
        if hotkey.install(root.winId()):
            hotkey.activated.connect(app_vm.toggleOverlayHidden)
            tray.set_overlay_shortcut(hotkey.registered)
        else:
            hotkey = None

    if smoke:
        def finish_smoke() -> None:
            print("SMOKE OK %.0f ms" % ((time.perf_counter() - start_time) * 1000.0), flush=True)
            qt_app.quit()
        QTimer.singleShot(3500, finish_smoke)
    elif app_vm.benchmarkMode:
        _run_benchmark(qt_app, root, app_vm, start_time, first_frame)
    elif capture_dir:
        _run_capture(qt_app, root, app_vm, dashboard_vm, capture_dir)

    code = qt_app.exec()
    if hotkey is not None:
        hotkey.dispose()
    if tray is not None:
        tray.dispose()
    app_vm.shutdown()
    history_vm.close()
    return int(code)
