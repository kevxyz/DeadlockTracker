"""Tests de viewmodels: Dashboard, Heroes, Tendencias, Ajustes y AppVM."""
from __future__ import annotations

from pathlib import Path

from conftest import wait_state


def test_dashboard_vm_carga_metricas(qtbot, app_vm):
    from viewmodels.dashboard_vm import DashboardVM

    vm = DashboardVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    data = vm.data
    assert data["matches"] == 480
    assert len(data["last20"]) == 20
    assert len(data["sparkline"]) > 0
    assert 1 <= len(data["topHeroes"]) <= 5
    assert data["winRateText"].endswith("%")
    assert data["kdaText"].replace(".", "").isdigit()
    assert data["streakText"]
    assert data["topHeroes"][0]["name"]


def test_heroes_vm_tabla(qtbot, app_vm):
    from viewmodels.heroes_vm import HeroesVM

    vm = HeroesVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    assert vm.data["shown"] > 0
    assert len(vm.data["heroes"]) == vm.data["shown"]
    vm.setSearchText("haze")
    qtbot.waitUntil(lambda: vm.data["shown"] < 5, timeout=3000)
    vm.setSearchText("")
    vm.setMinIndex(1)
    qtbot.waitUntil(lambda: vm.state == "ready" and vm.data["shown"] > 0, timeout=3000)


def test_trends_vm_series(qtbot, app_vm):
    from viewmodels.trends_vm import TrendsVM

    vm = TrendsVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    data = vm.data
    assert len(data["winRate"]) > 10
    assert len(data["souls"]) > 10
    assert 1 <= len(data["weekly"]) <= 16
    assert len(data["heatmap"]) == 7 * 24
    vm.setWindowIndex(0)
    qtbot.waitUntil(lambda: vm.state == "ready" and len(vm.data["winRate"]) > 0, timeout=3000)


def test_detalle_sin_partida_es_empty(qtbot, app_vm):
    from viewmodels.detail_vm import DetailVM

    vm = DetailVM(app_vm)
    vm.loadFor(0)
    assert wait_state(qtbot, vm) == "empty"


def test_app_vm_navegacion_y_ajustes(app_vm, tmp_path, synth_db):
    from services import export_service

    assert app_vm.navIndex == 0
    app_vm.setNav(3)
    assert app_vm.navIndex == 3
    app_vm.setNav(99)
    assert app_vm.navIndex == 5  # se limita a la ultima seccion (Ajustes)
    app_vm.openMatch(123)
    assert app_vm.navIndex == 1 and app_vm.selectedMatchId == 123
    app_vm.closeMatch()
    assert app_vm.selectedMatchId == 0

    app_vm.setReduceMotion(True)
    assert app_vm.reduceMotion is True
    app_vm.setPerformanceMode(True)
    assert app_vm.performanceMode is True
    app_vm.setPerformanceMode(False)
    app_vm.setReduceMotion(False)

    app_vm.setLanguage("en")
    assert app_vm.language == "en"
    app_vm.setLanguage("es")

    # savePlayer valida la entrada sin red: un texto vacio avisa con un toast de error.
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    app_vm.savePlayer("   ")
    assert toasts and toasts[-1][1] == "error"

    out = tmp_path / "exports"
    csv_result = export_service.export_csv(str(synth_db), int(app_vm.player), out)
    json_result = export_service.export_json(str(synth_db), int(app_vm.player), out)
    assert csv_result["path"].endswith(".csv") and json_result["path"].endswith(".json")
    assert csv_result["count"] == 480 and json_result["count"] == 480
    assert out.is_dir()


def test_settings_vm_cache_y_export(qtbot, app_vm, synth_db, tmp_path):
    from services import export_service
    from viewmodels.settings_vm import SettingsVM

    cache_dir = tmp_path / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "dummy.json").write_text("{}", encoding="utf-8")

    vm = SettingsVM(app_vm)
    assert int(app_vm.player) == 139513668
    result = export_service.export_csv(str(synth_db), int(app_vm.player), tmp_path / "exports")
    assert result["count"] == 480
    assert Path(result["path"]).is_file()
    vm.clearCache()
    assert not (cache_dir / "dummy.json").exists()
    assert vm.cacheText


def test_classify_error_offline():
    from services.tasks import classify_error

    err = classify_error(RuntimeError("Network is unreachable: getaddrinfo failed"))
    assert err.kind == "offline"
    other = classify_error(RuntimeError("database is locked"))
    assert other.kind != "offline"


def test_app_vm_primer_arranque_pide_cuenta(tmp_path):
    """Sin ajustes ni jugador en la base: la app arranca en ingles y pide buscar cuenta."""
    from services.settings import AppSettings
    from viewmodels.app_vm import AppVM

    db = tmp_path / "fresh.db"
    vm = AppVM(db_path=db, settings=AppSettings(tmp_path / "fresh.ini"))
    try:
        assert vm.player == 0
        assert vm.ownPlayer == 0
        assert vm.needsOnboarding is True
        assert vm.viewingOther is False
        assert vm.language == "en"
        assert vm.rank == {}
    finally:
        vm.shutdown()


