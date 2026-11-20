"""Tests de las mejoras: actualizaciones, bandeja, inicio con Windows, cache, busqueda,
sync incremental con rango, ficha de heroe, exportar/compartir, diagnostico y ventana."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from conftest import wait_state


# ---------------------------------------------------------------- actualizaciones
def test_version_compare_and_release_check(monkeypatch):
    from services import updates

    assert updates.parse_version("v2.1.0") == (2, 1, 0)
    assert updates.parse_version("2.0") == (2, 0, 0)
    assert updates.is_newer("v2.1.0", "2.0.0") is True
    assert updates.is_newer("2.0.0", "2.0.0") is False
    assert updates.is_newer("1.9.9", "2.0.0") is False
    assert updates.is_newer("basura", "2.0.0") is False

    class Resp:
        def __init__(self, payload):
            self._data = json.dumps(payload).encode("utf-8")

        def read(self, _n=None):
            return self._data

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    payload = {"tag_name": "v9.9.9", "html_url": "https://example.test/release", "body": "Notas"}
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda req, timeout=6: Resp(payload))
    result = updates.check_update("2.0.0", "https://example.test/latest.json")
    assert result["available"] is True
    assert result["latest"] == "v9.9.9"
    assert result["url"] == "https://example.test/release"
    assert result["error"] == ""

    payload["tag_name"] = "v2.0.0"
    result = updates.check_update("2.0.0", "https://example.test/latest.json")
    assert result["available"] is False and result["error"] == ""

    def fail(*_a, **_k):
        raise OSError("sin red")

    monkeypatch.setattr(updates.urllib.request, "urlopen", fail)
    result = updates.check_update("2.0.0", "https://example.test/latest.json")
    assert result["available"] is False and "sin red" in result["error"]


def test_app_vm_check_for_update_actualiza_estado(app_vm, monkeypatch):
    from services import updates

    seen = []

    def fake_submit(fn, *args, on_done=None, on_error=None, **kwargs):
        seen.append((fn, args))
        try:
            result = fn(*args)
        except Exception as err:  # noqa: BLE001
            if on_error:
                on_error(err)
        else:
            if on_done:
                on_done(result)
        return None

    monkeypatch.setattr(app_vm, "_runner", type("R", (), {"submit": staticmethod(fake_submit)})())
    app_vm._runner_saved = None
    # el runner tambien lo usan otros viewmodels a traves del metodo runner()
    monkeypatch.setattr(app_vm, "runner", lambda: app_vm._runner)

    monkeypatch.setattr(updates, "check_update", lambda version, url: {
        "available": True, "latest": "v9.9.9", "url": "https://example.test/rel", "notes": "", "error": "",
    })
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    app_vm.checkForUpdate()
    assert app_vm.updateStatus == "available"
    assert app_vm.updateAvailable is True
    assert app_vm.updateLatest == "v9.9.9"
    assert app_vm.updateUrl == "https://example.test/rel"
    assert "v9.9.9" in app_vm.updateMessage
    assert toasts and toasts[-1][1] == "info"
    assert seen and seen[0][1][0] == app_vm.appVersion

    monkeypatch.setattr(updates, "check_update", lambda version, url: {
        "available": False, "latest": "v0.1.0", "url": "", "notes": "", "error": "",
    })
    app_vm.checkForUpdate()
    assert app_vm.updateStatus == "uptodate"
    assert app_vm.updateAvailable is False
    assert app_vm.appVersion in app_vm.updateMessage

    monkeypatch.setattr(updates, "check_update", lambda version, url: {
        "available": False, "latest": "", "url": "", "notes": "", "error": "HTTP 404",
    })
    app_vm.checkForUpdate()
    assert app_vm.updateStatus == "error"


# ---------------------------------------------------------------- inicio con Windows
class _FakeKey:
    def __init__(self, store):
        self.store = store

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _FakeWinreg:
    HKEY_CURRENT_USER = object()
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    def OpenKey(self, root, path, reserved=0, access=0):
        if "DeadlockTracker" not in self.values:
            raise FileNotFoundError("no value")
        return _FakeKey(self)

    def CreateKeyEx(self, root, path, reserved=0, access=0):
        return _FakeKey(self)

    def QueryValueEx(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        return self.values[name], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        self.values[name] = value

    def DeleteValue(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        del self.values[name]


def test_autostart_lee_y_escribe_la_clave_run(monkeypatch, tmp_path):
    from services import autostart

    fake = _FakeWinreg()
    monkeypatch.setattr(autostart, "supported", lambda: True)
    monkeypatch.setattr(autostart, "_winreg", lambda: fake)
    assert autostart.is_enabled() is False
    assert autostart.set_enabled(True, executable=str(tmp_path / "Deadlock Tracker.exe")) is True
    assert "Deadlock Tracker.exe" in fake.values[autostart.VALUE_NAME]
    assert autostart.is_enabled() is True
    assert autostart.set_enabled(False) is False
    assert autostart.is_enabled() is False
    cmd = autostart.launch_command(executable=str(tmp_path / "App.exe"))
    assert cmd.startswith('"') and cmd.endswith('App.exe"')


def test_app_vm_autostart_y_bandeja_guardan_ajustes(app_vm, monkeypatch):
    from services import autostart

    monkeypatch.setattr(autostart, "supported", lambda: True)
    monkeypatch.setattr(autostart, "set_enabled", lambda value, executable=None: bool(value))
    app_vm.setAutostart(True)
    assert app_vm.autostartEnabled is True
    app_vm.setAutostart(False)
    assert app_vm.autostartEnabled is False

    app_vm.setTrayAvailable(True)
    assert app_vm.trayAvailable is True
    app_vm.setCloseToTray(True)
    app_vm.setNotifyNewMatches(False)
    assert app_vm.closeToTray is True and app_vm.notifyNewMatches is False
    assert app_vm.settings().get_bool("close_to_tray") is True
    assert app_vm.settings().get_bool("notify_new") is False


def test_tray_controller_sin_bandeja_no_falla(qtbot, app_vm):
    from services.tray import TrayController

    class Root:
        def hide(self):
            pass

    controller = TrayController(app_vm._runner, Root(), app_vm)
    # en offscreen no hay bandeja: el controlador queda inactivo sin lanzar errores
    controller.notify("t", "b")
    controller.dispose()
    assert isinstance(controller.available, bool)


# ---------------------------------------------------------------- cache y sync
def test_cache_prune_borra_lo_mas_viejo(monkeypatch, tmp_path):
    from services import cache

    monkeypatch.setenv("DEADLOCK_CACHE_DIR", str(tmp_path / "cache"))
    base = tmp_path / "cache"
    base.mkdir()
    old = base / "avatar-1.img"
    new = base / "avatar-2.img"
    old.write_bytes(b"x" * 600)
    new.write_bytes(b"y" * 600)
    os.utime(old, (1000, 1000))
    os.utime(new, (2000, 2000))
    removed = cache.prune(max_bytes=700)
    assert removed == 1
    assert not old.exists() and new.exists()
    assert cache.prune(max_bytes=10_000) == 0


def test_sync_incremental_guarda_rango(synth_db, monkeypatch):
    from data import analytics, database
    from services import sync_service

    calls = []

    def fake_fetch(path, params=None):
        calls.append((path, params))
        if "match-history" in path:
            return [
                {
                    "match_id": 990_001, "hero_id": 1, "start_time": int(time.time()), "game_mode": 1,
                    "match_mode": 4, "player_team": 0, "match_result": 0, "player_kills": 5,
                    "player_deaths": 2, "player_assists": 7, "net_worth": 30000, "duration_s": 1800,
                    "ranked_display_badge": 54, "ranked_delta": 250, "last_hits": 120, "denies": 4,
                    "hero_level": 20, "abandoned_time_s": 0,
                },
            ]
        return []

    monkeypatch.setattr(sync_service.dt, "resolve_player_account_id", lambda value: 139513668)
    monkeypatch.setattr(sync_service.dt, "default_fetch", lambda: fake_fetch)
    monkeypatch.setattr(sync_service.dt, "fetch_hero_catalog", lambda fetch: ({}, {}))
    result = sync_service.sync_player_now(str(synth_db), 139513668)
    assert result["incremental"] is True
    assert result["new"] == 1
    # el modulo dt es global: otras tareas de fondo pueden llamar a la API a la vez
    history_calls = [(path, params) for path, params in calls if "match-history" in path]
    assert history_calls and history_calls[0][0].endswith("/match-history")
    params = history_calls[0][1]
    assert params and params.get("min_unix_timestamp", 0) > 0
    conn = database.connect(synth_db)
    try:
        rows = database.rank_history_rows(conn, 139513668)
    finally:
        conn.close()
    assert rows and rows[-1]["badge"] == 54 and rows[-1]["delta"] == 250
    points = analytics.rank_points(rows)
    assert points["games"] >= 1 and points["points"][-1]["y"] == 54

    # primera sync (base sin partidas) no usa filtro incremental
    empty = synth_db.parent / "empty-sync.db"
    import deadlock_tracker as dt

    dt.connect(str(empty)).close()
    calls.clear()
    result = sync_service.sync_player_now(str(empty), 139513668)
    assert result["incremental"] is False
    history_calls = [(path, params) for path, params in calls if "match-history" in path]
    assert history_calls and history_calls[0][1] is None


def test_busqueda_encuentra_jugador_y_match_id(synth_db):
    from data import database
    from data.models import MatchListModel

    conn = database.connect(synth_db)
    try:
        match_id = int(conn.execute(
            "SELECT match_id FROM matches WHERE account_id = 139513668 ORDER BY start_time DESC LIMIT 1"
        ).fetchone()[0])
        database.save_player_profiles(conn, {777001: {"name": "ZetaFriend", "avatar_url": ""}})
        database.save_match_players(conn, match_id, [
            {"account_id": 777001, "hero_id": 1, "team": 0, "kills": 1, "deaths": 1, "assists": 1, "net_worth": 1000},
        ])
    finally:
        conn.close()
    model = MatchListModel(db_path=synth_db)
    model.set_account(139513668)
    try:
        model.set_filter(database.MatchFilter(search="zetafriend"))
        assert model.total() == 1
        assert model.rowCount() == 1
        model.set_filter(database.MatchFilter(search=str(match_id)))
        assert model.total() == 1
        model.set_filter(database.MatchFilter(search="hero"))
        assert model.total() > 1
    finally:
        model.close()


# ---------------------------------------------------------------- heroes y tendencias
def test_heroes_vm_ficha_de_heroe(qtbot, app_vm):
    from viewmodels.heroes_vm import HeroesVM

    vm = HeroesVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    hero_id = vm.data["heroes"][0]["heroId"]
    vm.openHero(hero_id)
    qtbot.waitUntil(lambda: bool(vm.detail) and not vm.detailLoading, timeout=5000)
    detail = vm.detail
    assert vm.detailOpen is True
    assert detail["heroId"] == hero_id
    assert detail["games"] >= 1
    assert len(detail["recent"]) >= 1
    assert detail["recent"][0]["kdaText"]
    assert detail["winRateText"].endswith("%")
    vm.closeHero()
    assert vm.detailOpen is False and vm.detail == {}


def test_trends_vm_incluye_progreso_de_rango(qtbot, app_vm, synth_db):
    from data import database
    from viewmodels.trends_vm import TrendsVM

    conn = database.connect(synth_db)
    try:
        database.ensure_rank_table(conn)
        with conn:
            conn.executemany(
                "INSERT OR REPLACE INTO rank_history(account_id, match_id, start_time, badge, delta) VALUES (?, ?, ?, ?, ?)",
                [(139513668, 1, 1000, 51, 100), (139513668, 2, 2000, 52, 150), (139513668, 3, 3000, 54, 250)],
            )
    finally:
        conn.close()
    vm = TrendsVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    rank = vm.data["rank"]
    assert rank["games"] == 3
    assert rank["start"] == 51 and rank["end"] == 54 and rank["change"] == 3
    assert rank["netDelta"] == 500
    assert len(rank["points"]) == 3


# ---------------------------------------------------------------- exportar y diagnóstico
def test_exportar_resumen_e_imagen(qtbot, app_vm, tmp_path, synth_db):
    from services import export_service
    from viewmodels.detail_vm import DetailVM

    summary = export_service.match_summary({
        "resultText": "Victoria", "heroName": "Haze", "modeLabel": "Ranked",
        "dateText": "01/01/2026 · 20:00", "durationText": "30:00",
        "kills": 8, "deaths": 2, "assists": 10, "kdaText": "9.00", "netWorthText": "40.000",
        "teams": [{"title": "Hidden King", "kills": 30}, {"title": "Archmother", "kills": 20}],
    })
    assert "Victoria" in summary and "Haze" in summary and "9.00" in summary
    assert "Hidden King 30 vs Archmother 20" in summary
    assert export_service.match_summary({}) == ""

    vm = DetailVM(app_vm)
    vm._data = {"matchId": 123456}
    vm._match_id = 123456
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))

    # PNG de prueba con QImage (sin GUI real)
    from PySide6.QtGui import QColor, QImage

    src = tmp_path / "src.png"
    img = QImage(64, 48, QImage.Format.Format_ARGB32)
    img.fill(QColor("#123456"))
    assert img.save(str(src))
    saved = export_service.save_png(str(src), tmp_path / "out" / "shot.png")
    assert saved and Path(saved).is_file()
    assert export_service.save_png(str(tmp_path / "missing.png"), tmp_path / "out" / "x.png") == ""

    vm.saveImage(str(src))
    assert toasts and toasts[-1][1] == "ok"
    exported = list((tmp_path / "exports").glob("match_123456_*.png"))
    assert exported, list((tmp_path / "exports").glob("*"))

    vm.copySummary()
    assert toasts[-1][1] == "ok"


def test_diagnostico_incluye_datos_y_log(app_vm, tmp_path):
    from services import diagnostics

    diagnostics.install_excepthook()
    text = diagnostics.collect(app_vm)
    assert "Deadlock Tracker" in text
    assert "Python:" in text and "SO:" in text
    assert str(app_vm.dbPathText) in text
    assert "Jugador:" in text
    assert "Ultimas" in text or "Últimas" in text


def test_settings_vm_copiar_diagnostico(app_vm, monkeypatch):
    from viewmodels import settings_vm as sv

    copied = {}

    class FakeClipboard:
        def setText(self, value):
            copied["text"] = value

    class FakeGuiApp:
        @staticmethod
        def clipboard():
            return FakeClipboard()

    monkeypatch.setattr(sv, "QGuiApplication", FakeGuiApp)
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    vm = sv.SettingsVM(app_vm)
    vm.copyDiagnostics()
    assert "Deadlock Tracker" in copied.get("text", "")
    assert toasts and toasts[-1][1] == "ok"


# ---------------------------------------------------------------- ventana y sync segundo plano
def test_ventana_fuera_de_pantalla_se_centra(qtbot, tmp_path):
    from services.settings import AppSettings
    from viewmodels.app_vm import AppVM

    assert AppVM._clamp_geometry(-1, -1, 1200, 800)[:2] == (-1, -1)
    settings = AppSettings(tmp_path / "off.ini")
    settings.set("win_x", 80000)
    settings.set("win_y", 70000)
    settings.set("win_w", 1200)
    settings.set("win_h", 800)
    settings.sync()
    vm = AppVM(db_path=tmp_path / "nodb.db", settings=settings)
    try:
        assert 0 <= vm.windowX < 8000
        assert 0 <= vm.windowY < 8000
        assert vm.windowWidth >= 1100 and vm.windowHeight >= 720
    finally:
        vm.shutdown()

    from PySide6.QtGui import QGuiApplication

    g = QGuiApplication.primaryScreen().availableGeometry()
    saved = AppVM._clamp_geometry(g.x() + 10, g.y() + 10, 1200, 800)
    assert saved[:2] == (g.x() + 10, g.y() + 10)


def test_sync_en_segundo_plano_no_molesta_sin_partidas_nuevas(qtbot, app_vm):
    toasts, found = [], []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    app_vm.newMatchesFound.connect(lambda new, total: found.append((new, total)))
    app_vm._sync_quiet = True
    app_vm._sync_done({"account_id": app_vm.player, "new": 0, "total": 480})
    assert toasts == [] and found == []
    app_vm._sync_quiet = True
    app_vm._sync_done({"account_id": app_vm.player, "new": 2, "total": 482})
    assert found == [(2, 482)]
    assert toasts and toasts[-1][1] == "ok"


# ---------------------------------------------------------------- diseno v2 y arte de la wiki
def test_hero_visual_incluye_arte_de_la_wiki():
    from data import game

    visual = game.hero_visual("Abrams")
    assert set(visual) >= {"key", "accent", "art", "icon", "gloat", "critical"}
    for kind in ("icon", "gloat", "critical"):
        assert visual[kind].startswith("file://") and visual[kind].endswith(".webp"), kind
    assert game.hero_visual("Heroe Inexistente")["gloat"] == ""
    acentos = json.loads((game.ART_DIR / "acentos.json").read_text(encoding="utf-8"))
    gloat = sum(1 for k in acentos if (game.ART_DIR / "gloat" / f"{k}.webp").is_file())
    critical = sum(1 for k in acentos if (game.ART_DIR / "critical" / f"{k}.webp").is_file())
    assert gloat >= 40 and critical >= 40


def test_iconos_de_categorias_de_objetos():
    from services.paths import ASSETS_DIR

    for name in ("weapon", "vitality", "spirit", "diamond"):
        assert (ASSETS_DIR / "icons" / f"{name}.svg").is_file(), name


def test_app_vm_barra_colapsada_y_vista_compacta(app_vm):
    assert app_vm.sidebarCollapsed is False and app_vm.compactMode is False
    app_vm.toggleSidebar()
    assert app_vm.sidebarCollapsed is True
    assert app_vm.settings().get_bool("sidebar_collapsed") is True
    app_vm.toggleSidebar()
    assert app_vm.sidebarCollapsed is False
    app_vm.setCompactMode(True)
    assert app_vm.compactMode is True
    assert app_vm.settings().get_bool("compact") is True
    app_vm.setCompactMode(False)
    assert app_vm.compactMode is False


def test_qml_usa_superficies_suaves_y_tokens_de_diseno():
    from services.paths import QML_DIR

    for rel in ("components/DLCard.qml", "components/DLPanel.qml", "components/DLButton.qml",
                "components/DLTextField.qml", "components/DLSelect.qml", "components/DLRankCard.qml"):
        text = (QML_DIR / rel).read_text(encoding="utf-8")
        assert "DLSurface" in text and "DLFrame" not in text, rel
    theme = (QML_DIR / "theme" / "Theme.qml").read_text(encoding="utf-8")
    assert "property bool compact" in theme and "radiusLg" in theme and "sidebarMiniW" in theme
    sidebar = (QML_DIR / "components" / "DLSidebar.qml").read_text(encoding="utf-8")
    assert "property bool collapsed" in sidebar and "sidebarMiniW" in sidebar


def test_componentes_de_animacion_y_carga():
    from services.paths import QML_DIR

    comps = QML_DIR / "components"
    animated = (comps / "DLAnimatedImage.qml").read_text(encoding="utf-8")
    assert "onSourceChanged" in animated and "floatMotion" in animated and "breathe" in animated
    assert "Behavior on opacity" in animated and "Theme.motion" in animated and "Theme.effects" in animated
    loading = (comps / "DLLoading.qml").read_text(encoding="utf-8")
    assert "RotationAnimator" in loading and "Theme.motion" in loading and "Accessible.ProgressBar" in loading
    boot = (comps / "DLLoadScreen.qml").read_text(encoding="utf-8")
    assert "XAnimator" in boot and "Theme.motion" in boot and "DEADLOCK" in boot
    entrance = (comps / "DLEntrance.qml").read_text(encoding="utf-8")
    assert "function replay()" in entrance and "Theme.motion" in entrance


def test_animaciones_en_todas_las_pantallas():
    from services.paths import QML_DIR

    screens = QML_DIR / "screens"
    expectations = {
        "DashboardScreen.qml": ["DLEntrance", "DLAnimatedImage", "replay()"],
        "HistoryScreen.qml": ["OpacityAnimator", "DLAnimatedImage", "Behavior on width"],
        "HeroesScreen.qml": ["DLEntrance", "DLAnimatedImage", "Behavior on width"],
        "TrendsScreen.qml": ["DLEntrance", "replay()"],
        "DetailScreen.qml": ["DLEntrance", "DLAnimatedImage", "replay()", "Behavior on width"],
        "SettingsScreen.qml": ["DLEntrance", "DLLoading"],
    }
    for name, markers in expectations.items():
        text = (screens / name).read_text(encoding="utf-8")
        assert "Theme.motion" in text, name
        for marker in markers:
            assert marker in text, (name, marker)
    onboarding = (QML_DIR / "components" / "DLOnboarding.qml").read_text(encoding="utf-8")
    assert "SequentialAnimation on opacity" in onboarding and "Theme.motion" in onboarding


def test_pantallas_de_carga_y_fallbacks_de_arte():
    from services.paths import QML_DIR

    state = (QML_DIR / "components" / "DLStateView.qml").read_text(encoding="utf-8")
    assert "DLLoading" in state and 'qsTr("Cargando…")' in state
    main = (QML_DIR / "Main.qml").read_text(encoding="utf-8")
    assert "DLLoadScreen" in main and "bootTimer" in main and "root.booted" in main
    heroes = (QML_DIR / "screens" / "HeroesScreen.qml").read_text(encoding="utf-8")
    assert 'DLStateView' in heroes and 'state: "loading"' in heroes and "heroReveal.replay()" in heroes
    detail = (QML_DIR / "screens" / "DetailScreen.qml").read_text(encoding="utf-8")
    assert detail.count("DLHeroPlate") >= 2 and "!detailArt.ready" in detail
    dashboard = (QML_DIR / "screens" / "DashboardScreen.qml").read_text(encoding="utf-8")
    assert "DLHeroPlate" in dashboard and "!bannerArt.ready" in dashboard
    plate = (QML_DIR / "components" / "DLHeroPlate.qml").read_text(encoding="utf-8")
    assert "initials" in plate and "!root.hasArt" in plate


def test_heroes_vm_expone_estado_de_carga_de_ficha(app_vm):
    from viewmodels.heroes_vm import HeroesVM

    class FakeRunner:
        def __init__(self):
            self.calls = []

        def submit(self, fn, *args, on_done=None, on_error=None, **kwargs):
            self.calls.append((fn, args, on_done, on_error))

    runner = FakeRunner()
    vm = HeroesVM(app_vm, runner=runner)
    vm.openHero(7)
    assert vm.detailLoading is True and vm.detail == {} and vm.detailOpen is True
    _, _, on_done, _ = runner.calls[-1]
    on_done({"heroId": 7, "games": 1, "recent": []})
    assert vm.detailLoading is False and vm.detailOpen is True and vm.detail["heroId"] == 7
    vm.closeHero()
    assert vm.detailOpen is False and vm.detail == {}


def test_detail_vm_expone_estado_de_carga(qtbot, app_vm):
    from viewmodels.detail_vm import DetailVM

    class FakeRunner:
        def __init__(self):
            self.calls = []

        def submit(self, fn, *args, on_done=None, on_error=None, **kwargs):
            self.calls.append((fn, args, on_done, on_error))

    runner = FakeRunner()
    vm = DetailVM(app_vm, runner=runner)
    vm.loadFor(123456)
    assert vm.state == "loading" and vm.data == {}
    _, _, on_done, _ = runner.calls[-1]
    on_done({"matchId": 123456, "heroName": "Haze"})
    assert vm.state == "ready" and vm.data["heroName"] == "Haze"
    vm.loadFor(123457)
    _, _, _, on_error = runner.calls[-1]
    class Err:
        kind = "offline"
        message = "sin red"
    on_error(Err())
    assert vm.state == "offline" and vm.data == {}


# ---------------------------------------------------------------- temas visuales
def test_temas_deadlock_catalogo_completo():
    import re

    from services.paths import ASSETS_DIR, QML_DIR

    js = (QML_DIR / "theme" / "themes.js").read_text(encoding="utf-8")
    ids = ("grey-talon", "rem", "infernus", "haze", "wraith", "seven",
           "yamato", "kelvin", "dynamo", "ivy", "lady-geist", "holliday",
           "abrams", "bebop", "calico")
    for tid in ids:
        assert f'id: "{tid}"' in js, tid
    assert js.count('emblem: "') >= len(ids) and js.count('effect: "') >= len(ids)
    assert js.count('hero: "') >= len(ids)
    for key in ("bg0", "bg1", "bg2", "bg3", "bgHover", "panel", "panelDeep", "accent",
                "accentDeep", "accentSoft", "gold", "highlight", "brass", "brassDim",
                "text", "textDim", "textMute"):
        assert js.count(f"{key}:") >= len(ids), key
    # cada tema tiene retrato real de su heroe y un efecto animado propio
    heroes = re.findall(r'hero: "([a-z-]+)"', js)[:len(ids)]
    effects = re.findall(r'effect: "([a-z-]+)"', js)[:len(ids)]
    assert len(heroes) == len(ids) and len(effects) == len(ids)
    assert len(set(effects)) >= 10
    for hero in heroes:
        assert (ASSETS_DIR / "heroes" / f"{hero}.webp").is_file(), hero
        assert (ASSETS_DIR / "themes" / "heroes" / f"{hero}.webp").is_file(), hero
    fx = (QML_DIR / "components" / "DLBackdropFx.qml").read_text(encoding="utf-8")
    for effect in set(effects):
        assert f'Theme.effect === "{effect}"' in fx, effect
    for icon in ("helper", "pillow", "moon", "candle", "zzz", "stars", "snow", "leaf",
                 "palette", "arrow"):
        assert (ASSETS_DIR / "icons" / f"{icon}.svg").is_file(), icon
    rem = js[js.index('id: "rem"'):js.index('id: "infernus"')]
    for icon in ("helper", "pillow", "moon", "candle", "zzz"):
        assert icon in rem, icon


def test_tema_seleccionable_en_ajustes_y_fondo(qtbot):
    from PySide6.QtCore import QSize

    from services.paths import QML_DIR
    from ui.icons import DLIconProvider

    theme = (QML_DIR / "theme" / "Theme.qml").read_text(encoding="utf-8")
    assert "function applyTheme" in theme and "property string themeId" in theme
    assert "function iconFor" in theme and "themeList()" in theme
    assert "heroKey" in theme and "heroArt" in theme and "effect" in theme
    main = (QML_DIR / "Main.qml").read_text(encoding="utf-8")
    assert "Theme.applyTheme(App.theme)" in main and "onThemeChanged" in main
    backdrop = (QML_DIR / "components" / "DLBackdrop.qml").read_text(encoding="utf-8")
    assert "RadialGradient" in backdrop and "Theme.heroArt" in backdrop
    assert "DLBackdropFx" in backdrop and "vignette.png" not in backdrop
    assert "Theme.motion" in backdrop and "Theme.effects" in backdrop
    fx = (QML_DIR / "components" / "DLBackdropFx.qml").read_text(encoding="utf-8")
    assert "Theme.effect" in fx and "Theme.motion" in fx and "Running:" not in fx
    card = (QML_DIR / "components" / "DLThemeCard.qml").read_text(encoding="utf-8")
    assert "Accessible.Button" in card and "picked" in card and "Theme.motion" in card
    assert "heroSource" in card and "Image" in card and "PreserveAspectCrop" in card
    settings = (QML_DIR / "screens" / "SettingsScreen.qml").read_text(encoding="utf-8")
    assert "DLThemeCard" in settings and "App.setTheme" in settings and "themeCards" in settings
    assert 'themes/heroes/" + t.hero' in settings
    icon = (QML_DIR / "components" / "DLIcon.qml").read_text(encoding="utf-8")
    assert "Theme.iconFor" in icon
    sidebar = (QML_DIR / "components" / "DLSidebar.qml").read_text(encoding="utf-8")
    assert "Theme.emblem" in sidebar
    # el proveedor de iconos rasteriza al tamano pedido (emblemas grandes nitidos)
    provider = DLIconProvider()
    big = provider.requestPixmap("snow/ffffff", QSize(72, 72), QSize(512, 512))
    assert big.width() == 512 and big.height() == 512
    small = provider.requestPixmap("snow/ffffff", QSize(72, 72), QSize(18, 18))
    assert small.width() == 18


def test_app_vm_tema_se_guarda_y_valida(app_vm):
    from viewmodels.app_vm import THEME_IDS

    assert len(THEME_IDS) >= 10 and "rem" in THEME_IDS
    assert app_vm.theme == "grey-talon"
    seen = []
    app_vm.themeChanged.connect(lambda: seen.append(app_vm.theme))
    app_vm.setTheme("rem")
    assert app_vm.theme == "rem" and app_vm.settings().get_str("theme") == "rem"
    assert seen == ["rem"]
    app_vm.setTheme("verdigris")
    assert app_vm.theme == "grey-talon"
    app_vm.setTheme("no-existe")
    assert app_vm.theme == "grey-talon" and seen == ["rem", "grey-talon"]
    # los temas agregados (Abrams, Bebop, Calico) se guardan y no caen al tema base
    for extra in ("abrams", "bebop", "calico"):
        assert extra in THEME_IDS
        app_vm.setTheme(extra)
        assert app_vm.theme == extra and app_vm.settings().get_str("theme") == extra


def test_traducciones_ingles_completas():
    import xml.etree.ElementTree as ET

    ts = Path(__file__).resolve().parent / "ui" / "translations" / "deadlock_en.ts"
    root = ET.parse(ts).getroot()
    unfinished = [
        m.findtext("source")
        for ctx in root.findall("context")
        for m in ctx.findall("message")
        if (m.find("translation") is not None and m.find("translation").get("type") == "unfinished")
        or not (m.findtext("translation") or "").strip()
    ]
    assert unfinished == []
