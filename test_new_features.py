"""Pruebas de las funcionalidades nuevas: notas, filtros, metas, informe, coach, tarjeta,
amigos, importacion, perfil web, tema personalizado, objetos y modo mini."""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

import pytest

from conftest import ACCOUNT, wait_state


class SyncRunner:
    """Runner de pruebas que ejecuta la tarea en el acto."""

    def __init__(self):
        self.calls = []

    def submit(self, fn, *args, on_done=None, on_error=None, **kwargs):
        self.calls.append((fn, args))
        try:
            result = fn(*args)
        except Exception as err:  # noqa: BLE001
            if on_error:
                on_error(err)
        else:
            if on_done:
                on_done(result)
        return None


# ------------------------------------------------------- notas y etiquetas
def test_notas_y_etiquetas_filtran_historial(synth_db):
    from data import database
    from data.models import MatchListModel

    conn = database.connect(synth_db)
    try:
        row = conn.execute(
            "SELECT match_id FROM matches WHERE account_id = ? ORDER BY start_time DESC LIMIT 1",
            (ACCOUNT,),
        ).fetchone()
        match_id = int(row["match_id"])
        saved = database.save_match_note(conn, ACCOUNT, match_id, "  buena partida  ", "Carry, Clutch, carry, !!!")
        assert saved == {"note": "buena partida", "tags": ["carry", "clutch"]}
        assert database.get_match_note(conn, ACCOUNT, match_id)["tags"] == ["carry", "clutch"]
        assert dict(database.match_tags(conn, ACCOUNT)) == {"carry": 1, "clutch": 1}
    finally:
        conn.close()

    model = MatchListModel(db_path=synth_db)
    model.set_account(ACCOUNT)
    try:
        model.set_filter(database.MatchFilter(tag="carry"))
        assert model.total() == 1 and model.rowCount() == 1
        model.set_filter(database.MatchFilter(tag="clutch"))
        assert model.total() == 1
        model.set_filter(database.MatchFilter(tag="inexistente"))
        assert model.total() == 0
    finally:
        model.close()

    conn = database.connect(synth_db)
    try:
        database.save_match_note(conn, ACCOUNT, match_id, "", "")
        assert database.get_match_note(conn, ACCOUNT, match_id) == {"note": "", "tags": []}
        assert database.match_tags(conn, ACCOUNT) == []
    finally:
        conn.close()


def test_detail_vm_guarda_nota_y_tarjeta(qtbot, app_vm, tmp_path, synth_db):
    from data import database
    from services import export_service
    from viewmodels.detail_vm import DetailVM

    runner = SyncRunner()
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    vm = DetailVM(app_vm, runner=runner)
    vm._match_id = 123456
    vm._data = {"matchId": 123456, "heroName": "Haze", "won": True, "resultText": "V", "modeLabel": "Ranked"}
    vm.setNoteText("revisar apertura")
    vm.setTagsText("carry, mid")
    vm.saveNote()
    assert toasts and toasts[-1][1] == "ok"
    assert vm.tagsText == "carry, mid"
    conn = database.connect(synth_db)
    try:
        note = database.get_match_note(conn, ACCOUNT, 123456)
        assert note["note"] == "revisar apertura" and note["tags"] == ["carry", "mid"]
    finally:
        conn.close()
    assert not vm.noteBusy

    vm.shareCard()
    cards = list((tmp_path / "exports").glob("card_123456_*.png"))
    assert cards and cards[0].stat().st_size > 1000
    assert toasts[-1][1] == "ok"
    assert export_service.save_png(str(cards[0]), tmp_path / "copy.png").endswith("copy.png")