def test_app_vm_ver_otro_jugador_y_volver(app_vm):
    """openPlayer muestra otro perfil; backToMe vuelve a la cuenta propia."""
    app_vm._player = app_vm._own_player = 139513668
    submitted = []
    app_vm._runner.submit = lambda fn, *a, **k: submitted.append(getattr(fn, "__name__", str(fn)))
    app_vm.syncNow = lambda: submitted.append("syncNow")
    app_vm.setNav(2)
    app_vm.openPlayer(424242)
    assert app_vm.navIndex == 0  # el perfil se abre en Resumen
    assert app_vm.player == 424242
    assert app_vm.viewingOther is True
    assert app_vm.needsOnboarding is False
    assert "syncNow" in submitted
    app_vm.backToMe()
    assert app_vm.player == 139513668
    assert app_vm.viewingOther is False


def test_idioma_ingles_por_defecto_en_textos_python():
    from data.game import queue_label, team_title
    from services import i18n

    try:
        i18n.set_language("en")
        assert queue_label(1, 4) == "Ranked"
        assert queue_label(4, 5) == "Street Brawl"
        assert i18n.tr("hola", "hello") == "hello"
        assert team_title(0) == "Hidden King" and team_title(1) == "Archmother"
        i18n.set_language("es")
        assert queue_label(1, 4) == "Clasificatoria"
        assert i18n.tr("hola", "hello") == "hola"
    finally:
        i18n.set_language("en")


def test_load_rank_arma_nombre_y_progreso(monkeypatch, tmp_path):
    from services import sync_service

    monkeypatch.setenv("DEADLOCK_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(sync_service, "_download_asset", lambda *a, **k: "")
    monkeypatch.setattr(sync_service, "_rank_catalog", lambda: [{
        "tier": 5, "name": "Mystic", "color": "#DDA326",
        "images": {"large_subrank2_webp": "https://assets-bucket.deadlock-api.com/r52.webp"},
    }])
    monkeypatch.setattr(sync_service, "_rank_seasons", lambda: [{
        "intervals": [{"interval": 2}],
        "rank_info": [{"sub_rank_xp": [1000, 1000, 1000, 1000, 1000, 1500]}],
    }])
    monkeypatch.setattr(sync_service.dt, "fetch_player_rank", lambda acc, fetch: {
        "badge": 52, "rank": 5, "subrank": 2,
        "last_match": {"player_rank_final_flat_progress": 27050,
                       "player_rank_desired_progress_change": 350, "rank_interval": 2},
    })
    rank = sync_service.load_rank(139513668)
    assert rank["name"] == "Mystic II"
    assert rank["hasRank"] is True
    assert rank["lastDelta"] == 350
    assert rank["progress"]["current"] == 50 and rank["progress"]["max"] == 1000
    assert abs(rank["progress"]["ratio"] - 0.05) < 1e-6


def test_build_detail_payload_equipos_y_objetos():
    from services.sync_service import build_detail_payload

    row = {"account_id": 1, "match_id": 99, "hero_id": 1, "hero_name": "Haze",
           "start_time": 1700000000, "won": 1, "kills": 5, "deaths": 2, "assists": 3,
           "duration_s": 1800, "net_worth": 30000, "last_hits": 100, "denies": 5,
           "hero_level": 20, "game_mode": 1, "match_mode": 4}
    detail = {"winning_team": "Team0", "players": [
        {"account_id": 1, "hero_id": 1, "team": "Team0", "kills": 5, "deaths": 2, "assists": 3, "net_worth": 30000},
        {"account_id": 2, "hero_id": 2, "team": "Team1", "kills": 1, "deaths": 4, "assists": 0, "net_worth": 12000},
    ]}
    meta = {"players": [{"account_id": 1, "items": [{"item_id": 10, "game_time_s": 65}]}]}
    catalog = {"10": {"name": "Extended Magazine", "slot": "weapon", "cost": 800, "image_url": ""}}
    profiles = {1: {"name": "Me", "avatar_url": "", "avatar_path": ""},
                2: {"name": "Rival", "avatar_url": "", "avatar_path": ""}}
    payload = build_detail_payload(row, detail, meta, catalog, {1: "Haze", 2: "Lash"}, profiles)
    assert [t["title"] for t in payload["teams"]] == ["Hidden King", "Archmother"]
    assert payload["teams"][0]["won"] is True and payload["teams"][1]["won"] is False
    assert payload["teams"][0]["players"][0]["playerName"] == "Me"
    assert payload["teams"][0]["players"][0]["isPlayer"] is True
    assert payload["winningTeam"] == "Hidden King"
    item = payload["build"]["slots"][0]["items"][0]
    assert item["name"] == "Extended Magazine" and "icon" in item
    assert "Amber" not in payload["winningTeam"]
