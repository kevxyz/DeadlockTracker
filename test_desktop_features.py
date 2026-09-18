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