# ------------------------------------------------------- filtros guardados
def test_filtros_guardados_history_vm(qtbot, app_vm, synth_db):
    from data import database
    from viewmodels.history_vm import HistoryVM

    conn = database.connect(synth_db)
    try:
        row = conn.execute(
            "SELECT match_id FROM matches WHERE account_id = ? ORDER BY start_time DESC LIMIT 1",
            (ACCOUNT,),
        ).fetchone()
        match_id = int(row["match_id"])
        with conn:
            conn.execute("UPDATE matches SET won = 1 WHERE account_id = ? AND match_id = ?", (ACCOUNT, match_id))
        database.save_match_note(conn, ACCOUNT, match_id, "nota", "carry")
        saved = database.save_filter(conn, ACCOUNT, "Carry", {"tag": "carry", "result": "win", "sort": "kda"})
        assert saved["name"] == "Carry"
        with pytest.raises(ValueError):
            database.save_filter(conn, ACCOUNT, "   ", {})
    finally:
        conn.close()

    vm = HistoryVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    assert len(vm.savedOptions) == 1 and vm.savedOptions[0]["label"] == "Carry"
    assert any(o["value"] == "carry" for o in vm.tagOptions)
    vm.applySavedFilter(vm.savedOptions[0]["value"])
    qtbot.waitUntil(lambda: vm.current_filter().tag == "carry" and vm.state == "ready", timeout=5000)
    assert vm.current_filter().result == "win" and vm.current_filter().sort == "kda"
    assert vm.resultIndex == 1 and vm.sortIndex == 2

    vm.setSearchText("nuevo")
    vm.setResultIndex(0)
    vm.saveCurrentFilter("Todos con nota nueva")
    qtbot.waitUntil(lambda: len(vm.savedOptions) == 2, timeout=5000)
    conn = database.connect(synth_db)
    try:
        names = [f["name"] for f in database.list_saved_filters(conn, ACCOUNT)]
        assert "Todos con nota nueva" in names
    finally:
        conn.close()
    vm.deleteSavedFilter(vm.savedOptions[0]["value"])
    qtbot.waitUntil(lambda: len(vm.savedOptions) == 1, timeout=5000)
    vm.clearFilters()
    assert vm.hasFilters is False and vm.tagIndex == 0


# ------------------------------------------------------- metas, informe, coach
def _row(ts, won, hero_id=1, deaths=3, duration=2400, hero_name=""):
    return {"match_id": int(ts), "account_id": ACCOUNT, "hero_id": hero_id, "start_time": int(ts),
            "won": won, "kills": 8, "deaths": deaths, "assists": 6, "net_worth": 30000,
            "duration_s": duration, "hero_name": hero_name}


def test_analitica_metas_racha_informe_y_coach():
    from data import analytics

    now = datetime(2026, 6, 17, 12, 0).timestamp()  # miercoles
    day = 86400
    rows = [
        _row(now - 10, 1, 1), _row(now - 20, 1, 1), _row(now - day * 2, 0, 2),
        _row(now - day * 3, 1, 1),
    ]
    progress = analytics.weekly_goal_progress(rows, 4, 3, now=now)
    assert progress["games"] == 4 and progress["wins"] == 3
    assert progress["done"] is True and progress["enabled"] is True
    assert analytics.weekly_goal_progress([], 0, 0, now=now)["enabled"] is False
    assert analytics.best_streak(rows)["win"] == 2

    prev_rows = [_row(now - day * 8 - i * 60, 0, 1) for i in range(4)]
    report = analytics.weekly_report(rows + prev_rows, {1: "Haze", 2: "Abrams"}, now=now)
    assert report["hasData"] is True and report["games"] == 4
    assert report["trend"] == "up" and report["bestHero"]["name"] == "Haze"
    assert report["bestDay"]["name"] and report["lines"]
    assert analytics.weekly_report([], {}, now=now)["hasData"] is False

    insights = analytics.coach_insights(rows, {1: "Haze", 2: "Abrams"})
    assert isinstance(insights, list) and insights
    assert all({"id", "title", "text", "tone"} <= set(i) for i in insights)
    assert analytics.coach_insights(rows[:1], {1: "Haze"}) == []


def test_dashboard_vm_incluye_metas_informe_coach(qtbot, app_vm):
    from viewmodels.dashboard_vm import DashboardVM

    vm = DashboardVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    data = vm.data
    assert "goals" in data and "report" in data and "insights" in data
    assert data["goals"]["gamesGoal"] == app_vm.weeklyGamesGoal
    assert data["report"]["hasData"] in (True, False)
    app_vm.setWeeklyGoals(10, 4)
    qtbot.waitUntil(lambda: vm.data["goals"]["gamesGoal"] == 10 and vm.data["goals"]["winsGoal"] == 4, timeout=5000)
    app_vm.setWeeklyGoals(-5, 999)
    assert app_vm.weeklyGamesGoal == 0 and app_vm.weeklyWinsGoal == 50
    assert app_vm.settings().get_int("weekly_games_goal") == 0


