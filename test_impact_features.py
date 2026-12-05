"""Pruebas de las 10 funciones nuevas: récords, forma, sesión/tilt, modos, horarios,
dominio, pool, nota por partida, etiquetas y copias de seguridad."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from conftest import ACCOUNT, build_db, wait_state


def _row(ts, won, hero_id=1, hero_name="Haze", **kw):
    base = {
        "match_id": int(ts), "account_id": ACCOUNT, "hero_id": hero_id, "hero_name": hero_name,
        "start_time": int(ts), "won": won, "kills": 8, "deaths": 3, "assists": 6,
        "net_worth": 30000, "duration_s": 2400, "game_mode": 1, "match_mode": 4,
    }
    base.update(kw)
    return base


# ------------------------------------------------------- lógica pura
def test_records_y_nota_por_partida():
    from data import insights

    assert insights.personal_records([]) == []
    rows = [
        _row(1000, 1, kills=12, deaths=1, assists=10, net_worth=42000, duration_s=2000),
        _row(2000, 1, kills=4, deaths=0, assists=6, net_worth=26000, duration_s=1500),
        _row(3000, 0, kills=2, deaths=9, assists=1, net_worth=12000, duration_s=3000),
    ]
    records = insights.personal_records(rows)
    by_id = {r["id"]: r for r in records}
    assert by_id["kills"]["value"] == "12"
    assert by_id["souls"]["value"] == "42.000"
    assert by_id["longest"]["value"] == "50:00"
    assert by_id["fastest_win"]["value"] == "25:00"
    assert by_id["fewest_deaths"]["value"] == "0"
    assert by_id["streak"]["value"] == "2"
    assert all({"id", "label", "value"} <= set(r) for r in records)

    great = insights.match_rating(rows[0])
    assert 0 <= great["score"] <= 100 and great["grade"] in ("S", "A", "B", "C", "D")
    assert great["score"] >= 80 and great["grade"] in ("S", "A")
    assert sum(b["points"] for b in great["breakdown"]) == pytest.approx(great["score"], abs=2)
    loss = insights.match_rating(rows[2])
    assert loss["score"] < great["score"]
    assert insights.match_rating({})["score"] == 0
    partial = insights.match_rating({"won": 1, "kills": 3})
    assert 0 <= partial["score"] <= 100


def test_forma_reciente_y_muestra_baja():
    from data import insights

    now = 1_800_000_000
    recent_wins = [_row(now - i * 60, 1) for i in range(10)]
    old_losses = [_row(now - 100000 - i * 60, 0) for i in range(10)]
    form = insights.form_comparison(recent_wins + old_losses, sample=10)
    assert form["hasData"] is True and form["trend"] == "up"
    assert form["winRateText"] == "100.0%" and form["prevWinRateText"] == "0.0%"
    assert form["deltaText"].startswith("+")
    assert form["kdaDeltaText"] != "—"

    low = insights.form_comparison(recent_wins[:4] + old_losses[:4], sample=10)
    assert low["hasData"] is False and low["verdict"]
    empty = insights.form_comparison([])
    assert empty["hasData"] is False


def test_sesiones_tilt_y_ventana():
    from data import insights

    base = 1_800_000_000
    same_session = [_row(base + i * 3600, 1) for i in range(4)]
    session = insights.session_analysis(same_session)
    assert session["hasData"] is True and session["sessions"] == 1
    assert session["lastGames"] == 4 and session["lastWins"] == 4
    separated = same_session + [_row(base + 10 * 3600, 1)]
    assert insights.session_analysis(separated)["sessions"] == 2

    # 2 victorias y luego 8 derrotas: tras dos derrotas seguidas se pierde siempre
    sequence = [1, 1] + [0] * 7
    rows = [_row(base + i * 3600, won) for i, won in enumerate(sequence)]
    tilt = insights.session_analysis(rows)["tilt"]
    assert tilt["sample"] == 5
    assert tilt["hasWarning"] is True
    assert "0.0%" in tilt["text"]
    # muestra insuficiente: no inventa aviso
    short = insights.session_analysis([_row(base, 0), _row(base + 60, 0), _row(base + 120, 1)])["tilt"]
    assert short["sample"] == 1 and short["hasWarning"] is False


def test_modos_horarios_y_etiquetas():
    from data import insights

    rows = [
        _row(1000, 1, game_mode=1, match_mode=4),   # ranked
        _row(2000, 0, game_mode=1, match_mode=4),
        _row(3000, 1, game_mode=1, match_mode=0),   # standard
        _row(4000, 1, game_mode=4, match_mode=5),   # street brawl
    ]
    modes = {m["key"]: m for m in insights.mode_breakdown(rows)}
    assert modes["ranked"]["games"] == 2 and modes["ranked"]["winRateText"] == "50.0%"
    assert modes["normal"]["games"] == 1
    assert modes["brawl"]["games"] == 1
    assert "other" not in modes

    evening = [datetime(2026, 3, 1, 18, 30, i).timestamp() for i in range(1, 5)]
    morning = [datetime(2026, 3, 1, 10, 0, i).timestamp() for i in range(1, 5)]
    hour_rows = [_row(ts, 1) for ts in evening] + [_row(ts, 0) for ts in morning]
    hours = insights.best_play_hours(hour_rows)
    assert hours[0]["label"].startswith("18:00")
    assert hours[0]["winRateText"] == "100.0%"
    assert insights.best_play_hours(hour_rows, min_games=10) == []

    tags = insights.tag_performance(rows, {1000: ["carry", "mid"], 2000: ["carry"]})
    by_tag = {t["tag"]: t for t in tags}
    assert by_tag["carry"]["games"] == 2 and by_tag["carry"]["winRateText"] == "50.0%"
    assert insights.tag_performance(rows, {}) == []


def test_dominio_y_pool_de_heroes():
    from data import insights

    assert insights.mastery_for(0, 0, 0, 0)["level"] == 1
    low = insights.mastery_for(3, 1, 5, 4)
    high = insights.mastery_for(30, 20, 200, 120)
    assert high["level"] > low["level"]
    assert high["level"] <= insights.MASTERY_MAX_LEVEL
    assert 0.0 <= high["progress"] <= 1.0

    rows = (
        [_row(1000 + i, 1, hero_id=1, hero_name="Haze") for i in range(6)]
        + [_row(2000 + i, 0, hero_id=2, hero_name="Abrams") for i in range(4)]
        + [_row(3000, 1, hero_id=3, hero_name="Bebop")]
    )
    names = {1: "Haze", 2: "Abrams", 3: "Bebop"}
    mastery = insights.hero_mastery(rows, names)
    assert mastery[0]["heroId"] == 1 and mastery[0]["level"] >= 1
    assert all({"name", "level", "xp", "levelText", "nextText"} <= set(m) for m in mastery)

    pool = insights.hero_pool(rows, names)
    assert pool["hasData"] is True and pool["depth"] == 2
    assert [c["name"] for c in pool["comfort"]] == ["Haze"]
    assert [w["name"] for w in pool["weak"]] == ["Abrams"]
    assert pool["offPoolGames"] == 1
    assert 0 < pool["topSharePct"] <= 100
    assert insights.hero_pool([], names)["hasData"] is False


# ------------------------------------------------------- copias de seguridad
def test_copias_de_seguridad_crear_restaurar_y_validar(tmp_path):
    from services import backup_service

    db = tmp_path / "deadlock.db"
    build_db(db, count=12)
    folder = tmp_path / "backups"

    result = backup_service.create_backup(db, folder)
    assert Path(result["path"]).is_file() and result["name"].startswith(backup_service.BACKUP_PREFIX)
    assert len(backup_service.list_backups(folder)) == 1
    assert backup_service.validate_db(result["path"]) is True

    # simular pérdida de datos y restaurar
    import sqlite3

    conn = sqlite3.connect(str(db))
    conn.execute("DELETE FROM matches")
    conn.commit()
    assert conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 0
    conn.close()

    restored = backup_service.restore_backup(db, result["path"], folder)
    assert restored["matches"] == 12
    assert restored["safetyBackup"] and Path(restored["safetyBackup"]).is_file()
    conn = sqlite3.connect(str(db))
    assert conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 12
    conn.close()

    bad = tmp_path / "bad.db"
    bad.write_text("no es sqlite", encoding="utf-8")
    assert backup_service.validate_db(bad) is False
    with pytest.raises(ValueError):
        backup_service.restore_backup(db, bad, folder)
    with pytest.raises(ValueError):
        backup_service.create_backup(tmp_path / "missing.db", folder)
    assert backup_service.delete_backup(tmp_path / "fuera.db", folder) is False

    for _ in range(6):
        backup_service.create_backup(db, folder)
    removed = backup_service.prune_backups(folder, keep=5)
    assert removed >= 1
    assert len(backup_service.list_backups(folder)) == 5


# ------------------------------------------------------- base, loaders y VMs
def test_base_etiquetas_loaders_y_modelo(synth_db):
    from data import analytics, database, insights
    from data.models import decorate_match
    from viewmodels import loaders

    conn = database.connect(synth_db)
    try:
        ids = [int(r["match_id"]) for r in conn.execute(
            "SELECT match_id FROM matches WHERE account_id = ? ORDER BY start_time DESC LIMIT 2", (ACCOUNT,)
        )]
        with conn:
            conn.execute("UPDATE matches SET won = 1 WHERE account_id = ? AND match_id = ?", (ACCOUNT, ids[0]))
            conn.execute("UPDATE matches SET won = 0 WHERE account_id = ? AND match_id = ?", (ACCOUNT, ids[1]))
        database.save_match_note(conn, ACCOUNT, ids[0], "buena", "carry, mid")
        database.save_match_note(conn, ACCOUNT, ids[1], "mala", "carry")
        notes = database.match_notes_map(conn, ACCOUNT)
        assert sorted(notes[ids[0]]) == ["carry", "mid"]
        hero_id = int(conn.execute(
            "SELECT hero_id FROM matches WHERE account_id = ? LIMIT 1", (ACCOUNT,)
        ).fetchone()[0])
    finally:
        conn.close()

    dashboard = loaders.load_dashboard(str(synth_db), ACCOUNT, 0, 0)
    assert isinstance(dashboard["records"], list)
    assert "hasData" in dashboard["form"] and "tilt" in dashboard["session"]

    trends = loaders.load_trends(str(synth_db), ACCOUNT, 20)
    assert isinstance(trends["modes"], list) and trends["modes"]
    assert isinstance(trends["hours"], list)
    tags = {t["tag"]: t for t in trends["tags"]}
    assert tags["carry"]["games"] == 2

    heroes = loaders.load_heroes(str(synth_db), ACCOUNT)
    assert heroes["mastery"] and heroes["pool"]["hasData"] is True
    assert "masteryLevel" in heroes["heroes"][0] and "masteryText" in heroes["heroes"][0]

    detail = loaders.load_hero_detail(str(synth_db), ACCOUNT, hero_id)
    assert detail["masteryText"] and "masteryProgress" in detail

    row = {
        "match_id": 5, "account_id": ACCOUNT, "hero_id": hero_id, "hero_name": "Haze",
        "start_time": 1_700_000_000, "won": 1, "kills": 10, "deaths": 1, "assists": 9,
        "net_worth": 40000, "duration_s": 2400, "game_mode": 1, "match_mode": 4,
    }
    decorated = decorate_match(row)
    assert decorated["ratingGrade"] in ("S", "A", "B", "C", "D")
    assert 0 <= decorated["ratingScore"] <= 100
    assert decorated["ratingLabel"]


def test_detalle_incluye_nota_por_partida():
    from services.sync_service import build_detail_payload

    row = {"account_id": 1, "match_id": 99, "hero_id": 1, "hero_name": "Haze",
           "start_time": 1700000000, "won": 1, "kills": 8, "deaths": 1, "assists": 7,
           "duration_s": 2000, "net_worth": 30000, "last_hits": 100, "denies": 5,
           "hero_level": 20, "game_mode": 1, "match_mode": 4}
    detail = {"winning_team": "Team0", "players": [
        {"account_id": 1, "hero_id": 1, "team": "Team0", "kills": 8, "deaths": 1, "assists": 7, "net_worth": 30000},
    ]}
    payload = build_detail_payload(row, detail, {}, {}, {1: "Haze"}, {})
    assert payload["rating"]["score"] == payload["ratingScore"]
    assert payload["ratingGrade"] in ("S", "A", "B", "C", "D")
    assert len(payload["ratingBreakdown"]) == 4
    assert payload["ratingLabel"]


def test_vms_exponen_las_funciones_nuevas(qtbot, app_vm, synth_db):
    from viewmodels.dashboard_vm import DashboardVM
    from viewmodels.heroes_vm import HeroesVM
    from viewmodels.trends_vm import TrendsVM

    dash = DashboardVM(app_vm)
    dash.enter()
    assert wait_state(qtbot, dash) == "ready"
    data = dash.data
    assert data["records"] and "form" in data and "session" in data
    assert "tilt" in data["session"]

    trends = TrendsVM(app_vm)
    trends.enter()
    assert wait_state(qtbot, trends) == "ready"
    assert trends.data["modes"] and "hours" in trends.data and "tags" in trends.data

    heroes = HeroesVM(app_vm)
    heroes.enter()
    assert wait_state(qtbot, heroes) == "ready"
    assert heroes.data["mastery"] and "pool" in heroes.data
    assert all("masteryLevel" in h for h in heroes.data["heroes"])


def test_settings_vm_crea_y_restaura_copia(qtbot, app_vm, synth_db):
    import sqlite3

    from services import backup_service
    from viewmodels.settings_vm import SettingsVM

    toasts = []
    app_vm.toastRequested.connect(lambda msg, kind: toasts.append((msg, kind)))
    vm = SettingsVM(app_vm)
    assert vm.backupBusy is False
    assert isinstance(vm.backups, list)

    vm.createBackup()
    qtbot.waitUntil(lambda: not vm.backupBusy and len(vm.backups) >= 1, timeout=8000)
    assert toasts and toasts[-1][1] == "ok"
    path = vm.backups[0]["path"]
    assert Path(path).is_file()

    conn = sqlite3.connect(str(synth_db))
    conn.execute("DELETE FROM matches")
    conn.commit()
    conn.close()

    vm.restoreBackup(path)
    qtbot.waitUntil(lambda: not vm.backupBusy and toasts[-1][0].lower().find("480") >= 0, timeout=8000)
    assert toasts[-1][1] == "ok"
    conn = sqlite3.connect(str(synth_db))
    assert conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 480
    conn.close()

    vm.deleteBackup(path)
    assert all(b["path"] != path for b in vm.backups)
    assert backup_service.validate_db(synth_db) is True


def test_qml_expone_las_funciones_nuevas():
    from services.paths import QML_DIR

    dashboard = (QML_DIR / "screens" / "DashboardScreen.qml").read_text(encoding="utf-8")
    assert "DLGrowthRow" in dashboard
    growth = (QML_DIR / "components" / "DLGrowthRow.qml").read_text(encoding="utf-8")
    for marker in ("Forma reciente", "Sesión y tilt", "Récords personales", "DLScoreRing"):
        assert marker in growth, marker
    trends = (QML_DIR / "screens" / "TrendsScreen.qml").read_text(encoding="utf-8")
    assert "DLTrendsExtraRow" in trends
    extra = (QML_DIR / "components" / "DLTrendsExtraRow.qml").read_text(encoding="utf-8")
    for marker in ("Modos de juego", "Mejores horarios", "Etiquetas", "modeIcon", "DLIcon"):
        assert marker in extra, marker
    ring = (QML_DIR / "components" / "DLScoreRing.qml").read_text(encoding="utf-8")
    assert "Repeater" in ring and "Rotation" in ring
    heroes = (QML_DIR / "screens" / "HeroesScreen.qml").read_text(encoding="utf-8")
    for marker in ("Tu pool de héroes", "masteryText", "Dominio", "screen.d.pool"):
        assert marker in heroes, marker
    history = (QML_DIR / "screens" / "HistoryScreen.qml").read_text(encoding="utf-8")
    assert "ratingGrade" in history and "ratingScore" in history
    detail = (QML_DIR / "screens" / "DetailScreen.qml").read_text(encoding="utf-8")
    assert "ratingGrade" in detail and "ratingLabel" in detail
    settings = (QML_DIR / "screens" / "SettingsScreen.qml").read_text(encoding="utf-8")
    for marker in ("Copias de seguridad", "Settings.createBackup", "Settings.restoreBackup", "Settings.deleteBackup"):
        assert marker in settings, marker


def test_iconos_y_assets_de_diseno():
    from services.paths import ASSETS_DIR, QML_DIR

    for name in ("trophy", "medal", "tag", "database", "gauge", "sun", "arrow-up", "arrow-down", "layers"):
        path = ASSETS_DIR / "icons" / f"{name}.svg"
        assert path.is_file() and "<svg" in path.read_text(encoding="utf-8"), name
    assert (QML_DIR / "components" / "DLScoreRing.qml").is_file()
    assert (QML_DIR / "components" / "DLGrowthRow.qml").is_file()
    assert (QML_DIR / "components" / "DLTrendsExtraRow.qml").is_file()


def test_records_y_pool_incluyen_visual_de_heroe():
    from data import insights

    row = _row(1000, 1, hero_id=1, hero_name="Haze", kills=10, deaths=1, assists=8)
    records = insights.personal_records([row])
    best = {r["id"]: r for r in records}["kda"]
    assert "art" in best and "accent" in best and "heroIcon" in best

    rows = [_row(1000 + i, 1, hero_id=1, hero_name="Haze") for i in range(4)]
    pool = insights.hero_pool(rows, {1: "Haze"})
    assert pool["comfort"][0]["art"] == insights.hero_visual("Haze")["art"]
    assert pool["topHero"]["name"] == "Haze"

