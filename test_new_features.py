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