# ------------------------------------------------------- ajustes nuevos
def test_app_vm_privacidad_mini_autoactualizacion(app_vm, tmp_path):
    assert app_vm.privacyMode is False and app_vm.miniMode is False
    assert app_vm.autoUpdateCheck is True
    app_vm.setPrivacyMode(True)
    assert app_vm.privacyMode is True and app_vm.maskName("Kevin") == "Player"
    assert app_vm.maskName("") == ""
    assert app_vm.settings().get_bool("privacy_mode") is True
    app_vm.setPrivacyMode(False)
    assert app_vm.maskName("Kevin") == "Kevin"
    app_vm.toggleMiniMode()
    assert app_vm.miniMode is True and app_vm.settings().get_bool("mini_mode") is True
    app_vm.setMiniMode(False)
    assert app_vm.miniMode is False
    app_vm.setAutoUpdateCheck(False)
    assert app_vm.autoUpdateCheck is False and app_vm.settings().get_bool("auto_update_check") is False
    app_vm.setAutoUpdateCheck(True)


def test_tema_personalizado_validar_importar_exportar(app_vm, tmp_path):
    from services import custom_theme

    with pytest.raises(ValueError):
        custom_theme.validate_theme({"colors": {"accent": "rojo"}})
    good = custom_theme.default_theme()
    good["name"] = "Mi tema"
    good["colors"]["accent"] = "#FF8800"
    theme = custom_theme.validate_theme(good)
    assert theme["colors"]["accent"] == "#FF8800" and theme["name"] == "Mi tema"

    path = tmp_path / "tema.json"
    assert app_vm.exportCustomTheme(str(path)) is True and path.is_file()
    exported = json.loads(path.read_text(encoding="utf-8"))
    exported["colors"]["accent"] = "#1122AA"
    path.write_text(json.dumps(exported), encoding="utf-8")

    assert app_vm.importCustomTheme(str(path)) is True
    assert app_vm.theme == "custom"
    assert app_vm.customTheme["colors"]["accent"] == "#1122AA"
    assert custom_theme.load_custom_theme()["colors"]["accent"] == "#1122AA"
    app_vm.setTheme("rem")
    app_vm.setTheme("custom")
    assert app_vm.theme == "custom"

    bad = tmp_path / "malo.json"
    bad.write_text("{}", encoding="utf-8")
    assert app_vm.importCustomTheme(str(bad)) is False
    assert app_vm.exportCustomTheme(str(tmp_path / "no" / "dir" / "x.json")) is True


# ------------------------------------------------------- tarjeta compartible
def test_tarjeta_png_partida_y_sesion(qtbot, app_vm, tmp_path):
    from PySide6.QtGui import QImage

    from services import share_card
    from viewmodels.dashboard_vm import DashboardVM

    card = share_card.card_from_session({
        "matches": 120, "winRateText": "58.3%", "kdaText": "3.40", "lastMatchText": "01/01/2026 20:00",
        "topHeroes": [{"name": "Haze"}],
    }, "Kevin")
    assert card["title"] == "Kevin" and card["stats"][0]["value"] == "120"
    card_match = share_card.card_from_match({"won": True, "heroName": "Haze", "kills": 8, "deaths": 2,
                                             "assists": 10, "kdaText": "9.00", "netWorthText": "40.000"})
    assert card_match["accent"] == "#67BE97" and card_match["stats"][0]["value"] == "8 / 2 / 10"
    target = tmp_path / "card.png"
    saved = share_card.render_card(card_match, target)
    assert saved == str(target) and target.is_file() and target.stat().st_size > 1000
    img = QImage(saved)
    assert img.width() == share_card.WIDTH and img.height() == share_card.HEIGHT

    runner = SyncRunner()
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    vm = DashboardVM(app_vm, runner=runner)
    vm._data = {"matches": 10, "winRateText": "50%", "kdaText": "2.0", "topHeroes": []}
    vm.shareCard()
    files = list((tmp_path / "exports").glob("card_session_*.png"))
    assert files and toasts[-1][1] == "ok"


# ------------------------------------------------------- importar / exportar
def test_importar_json_y_csv_ida_y_vuelta(synth_db, tmp_path):
    import deadlock_tracker as dt
    from data import database
    from services import export_service, importer

    export_dir = tmp_path / "exp"
    js = export_service.export_json(str(synth_db), ACCOUNT, export_dir)
    cs = export_service.export_csv(str(synth_db), ACCOUNT, export_dir)
    assert js["count"] == 480 and cs["count"] == 480

    def fresh(name: str) -> Path:
        path = tmp_path / name
        conn = dt.connect(str(path))
        dt.save_heroes(conn, {1: "Hero 1", 2: "Hero 2"})
        dt.set_default_player(conn, ACCOUNT)
        conn.commit()
        conn.close()
        return path

    copy_json = fresh("json.db")
    result = importer.import_json(str(copy_json), js["path"])
    assert result["count"] == 480 and result["skipped"] == 0 and result["new"] == 480
    conn = database.connect(copy_json)
    try:
        assert database.count_matches(conn, ACCOUNT) == 480
        first = conn.execute("SELECT kills, won, match_id FROM matches ORDER BY match_id LIMIT 1").fetchone()
        assert first["match_id"] and first["kills"] >= 0 and first["won"] in (0, 1)
    finally:
        conn.close()

    copy_csv = fresh("csv.db")
    result = importer.import_csv(str(copy_csv), cs["path"])
    assert result["count"] == 480 and result["skipped"] == 0
    conn = database.connect(copy_csv)
    try:
        assert database.count_matches(conn, ACCOUNT) == 480
        assert conn.execute("SELECT COUNT(*) FROM heroes").fetchone()[0] >= 3
        row = conn.execute("SELECT hero_id, won, duration_s FROM matches LIMIT 1").fetchone()
        assert row["hero_id"] is not None and row["won"] in (0, 1) and row["duration_s"] > 0
    finally:
        conn.close()

    with pytest.raises(ValueError):
        importer.import_json(str(copy_json), tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{no es json", encoding="utf-8")
    with pytest.raises(ValueError):
        importer.import_json(str(copy_json), bad)
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("otra,cabecera\n1,2\n", encoding="utf-8")
    assert importer.import_csv(str(copy_json), bad_csv)["count"] == 0


def test_settings_vm_importar_y_exportar_perfil(qtbot, app_vm, synth_db, tmp_path):
    from services import export_service
    from viewmodels.settings_vm import SettingsVM

    export_dir = tmp_path / "exp"
    js = export_service.export_json(str(synth_db), ACCOUNT, export_dir)
    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    vm = SettingsVM(app_vm)
    vm.importFile(js["path"])
    qtbot.waitUntil(lambda: not vm.busy, timeout=5000)
    assert toasts and toasts[-1][1] == "ok"
    vm.exportProfileHtml()
    qtbot.waitUntil(lambda: any("profile" in m.lower() for m, _k in toasts), timeout=5000)
    html_files = list((tmp_path / "exports").glob("deadlock_profile_*.html"))
    assert html_files and "<html" in html_files[0].read_text(encoding="utf-8").lower()


# ------------------------------------------------------- perfil web
def test_perfil_web_html_escapa_y_exporta(synth_db, tmp_path):
    from services import public_profile

    html = public_profile.profile_html({
        "player": {"name": "<script>alert(1)</script>", "handle": "#1"},
        "summary": {"matches": 3, "winRateText": "66.7%", "kdaText": "4.00"},
        "heroes": [{"name": "Haze", "games": 3, "winRateText": "66.7%", "kdaText": "4.00"}],
        "recent": [{"dateText": "01/01", "heroName": "Haze", "won": 1, "resultText": "V", "kills": 1,
                    "deaths": 2, "assists": 3}],
        "rank": {"name": "Emissary"},
    })
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
    assert "Haze" in html and "Emissary" in html and "Deadlock Tracker" in html

    result = public_profile.export_profile(str(synth_db), ACCOUNT, "Tester", tmp_path / "web")
    path = Path(result["path"])
    assert path.is_file() and result["matches"] == 480
    text = path.read_text(encoding="utf-8")
    assert "Tester" in text and "Deadlock Tracker" in text


# ------------------------------------------------------- objetos (builds)
def test_estadisticas_por_objeto(synth_db):
    from data import analytics, database
    from services import sync_service
    from viewmodels import loaders

    conn = database.connect(synth_db)
    try:
        database.save_match_items(conn, ACCOUNT, 1, True, [
            {"itemId": 10, "name": "Rápido", "cost": 500, "slot": "weapon"},
            {"itemId": 20, "name": "Escudo", "cost": 800, "slot": "vitality"},
        ])
        database.save_match_items(conn, ACCOUNT, 2, True, [{"itemId": 10, "name": "Rápido", "cost": 500, "slot": "weapon"}])
        database.save_match_items(conn, ACCOUNT, 3, False, [{"itemId": 10, "name": "Rápido", "cost": 500, "slot": "weapon"}])
        database.save_match_items(conn, ACCOUNT, 4, False, [{"itemId": 20, "name": "Escudo", "cost": 800, "slot": "vitality"}])
        stats = analytics.item_stats(database.item_rows(conn, ACCOUNT))
        by_name = {s["name"]: s for s in stats}
        assert by_name["Rápido"]["games"] == 3 and by_name["Rápido"]["wins"] == 2
        assert by_name["Rápido"]["winRateText"] == "66.7%"
        assert by_name["Escudo"]["games"] == 2 and by_name["Escudo"]["wins"] == 1
        assert stats[0]["name"] == "Rápido"
    finally:
        conn.close()

    # el detalle guarda sus objetos al abrirse
    sync_service._store_detail_items(str(synth_db), ACCOUNT, 777, {
        "won": True,
        "build": {"slots": [{"key": "spirit", "items": [{"itemId": 30, "name": "Chispa", "cost": 300}]}]},
    })
    conn = database.connect(synth_db)
    try:
        names = [r["name"] for r in database.item_rows(conn, ACCOUNT)]
        assert "Chispa" in names
    finally:
        conn.close()

    trends = loaders.load_trends(str(synth_db), ACCOUNT, 20)
    assert trends["rank"]["peak"] == 0 or "peak" in trends["rank"]
    assert any(i["name"] == "Rápido" for i in trends["items"])


# ------------------------------------------------------- amigos
def test_amigos_bd_comparativa_y_vm(qtbot, app_vm, synth_db):
    from data import database
    from services import friends as friends_service
    from viewmodels.friends_vm import FriendsVM

    conn = database.connect(synth_db)
    try:
        ids = [int(r["match_id"]) for r in conn.execute(
            "SELECT match_id FROM matches WHERE account_id = ? ORDER BY start_time DESC LIMIT 2", (ACCOUNT,)
        )]
        with conn:
            conn.execute("UPDATE matches SET won = 1 WHERE account_id = ? AND match_id = ?", (ACCOUNT, ids[0]))
            conn.execute("UPDATE matches SET won = 0 WHERE account_id = ? AND match_id = ?", (ACCOUNT, ids[1]))
        database.save_match_players(conn, ids[0], [
            {"account_id": ACCOUNT, "hero_id": 1, "team": 0, "kills": 10, "deaths": 2, "assists": 5, "net_worth": 30000},
            {"account_id": 777001, "hero_id": 2, "team": 0, "kills": 4, "deaths": 6, "assists": 7, "net_worth": 20000},
        ])
        database.save_match_players(conn, ids[1], [
            {"account_id": ACCOUNT, "hero_id": 1, "team": 1, "kills": 3, "deaths": 8, "assists": 2, "net_worth": 12000},
            {"account_id": 777001, "hero_id": 2, "team": 0, "kills": 9, "deaths": 2, "assists": 4, "net_worth": 28000},
        ])
        cmp = friends_service.compare_players(conn, ACCOUNT, 777001)
        assert cmp["shared"] == 2 and cmp["myWins"] == 1 and cmp["friendWins"] == 2
        assert cmp["myAvgKills"] == 6.5 and cmp["friendAvgKills"] == 6.5
        assert cmp["headToHead"] == {"togetherGames": 1, "togetherWins": 1, "rivalGames": 1, "rivalWins": 0}
        with pytest.raises(ValueError):
            database.add_friend(conn, ACCOUNT, ACCOUNT)
        with pytest.raises(ValueError):
            database.add_friend(conn, ACCOUNT, 0)
        database.add_friend(conn, ACCOUNT, 777001, "Amigo")
        assert database.list_friends(conn, ACCOUNT)[0]["id"] == 777001
    finally:
        conn.close()

    vm = FriendsVM(app_vm)
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"
    assert vm.hasFriends and vm.friends[0]["shared"] == 2
    assert vm.friends[0]["myWinRateText"] == "50%" and vm.friends[0]["friendWinRateText"] == "100%"
    vm.selectFriend(777001)
    assert vm.selectedId == 777001 and vm.compareData["hasData"] is True
    assert vm.compareData["myWins"] == 1 and vm.compareData["name"] == "Amigo"
    vm.selectFriend(0)
    assert vm.compareData == {} and vm.selectedId == 0
    vm.removeFriend(777001)
    qtbot.waitUntil(lambda: vm.state == "empty", timeout=5000)

    conn = database.connect(synth_db)
    try:
        database.add_friend(conn, ACCOUNT, 777001, "Amigo")
    finally:
        conn.close()
    vm.enter()
    assert wait_state(qtbot, vm) == "ready"


# ------------------------------------------------------- QML y navegacion
def test_qml_expone_las_funciones_nuevas():
    from services.paths import QML_DIR

    main = (QML_DIR / "Main.qml").read_text(encoding="utf-8")
    assert "miniPanel" in main and "FriendsScreen.qml" in main and "Ctrl+M" in main and "Ctrl+6" in main and "Ctrl+7" in main and "PatchesScreen.qml" in main
    sidebar = (QML_DIR / "components" / "DLSidebar.qml").read_text(encoding="utf-8")
    assert "Amigos" in sidebar and "Parches" in sidebar and "Ctrl+7" in sidebar
    theme = (QML_DIR / "theme" / "Theme.qml").read_text(encoding="utf-8")
    assert "applyCustomTheme" in theme
    settings = (QML_DIR / "screens" / "SettingsScreen.qml").read_text(encoding="utf-8")
    for marker in ("importMatchesDialog", "App.privacyMode", "App.setPrivacyMode", "App.miniMode",
                   "App.autoUpdateCheck", "exportProfileHtml", "importThemeDialog", "exportThemeDialog",
                   "setWeeklyGoals"):
        assert marker in settings, marker
    dashboard = (QML_DIR / "screens" / "DashboardScreen.qml").read_text(encoding="utf-8")
    for marker in ("screen.d.report", "screen.d.goals", "screen.d.insights", "Dashboard.shareCard"):
        assert marker in dashboard, marker
    history = (QML_DIR / "screens" / "HistoryScreen.qml").read_text(encoding="utf-8")
    for marker in ("History.tagOptions", "History.savedOptions", "saveCurrentFilter", "applySavedFilter"):
        assert marker in history, marker
    detail = (QML_DIR / "screens" / "DetailScreen.qml").read_text(encoding="utf-8")
    for marker in ("Detail.noteText", "Detail.saveNote", "Detail.shareCard", "App.privacyMode", "App.maskName"):
        assert marker in detail, marker
    trends = (QML_DIR / "screens" / "TrendsScreen.qml").read_text(encoding="utf-8")
    assert "screen.d.items" in trends and "Objetos más ganadores" in trends
    friends = (QML_DIR / "screens" / "FriendsScreen.qml").read_text(encoding="utf-8")
    assert "Friends.enter" in friends and "Friends.compareData" in friends


def test_navegacion_siete_secciones(app_vm):
    app_vm.setNav(4)
    assert app_vm.navIndex == 4
    app_vm.setNav(5)
    assert app_vm.navIndex == 5
    app_vm.setNav(6)
    assert app_vm.navIndex == 6
    app_vm.setNav(99)
    assert app_vm.navIndex == 6
    app_vm.setNav(0)
    assert app_vm.navIndex == 0


# ------------------------------------------------------- amigos: diseno y datos
def test_amigos_comparativa_tiene_datos_extendidos_y_layout_dinamico(qtbot, app_vm, synth_db):
    from data import database
    from services import friends as friends_service

    conn = database.connect(synth_db)
    try:
        ids = [int(r["match_id"]) for r in conn.execute(
            "SELECT match_id FROM matches WHERE account_id = ? ORDER BY start_time DESC LIMIT 2", (ACCOUNT,)
        )]
        with conn:
            conn.execute("UPDATE matches SET won = 1 WHERE account_id = ? AND match_id = ?", (ACCOUNT, ids[0]))
            conn.execute("UPDATE matches SET won = 0 WHERE account_id = ? AND match_id = ?", (ACCOUNT, ids[1]))
        database.save_match_players(conn, ids[0], [
            {"account_id": ACCOUNT, "hero_id": 1, "team": 0, "kills": 10, "deaths": 2, "assists": 5, "net_worth": 30000},
            {"account_id": 777001, "hero_id": 2, "team": 0, "kills": 4, "deaths": 6, "assists": 7, "net_worth": 20000},
        ])
        database.save_match_players(conn, ids[1], [
            {"account_id": ACCOUNT, "hero_id": 1, "team": 1, "kills": 3, "deaths": 8, "assists": 2, "net_worth": 12000},
            {"account_id": 777001, "hero_id": 2, "team": 0, "kills": 9, "deaths": 2, "assists": 4, "net_worth": 28000},
        ])
        cmp = friends_service.compare_players(conn, ACCOUNT, 777001)
    finally:
        conn.close()

    assert "lastSharedText" in cmp and cmp["lastSharedText"]
    assert isinstance(cmp["recentShared"], list) and cmp["recentShared"]
    item = cmp["recentShared"][0]
    for key in ("matchId", "dateText", "resultText", "friendResultText", "myKdaText", "friendKdaText", "sameTeam"):
        assert key in item, key
    assert cmp["headToHead"]["togetherGames"] + cmp["headToHead"]["rivalGames"] == cmp["shared"]

    from services.paths import QML_DIR
    friends_qml = (QML_DIR / "screens" / "FriendsScreen.qml").read_text(encoding="utf-8")
    assert "compareCol" in friends_qml
    assert "Math.max" in friends_qml
    assert "recentShared" in friends_qml
    assert "height: 190" not in friends_qml
    assert "myAvatar" in friends_qml and "friendAvatar" in friends_qml
    assert "clip: true" in friends_qml
    assert "radius: 48" in friends_qml
    assert "DLIcon" in friends_qml


# ------------------------------------------------------- party: servicio
def test_party_stats_devuelve_companeros_y_sinergia(synth_db):
    from data import database
    from services import party as party_service

    conn = database.connect(synth_db)
    try:
        ids = [int(r["match_id"]) for r in conn.execute(
            "SELECT match_id FROM matches WHERE account_id = ? ORDER BY start_time DESC LIMIT 1", (ACCOUNT,)
        )]
        with conn:
            database.save_match_players(conn, ids[0], [
                {"account_id": ACCOUNT, "hero_id": 1, "team": 0, "kills": 5, "deaths": 2, "assists": 3, "net_worth": 20000},
                {"account_id": 777001, "hero_id": 2, "team": 0, "kills": 4, "deaths": 4, "assists": 6, "net_worth": 18000},
            ])
        stats = party_service.party_stats(conn, ACCOUNT)
    finally:
        conn.close()

    assert isinstance(stats, list)
    assert stats and stats[0]["accountId"] == 777001
    for key in ("games", "wins", "winRate", "synergy", "lastPlayedText"):
        assert key in stats[0], key


# ------------------------------------------------------- dashboard: nuevas metricas
def test_dashboard_expone_nuevas_metricas():
    from services.paths import QML_DIR
    dashboard = (QML_DIR / "screens" / "DashboardScreen.qml").read_text(encoding="utf-8")
    for marker in ("Nuevas metricas", "bestStreak", "winProbability", "achievements", "heroPicks"):
        assert marker in dashboard, marker
