"""Pruebas ampliadas de datos, servicios y utilidades del proyecto."""
from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

import deadlock_tracker as dt
from conftest import ACCOUNT, build_db


def _row(ts, won, hero_id=1, hero_name="Haze", **kw):
    base = {
        "match_id": int(ts), "account_id": ACCOUNT, "hero_id": hero_id, "hero_name": hero_name,
        "start_time": int(ts), "won": won, "kills": 8, "deaths": 3, "assists": 6,
        "net_worth": 30000, "duration_s": 2400, "game_mode": 1, "match_mode": 4,
    }
    base.update(kw)
    return base


def _seed_db(path: Path) -> Path:
    conn = dt.connect(str(path))
    dt.save_heroes(conn, {1: "Haze", 2: "Abrams"})
    dt.set_default_player(conn, ACCOUNT)
    conn.close()
    return path


# ---------------------------------------------------------------- insights
def test_records_vacios_y_con_campos_visuales():
    from data import insights

    assert insights.personal_records([]) == []
    rows = [_row(1000, 1, hero_name="Haze", kills=15, deaths=0, assists=9)]
    records = {r["id"]: r for r in insights.personal_records(rows)}
    assert "kda" in records and "kills" in records and "fewest_deaths" in records
    assert records["kills"]["heroName"] == "Haze"
    assert records["kills"]["heroKey"] == "haze"
    assert records["kills"]["accent"].startswith("#")


def test_records_sin_datos_positivos_no_inventan_marcas():
    from data import insights

    rows = [_row(1000, 0, kills=0, deaths=5, assists=0, net_worth=0, duration_s=0)]
    ids = {r["id"] for r in insights.personal_records(rows)}
    assert "kills" not in ids and "souls" not in ids and "longest" not in ids
    assert "fastest_win" not in ids and "streak" not in ids


def test_insights_num_y_match_date_toleran_basura():
    from data import insights

    assert insights._num("12.5") == 12.5
    assert insights._num(None, 7.0) == 7.0
    assert insights._num("abc", 3.0) == 3.0
    assert insights._match_date({}) == ""
    assert insights._match_date({"start_time": "no"}) == ""
    assert insights._match_date({"start_time": 1_700_000_000}).count("/") == 2


def test_forma_reciente_baja_y_estable():
    from data import insights

    now = 1_800_000_000
    recent_loss = [_row(now - i * 60, 0) for i in range(6)]
    old_win = [_row(now - 100_000 - i * 60, 1) for i in range(6)]
    down = insights.form_comparison(recent_loss + old_win, sample=6)
    assert down["trend"] == "down"
    assert down["deltaText"].startswith("-")
    assert down["winRatePct"] == 0.0 and down["prevWinRatePct"] == 100.0

    same = [_row(now - i * 60, 1 if i % 2 == 0 else 0) for i in range(6)]
    same_old = [_row(now - 100_000 - i * 60, 1 if i % 2 == 0 else 0) for i in range(6)]
    flat = insights.form_comparison(same + same_old, sample=6)
    assert flat["trend"] == "flat"
    assert "estable" in flat["verdict"].lower() or "steady" in flat["verdict"].lower()


def test_forma_reciente_muestra_minima_por_defecto():
    from data import insights

    now = 1_800_000_000
    rows = [_row(now - i, 1) for i in range(4)] + [_row(now - 5000 - i, 0) for i in range(4)]
    form = insights.form_comparison(rows)
    assert form["hasData"] is False
    assert form["sample"] == insights.FORM_SAMPLE
    assert form["recentGames"] == 8 and form["prevGames"] == 0


def test_sesion_agrupa_por_descanso_y_mide_tilt():
    from data import insights

    base = 1_800_000_000
    losses = [_row(base + i * 60, 0) for i in range(10)]
    wins = [_row(base + (10 + i) * 60, 1) for i in range(6)]
    data = insights.session_analysis(losses + wins)
    assert data["sessions"] == 1
    assert data["lastGames"] == 16 and data["lastWins"] == 6
    assert data["lastWinRate"] == pytest.approx(6 / 16, abs=0.001)
    assert data["tilt"]["sample"] >= insights.TILT_MIN_SAMPLE
    assert data["tilt"]["hasWarning"] is True
    assert len(data["lastResults"]) <= 12
    assert set(data["lastResults"]) <= {-1, 0, 1}


def test_sesion_sin_partidas_devuelve_vacio():
    from data import insights

    data = insights.session_analysis([])
    assert data["hasData"] is False and data["sessions"] == 0
    assert data["lastGames"] == 0 and data["lastResults"] == []
    assert data["lastWinRate"] == -1.0


def test_sesion_separa_sesiones_por_hueco():
    from data import insights

    base = 1_800_000_000
    rows = [_row(base, 1), _row(base + 3600, 0), _row(base + 10 * 3600, 1)]
    data = insights.session_analysis(rows, gap_minutes=120)
    assert data["sessions"] == 2
    assert data["lastGames"] == 1 and data["lastWins"] == 1
    assert data["lastResults"] == [1]


def test_mode_breakdown_agrupa_los_cuatro_tipos():
    from data import insights

    rows = [
        _row(1, 1, game_mode=1, match_mode=4),
        _row(2, 0, game_mode=1, match_mode=4),
        _row(3, 1, game_mode=1, match_mode=1),
        _row(4, 0, game_mode=4, match_mode=4),
        _row(5, 1, game_mode=9, match_mode=9),
    ]
    out = insights.mode_breakdown(rows + [None])
    by_key = {m["key"]: m for m in out}
    assert set(by_key) == {"ranked", "normal", "brawl", "other"}
    assert by_key["ranked"]["games"] == 2 and by_key["ranked"]["wins"] == 1
    assert by_key["ranked"]["winRateText"].endswith("%")
    assert all(m["kdaText"] for m in out)


def test_mode_breakdown_vacio():
    from data import insights

    assert insights.mode_breakdown([]) == []
    assert insights.mode_breakdown([None, "x"]) == []


def test_best_play_hours_filtra_muestra_y_ordena():
    from data import insights

    def ts(hour, minute=0, day=5):
        return datetime(2026, 1, day, hour, minute).timestamp()

    rows = [_row(ts(15, m), 1) for m in range(4)]
    rows += [_row(ts(3, m), 0) for m in range(4)]
    rows += [_row(ts(9, m), 1) for m in range(2)]
    out = insights.best_play_hours(rows, min_games=3, limit=2)
    assert len(out) == 2
    assert out[0]["label"] == "15:00–18:00"
    assert out[0]["winRate"] == 1.0
    assert out[1]["label"] == "03:00–06:00"
    assert out[1]["wins"] == 0
    assert insights.best_play_hours(rows, min_games=10) == []


def test_best_play_hours_ignora_timestamps_invalidos():
    from data import insights

    rows = [{"start_time": 0}, {"start_time": None}, {"start_time": "x"}, {}]
    assert insights.best_play_hours(rows, min_games=1) == []


def test_mastery_for_niveles_y_tope():
    from data import insights

    low = insights.mastery_for(0, 0, 0, 0)
    assert low["level"] == 1 and low["xp"] == 0 and low["progress"] == 0.0
    assert low["nextLevelXp"] == insights.MASTERY_STEP
    mid = insights.mastery_for(3, 3, 12, 6)
    assert mid["xp"] == 330 and mid["level"] == 2
    assert mid["progress"] == pytest.approx(0.1)
    top = insights.mastery_for(1000, 1000, 1000, 1000)
    assert top["level"] == insights.MASTERY_MAX_LEVEL
    assert top["progress"] == 1.0 and top["nextText"] == "300/300 XP"
    assert top["nextLevelXp"] == insights.MASTERY_MAX_LEVEL * insights.MASTERY_STEP
    neg = insights.mastery_for(-5, -2, -1, -3)
    assert neg["xp"] == 0 and neg["level"] == 1


def test_hero_mastery_ordena_y_usa_fallback():
    from data import insights

    rows = [
        _row(1000, 1, hero_id=1, hero_name="Haze", kills=10, assists=10),
        _row(2000, 1, hero_id=1, hero_name="Haze", kills=10, assists=10),
        _row(3000, 0, hero_id=2, hero_name="Abrams", kills=1, assists=1),
    ]
    mastery = insights.hero_mastery(rows, {1: "Haze"})
    assert [m["name"] for m in mastery] == ["Haze", "Abrams"]
    assert mastery[0]["xp"] > mastery[1]["xp"]
    fallback = insights.hero_mastery([_row(4000, 1, hero_id=3, hero_name="Bebop")], {})
    assert fallback[0]["name"] == "Bebop"
    unknown = insights.hero_mastery([_row(5000, 1, hero_id=4, hero_name="")], {})
    assert unknown[0]["name"] == "Hero 4"
    assert insights.mastery_map([{"hero_id": "x"}]) == {}


def test_hero_pool_vacio_devuelve_estructura():
    from data import insights

    pool = insights.hero_pool([], {})
    assert pool["hasData"] is False and pool["depth"] == 0
    assert pool["comfort"] == [] and pool["weak"] == []
    assert pool["topShareText"] == "—" and pool["verdict"]


def test_hero_pool_comodos_flacos_y_fuera_de_pool():
    from data import insights

    rows = []
    for i in range(4):
        rows.append(_row(1000 + i, 1, hero_id=1, hero_name="Haze"))
    for i in range(4):
        rows.append(_row(2000 + i, 0, hero_id=2, hero_name="Abrams"))
    rows.append(_row(3000, 1, hero_id=3, hero_name="Bebop"))
    names = {1: "Haze", 2: "Abrams", 3: "Bebop"}
    pool = insights.hero_pool(rows, names)
    assert pool["hasData"] is True
    assert pool["depth"] == 2
    assert [h["name"] for h in pool["comfort"]] == ["Haze"]
    assert [h["name"] for h in pool["weak"]] == ["Abrams"]
    assert pool["offPoolGames"] == 1
    assert pool["topHero"]["name"] == "Haze"
    assert pool["topSharePct"] == pytest.approx(44.4, abs=0.1)
    assert pool["comfort"][0]["art"] == insights.hero_visual("Haze")["art"]
    assert "art" in pool["weak"][0] and "icon" in pool["comfort"][0]


def test_hero_pool_sin_comodos_muestra_veredicto():
    from data import insights

    rows = [_row(1000 + i, 1 if i % 2 else 0, hero_id=1, hero_name="Haze") for i in range(4)]
    pool = insights.hero_pool(rows, {1: "Haze"})
    assert pool["comfort"] == [] and pool["weak"] == []
    assert "55" in pool["verdict"] or "comfort" in pool["verdict"].lower()


def test_match_rating_nota_limites_y_desglose():
    from data import insights

    empty = insights.match_rating({})
    assert empty["score"] == 0 and empty["grade"] == "D"
    perfect = insights.match_rating({
        "won": 1, "kills": 20, "deaths": 0, "assists": 10,
        "net_worth": 60000, "duration_s": 1800,
    })
    assert perfect["score"] == 100 and perfect["grade"] == "S"
    assert sum(b["points"] for b in perfect["breakdown"]) == 100
    assert all(b["max"] > 0 and b["label"] for b in perfect["breakdown"])
    bad = insights.match_rating({
        "won": 0, "kills": 0, "deaths": 30, "assists": 0,
        "net_worth": 0, "duration_s": 0,
    })
    assert bad["score"] == 0 and bad["grade"] == "D"


def test_souls_per_min_of_row_casos_borde():
    from data import insights

    assert insights.souls_per_min_of_row({"duration_s": 0, "net_worth": 100}) is None
    assert insights.souls_per_min_of_row({"duration_s": 60}) is None
    assert insights.souls_per_min_of_row({"duration_s": 60, "net_worth": "abc"}) is None
    assert insights.souls_per_min_of_row({"duration_s": 60, "net_worth": 700}) == pytest.approx(700.0)


def test_tag_performance_agrupa_limpia_y_ordena():
    from data import insights

    rows = [
        _row(1000, 1, match_id=10),
        _row(2000, 0, match_id=11),
        _row(3000, 1, match_id=12),
    ]
    notes = {
        "10": ["ranked", "  ranked "],
        "11": ["ranked", ""],
        "12": ["fun"],
        "999": ["ignorada"],
        "x": ["mala"],
    }
    out = insights.tag_performance(rows, notes)
    assert [t["tag"] for t in out] == ["ranked", "fun"]
    assert out[0]["games"] == 2 and out[0]["wins"] == 1
    assert out[0]["kdaText"]
    assert insights.tag_performance(rows, {}) == []
    assert insights.tag_performance(rows, None) == []


# ---------------------------------------------------------------- analytics
def test_analytics_kda_y_souls_por_minuto():
    from data import analytics

    assert analytics.match_kda({"kills": 5, "deaths": 0, "assists": 5}) == 10.0
    assert analytics.match_kda({}) == 0.0
    assert analytics.souls_per_min([]) is None
    assert analytics.souls_per_min([{"duration_s": 0, "net_worth": 100}]) is None
    assert analytics.souls_per_min([{"duration_s": 60, "net_worth": 600}]) == pytest.approx(600.0)
    assert analytics.row_souls_per_min({}) is None


def test_analytics_chrono_ordena_por_fecha():
    from data import analytics

    rows = [{"start_time": 3, "match_id": 1}, {"start_time": 1, "match_id": 2},
            {"start_time": 3, "match_id": 0}]
    ordered = analytics.chrono(rows)
    assert [r["match_id"] for r in ordered] == [2, 0, 1]


def test_analytics_rolling_mean_y_decimate():
    from data import analytics

    assert analytics.rolling_mean([], 5) == []
    assert analytics.rolling_mean([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]
    wide = analytics.rolling_mean([1, 2, 3, 4, 5, 6], 10)
    assert wide[:4] == [None, None, None, None]
    assert wide[4] == pytest.approx(3.0)

    points = [{"x": i, "y": i} for i in range(10)]
    assert analytics.decimate(points, 20) == points
    reduced = analytics.decimate(points, 3)
    assert reduced[-1] == points[-1]
    assert len(reduced) <= 4


def test_analytics_series_points_y_win_rate():
    from data import analytics

    pts = analytics.series_points([1.234, None, 2.0])
    assert pts == [{"x": 1, "y": 1.23}, {"x": 3, "y": 2.0}]
    rows = [_row(1000 + i, 1) for i in range(6)]
    wr = analytics.win_rate_points(rows, window=5)
    assert wr and wr[-1]["y"] == pytest.approx(100.0)
    assert wr[0]["x"] == 5
    souls = analytics.souls_points(rows, window=5)
    assert souls and souls[-1]["y"] == pytest.approx(750.0)


def test_analytics_weekly_kda_agrupa_semanas():
    from data import analytics

    base = datetime(2026, 1, 5, 12, 0).timestamp()
    rows = [_row(base, 1, kills=4, deaths=2, assists=6),
            _row(base + 3600, 0, kills=2, deaths=4, assists=2)]
    weeks = analytics.weekly_kda(rows, weeks=4)
    assert len(weeks) == 1
    assert weeks[0]["games"] == 2
    assert weeks[0]["kda"] == round((6 + 8) / 6, 2)
    assert weeks[0]["year"] >= 2026
    assert analytics.weekly_kda([]) == []


def test_analytics_heatmap_168_celdas_y_conteo():
    from data import analytics

    cells = analytics.heatmap([])
    assert len(cells) == 168
    assert all(c["games"] == 0 and c["winRate"] == -1.0 for c in cells)
    ts = datetime(2026, 1, 5, 14, 0).timestamp()
    cells = analytics.heatmap([_row(ts, 1), _row(ts + 60, 0), {"start_time": 0}])
    hit = cells[datetime.fromtimestamp(ts).weekday() * 24 + 14]
    assert hit["games"] == 2 and hit["wins"] == 1
    assert hit["winRate"] == 0.5


def test_analytics_last_matches_strip_estados():
    from data import analytics

    rows = [
        _row(3000, 1, hero_name="Haze"),
        _row(2000, 0, hero_name="Abrams"),
        _row(1000, None, hero_name=""),
    ]
    strip = analytics.last_matches_strip(rows, limit=2)
    assert len(strip) == 2
    assert strip[0]["known"] is True and strip[0]["won"] is True
    assert strip[1]["result"] in ("D", "L")
    full = analytics.last_matches_strip(rows)
    assert full[2]["known"] is False and full[2]["result"] == "?"
    assert full[2]["heroName"] == "?"


def test_analytics_top_heroes_y_hero_table():
    from data import analytics

    rows = [
        _row(1000, 1, hero_id=1, hero_name="Haze"),
        _row(2000, 0, hero_id=1, hero_name="Haze"),
        _row(3000, 1, hero_id=2, hero_name="Abrams", net_worth=40000),
    ]
    names = {1: "Haze", 2: "Abrams"}
    top = analytics.top_heroes(rows, names, limit=1)
    assert len(top) == 1 and top[0]["name"] == "Haze"
    assert top[0]["games"] == 2 and top[0]["losses"] == 1
    assert "art" in top[0] and "accent" in top[0]
    table = analytics.hero_table(rows, names)
    assert len(table) == 2
    assert all(k in table[0] for k in ("kText", "dText", "aText", "soulsText", "form", "icon"))


def test_analytics_win_probability_y_picks():
    from data import analytics

    assert analytics.win_probability([]) == 0.5
    rows = [_row(1000, 1), _row(2000, 1), _row(3000, 0), _row(4000, None)]
    assert analytics.win_probability(rows, window=5) == pytest.approx(2 / 3, abs=0.001)
    names = {1: "Haze"}
    picks = analytics.hero_picks([_row(1000, 1), _row(2000, 1)], names, limit=3)
    assert len(picks) == 1 and picks[0]["hero"] == "Haze"
    assert analytics.hero_picks([_row(1000, 1)], names) == []


def test_analytics_achievements_y_best_streak():
    from data import analytics

    rows = [_row(1000 + i * 60, 1) for i in range(10)]
    unlocked = {a["id"] for a in analytics.achievements(rows, {1: "Haze"})}
    assert {"first_match", "first_win", "ten_matches", "streak_3", "high_wr"} <= unlocked
    empty = analytics.achievements([], {})
    assert empty == []
    seq = [_row(1000 + i * 60, w) for i, w in enumerate([1, 1, 0, 1, 1, 1, 0, 1])]
    assert analytics.best_streak(seq) == {"win": 3, "loss": 1}
    assert analytics.best_streak([{"won": None}]) == {"win": 0, "loss": 0}


def test_analytics_metas_semanales():
    from data import analytics

    now = datetime(2026, 1, 7, 12, 0).timestamp()
    rows = [_row(now - 2 * 86400, 1), _row(now - 86400, 1)]
    progress = analytics.weekly_goal_progress(rows, games_goal=2, wins_goal=2, now=now)
    assert progress["games"] == 2 and progress["wins"] == 2
    assert progress["gamesPct"] == 1.0 and progress["winsDone"] is True
    assert progress["done"] is True and progress["enabled"] is True
    disabled = analytics.weekly_goal_progress([], games_goal=0, wins_goal=0, now=now)
    assert disabled["enabled"] is False and disabled["done"] is False
    assert disabled["gamesPct"] == 0.0


def test_analytics_informe_semanal_y_vacio():
    from data import analytics

    now = datetime(2026, 1, 7, 12, 0).timestamp()
    current = [_row(now - 2 * 86400 + i * 60, 1) for i in range(3)]
    previous = [_row(now - 9 * 86400 + i * 60, 0) for i in range(3)]
    report = analytics.weekly_report(current + previous, {1: "Haze"}, now=now)
    assert report["hasData"] is True and report["games"] == 3
    assert report["trend"] == "up" and report["deltaText"].startswith("+")
    assert report["bestHero"]["name"] == "Haze"
    assert report["lines"]
    empty = analytics.weekly_report([], {}, now=now)
    assert empty["hasData"] is False and empty["games"] == 0
    assert empty["trend"] == "flat" and len(empty["lines"]) == 1


def test_analytics_coach_insights_casos():
    from data import analytics

    assert analytics.coach_insights([], {}) == []
    assert analytics.coach_insights([_row(1000, 1), _row(2000, 1)], {}, limit=4) == []
    good = [_row(1000 + i * 60, 1, hero_id=1, hero_name="Haze") for i in range(5)]
    ids = [c["id"] for c in analytics.coach_insights(good, {1: "Haze"})]
    assert "best-hero" in ids
    bad = [_row(1000 + i * 60, 0, hero_id=2, hero_name="Abrams") for i in range(5)]
    ids = [c["id"] for c in analytics.coach_insights(bad, {2: "Abrams"})]
    assert "weak-hero" in ids


def test_analytics_item_stats_agrupa_y_filtra():
    from data import analytics

    rows = [
        {"item_id": 1, "name": "Item A", "slot": "weapon", "cost": 500, "won": 1},
        {"item_id": 1, "name": "Item A", "won": 0},
        {"item_id": 2, "name": "Item B", "won": None},
        {"item_id": "x"},
    ]
    stats = analytics.item_stats(rows, min_games=1)
    by_id = {s["itemId"]: s for s in stats}
    assert by_id[1]["games"] == 2 and by_id[1]["wins"] == 1
    assert by_id[1]["winRate"] == 0.5
    assert 2 not in by_id
    assert analytics.item_stats(rows, min_games=5) == []
    assert analytics.item_stats(rows, min_games=1, limit=1)[0]["itemId"] == 1


# ---------------------------------------------------------------- game
def test_game_hero_key_y_alias():
    from data import game

    assert game.hero_key("Mo & Krill") == "mo-krill"
    assert game.hero_key("The Doorman") == "doorman"
    assert game.hero_key(None) == "?"
    assert game.hero_key("  Haze  ") == "haze"


def test_game_queue_label_variantes():
    from data import game

    assert game.queue_label(4, 4) in ("Pelea callejera", "Street Brawl")
    assert game.queue_label(1, 4) in ("Clasificatoria", "Ranked")
    assert game.queue_label(1, 1) in ("Estándar", "Standard")
    assert game.queue_label(9, 9) == "9 · 9"
    assert game.queue_label(None, None) in ("Modo no disponible", "Mode unavailable")


def test_game_match_mode_kind_variantes():
    from data import game

    assert game.match_mode_kind(4, 4) == "brawl"
    assert game.match_mode_kind("street_brawl", 1) == "brawl"
    assert game.match_mode_kind(1, 4) == "ranked"
    assert game.match_mode_kind(1, 1) == "normal"
    assert game.match_mode_kind("normal", "unranked") == "normal"
    assert game.match_mode_kind(9, 9) == "other"


def test_game_equipos_y_mode_key():
    from data import game

    assert game.team_title(0) == "Hidden King"
    assert game.team_title(1) == "Archmother"
    assert game.team_title("x") == "Hidden King"
    assert game.team_key(0) == "hidden-king" and game.team_key(2) == "archmother"
    assert game.mode_key(1, 4) == "1:4"
    assert game.mode_key(None, None) == "None:None"


def test_game_hero_visual_y_wiki_art():
    from data import game

    visual = game.hero_visual("Haze")
    assert visual["key"] == "haze"
    assert visual["accent"].startswith("#")
    unknown = game.hero_visual("Héroe Inexistente XYZ")
    assert unknown["key"] == "héroe-inexistente-xyz"
    assert unknown["accent"] == game.DEFAULT_ACCENT
    assert unknown["art"] == ""
    assert game.wiki_art("nope", "haze") == ""
    assert game.wiki_art("icon", "") == ""


# ---------------------------------------------------------------- copias
def test_backup_human_size_unidades():
    from services import backup_service

    assert backup_service.human_size(0) == "0 B"
    assert backup_service.human_size(1023) == "1023 B"
    assert backup_service.human_size(1024) == "1.0 KB"
    assert backup_service.human_size(1024 * 1024) == "1.0 MB"
    assert backup_service.human_size(1024 ** 3) == "1.0 GB"
    assert backup_service.human_size(1024 ** 4) == "1024.0 GB"


def test_backup_validate_db_casos(tmp_path):
    from services import backup_service

    assert backup_service.validate_db(tmp_path / "missing.db") is False
    empty = tmp_path / "empty.db"
    empty.write_bytes(b"")
    assert backup_service.validate_db(empty) is False
    junk = tmp_path / "junk.db"
    junk.write_text("no es sqlite", encoding="utf-8")
    assert backup_service.validate_db(junk) is False
    other = tmp_path / "other.db"
    conn = sqlite3.connect(other)
    conn.execute("CREATE TABLE cosas (id INTEGER)")
    conn.commit()
    conn.close()
    assert backup_service.validate_db(other) is False
    good = tmp_path / "good.db"
    conn = sqlite3.connect(good)
    conn.execute("CREATE TABLE matches (id INTEGER)")
    conn.commit()
    conn.close()
    assert backup_service.validate_db(good) is True


def test_backup_crear_listar_y_borrar(tmp_path):
    from services import backup_service

    db = tmp_path / "deadlock.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE matches (id INTEGER)")
    conn.execute("INSERT INTO matches VALUES (1)")
    conn.commit()
    conn.close()
    folder = tmp_path / "backups"
    created = backup_service.create_backup(db, folder)
    assert Path(created["path"]).is_file()
    assert created["name"].startswith(backup_service.BACKUP_PREFIX)
    assert created["size"] > 0 and created["sizeText"].endswith("B")
    listed = backup_service.list_backups(folder)
    assert len(listed) == 1 and listed[0]["name"] == created["name"]
    assert backup_service.delete_backup(created["path"], folder) is True
    assert backup_service.list_backups(folder) == []
    assert backup_service.delete_backup(created["path"], folder) is False


def test_backup_crear_errores(tmp_path):
    from services import backup_service

    with pytest.raises(ValueError):
        backup_service.create_backup(tmp_path / "missing.db", tmp_path)
    invalid = tmp_path / "bad.db"
    invalid.write_text("x", encoding="utf-8")
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        backup_service.create_backup(invalid, tmp_path / "b")


def test_backup_poda_y_borrado_fuera_de_carpeta(tmp_path):
    from services import backup_service

    db = tmp_path / "deadlock.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE matches (id INTEGER)")
    conn.commit()
    conn.close()
    folder = tmp_path / "backups"
    for _ in range(4):
        backup_service.create_backup(db, folder)
    assert backup_service.prune_backups(folder, keep=2) == 2
    assert len(backup_service.list_backups(folder)) == 2
    outside = tmp_path / "outside.db"
    outside.write_bytes(b"x")
    assert backup_service.delete_backup(outside, folder) is False
    assert backup_service.prune_backups(folder, keep=0) == 2
    assert backup_service.list_backups(folder) == []


def test_backup_restaurar_crea_copia_previa(tmp_path):
    from services import backup_service

    db = tmp_path / "deadlock.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE matches (id INTEGER)")
    conn.execute("INSERT INTO matches VALUES (1)")
    conn.commit()
    conn.close()
    folder = tmp_path / "backups"
    backup = backup_service.create_backup(db, folder)
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO matches VALUES (2)")
    conn.commit()
    conn.close()
    result = backup_service.restore_backup(db, backup["path"], folder)
    assert result["matches"] == 1
    assert Path(result["safetyBackup"]).is_file()
    assert result["restoredFrom"] == backup["name"]
    with pytest.raises(ValueError):
        backup_service.restore_backup(db, tmp_path / "nope.db", folder)


# ---------------------------------------------------------------- import/export
def test_importer_int_y_match_row():
    from services import importer

    assert importer._int("42") == 42
    assert importer._int("42.7") == 42
    assert importer._int("") is None and importer._int("abc", 5) == 5
    assert importer._match_row({}, ACCOUNT, {}) is None
    assert importer._match_row({"match_id": 0}, ACCOUNT, {}) is None
    assert importer._match_row("x", ACCOUNT, {}) is None
    row = importer._match_row({
        "match_id": 7, "hero": "Haze", "won": 1, "player_team": 0,
        "kills": "5", "deaths": 2, "assists": 3, "net_worth": 12000,
    }, ACCOUNT, {"haze": 1})
    assert row["hero_id"] == 1 and row["won"] == 1
    assert row["match_result"] == 0 and row["account_id"] == ACCOUNT
    result_row = importer._match_row({"match_id": 8, "result": "derrota", "player_team": 1}, ACCOUNT, {})
    assert result_row["won"] == 0 and result_row["match_result"] == 0
    text_won = importer._match_row({"match_id": 9, "won": "sí"}, ACCOUNT, {})
    assert text_won["won"] == 1


def test_importer_json_lista_y_duplicados(tmp_path):
    from services import importer

    db = _seed_db(tmp_path / "d.db")
    payload = [
        {"match_id": 101, "hero": "Haze", "won": 1, "start_time": 1000,
         "kills": 3, "deaths": 1, "assists": 4, "net_worth": 10000, "duration_s": 600},
        {"match_id": 102, "hero_id": 2, "won": 0, "start_time": 2000},
        {"match_id": -1},
        "basura",
    ]
    source = tmp_path / "m.json"
    source.write_text(json.dumps(payload), encoding="utf-8")
    result = importer.import_json(db, source, ACCOUNT)
    assert result["count"] == 2 and result["skipped"] == 2 and result["new"] == 2
    again = importer.import_json(db, source, ACCOUNT)
    assert again["count"] == 2 and again["new"] == 0
    conn = dt.connect(str(db))
    assert dt.count_matches(conn, ACCOUNT) == 2
    conn.close()


def test_importer_json_envuelto_y_errores(tmp_path):
    from services import importer

    db = _seed_db(tmp_path / "d.db")
    wrapped = {"account_id": ACCOUNT, "matches": [{"match_id": 201, "hero_id": 1, "won": 1}]}
    source = tmp_path / "wrapped.json"
    source.write_text(json.dumps(wrapped), encoding="utf-8")
    result = importer.import_json(db, source)
    assert result["count"] == 1 and result["account_id"] == ACCOUNT
    bad = tmp_path / "bad.json"
    bad.write_text("no json", encoding="utf-8")
    with pytest.raises(ValueError):
        importer.import_json(db, bad, ACCOUNT)
    other = tmp_path / "other.json"
    other.write_text(json.dumps({"foo": 1}), encoding="utf-8")
    with pytest.raises(ValueError):
        importer.import_json(db, other, ACCOUNT)
    missing = tmp_path / "missing.json"
    with pytest.raises(ValueError):
        importer.import_json(db, missing, ACCOUNT)


def test_importer_csv_completo_y_heroe_nuevo(tmp_path):
    from services import importer

    db = _seed_db(tmp_path / "d.db")
    csv_path = tmp_path / "m.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Match ID", "Héroe", "Resultado", "Kills", "Muertes", "Asistencias",
                         "Souls", "Duración (s)", "Fecha", "Modo", "Abandonó"])
        writer.writerow([301, "Haze", "Victoria", 7, 2, 5, 21000, 1500, "2026-01-05 18:30", "Ranked", "no"])
        writer.writerow([302, "Nuevo Héroe", "Derrota", 1, 6, 0, 8000, 900, "05/01/2026 19:00", "Brawl", "sí"])
        writer.writerow(["x", "Haze", "Victoria", 1, 1, 1, 1000, 100, "", "", ""])
    result = importer.import_csv(db, csv_path, ACCOUNT)
    assert result["count"] == 2 and result["skipped"] == 1 and result["new"] == 2
    conn = dt.connect(str(db))
    names = dt.hero_names(conn)
    assert "Nuevo Héroe" in names.values()
    rows = dt.load_matches(conn, ACCOUNT)
    assert len(rows) == 2
    by_id = {r["match_id"]: r for r in rows}
    assert by_id[301]["start_time"] > 0 and by_id[302]["abandoned_time_s"] == 1
    conn.close()


def test_importer_csv_vacio_y_sin_jugador(tmp_path):
    from services import importer

    db = _seed_db(tmp_path / "d.db")
    empty = tmp_path / "empty.csv"
    empty.write_text("Match ID,Héroe\n", encoding="utf-8")
    result = importer.import_csv(db, empty, ACCOUNT)
    assert result["count"] == 0 and result["new"] == 0
    no_player_db = dt.connect(str(tmp_path / "no_player.db"))
    dt.save_heroes(no_player_db, {1: "Haze"})
    no_player_db.close()
    data = tmp_path / "data.json"
    data.write_text(json.dumps([{"match_id": 1, "hero_id": 1, "won": 1}]), encoding="utf-8")
    with pytest.raises(ValueError):
        importer.import_json(str(tmp_path / "no_player.db"), data)
    with pytest.raises(ValueError):
        importer.import_csv(db, tmp_path / "missing.csv", ACCOUNT)


def test_export_service_csv_json_y_summary(tmp_path):
    from services import export_service

    db = tmp_path / "deadlock.db"
    build_db(db, count=3)
    csv_res = export_service.export_csv(str(db), ACCOUNT, tmp_path / "out")
    assert csv_res["count"] == 3 and Path(csv_res["path"]).is_file()
    json_res = export_service.export_json(str(db), ACCOUNT, tmp_path / "out")
    payload = json.loads(Path(json_res["path"]).read_text(encoding="utf-8"))
    assert json_res["count"] == 3 and payload["account_id"] == ACCOUNT
    assert len(payload["matches"]) == 3
    first = payload["matches"][0]
    assert {"match_id", "hero", "result", "kda", "raw"} <= set(first)
    assert export_service.match_summary({}) == ""
    text = export_service.match_summary({
        "resultText": "Victoria", "heroName": "Haze", "modeLabel": "Ranked",
        "dateText": "01/01/2026", "durationText": "40:00", "kills": 8, "deaths": 2,
        "assists": 5, "kdaText": "6.50", "netWorthText": "30.000",
        "teams": [{"title": "Hidden King", "kills": 20}, {"title": "Archmother", "kills": 12}],
    })
    assert "Haze" in text and "Hidden King 20 vs Archmother 12" in text
    assert text.endswith("Deadlock Tracker")


# ---------------------------------------------------------------- temas
def test_theme_default_y_validacion_minima():
    from services import custom_theme

    default = custom_theme.default_theme()
    assert default["id"] == "custom"
    assert set(custom_theme.COLOR_KEYS) <= set(default["colors"])
    validated = custom_theme.validate_theme(default)
    assert validated["colors"] == default["colors"]
    plain = custom_theme.validate_theme({"name": "  Mi   Tema  ", **default["colors"]})
    assert plain["name"] == "Mi Tema"
    with pytest.raises(ValueError):
        custom_theme.validate_theme(None)
    with pytest.raises(ValueError):
        custom_theme.validate_theme({})
    with pytest.raises(ValueError):
        custom_theme.validate_theme({"colors": {}})


def test_theme_colores_invalidos_y_hex8():
    from services import custom_theme

    colors = dict(custom_theme.DEFAULT_COLORS)
    colors["accent"] = "#6FBFA0CC"
    assert custom_theme.validate_theme(colors)["colors"]["accent"] == "#6FBFA0CC"
    colors["accent"] = "red"
    with pytest.raises(ValueError):
        custom_theme.validate_theme(colors)
    colors = dict(custom_theme.DEFAULT_COLORS)
    del colors["panel"]
    with pytest.raises(ValueError):
        custom_theme.validate_theme({"colors": colors})
    long_name = custom_theme.validate_theme({"name": "x" * 80, **custom_theme.DEFAULT_COLORS})
    assert len(long_name["name"]) == 32


def test_theme_guardar_exportar_importar(tmp_path):
    from services import custom_theme

    path = tmp_path / "custom.json"
    saved = custom_theme.save_custom_theme(custom_theme.default_theme(), path)
    assert saved["id"] == "custom"
    loaded = custom_theme.load_custom_theme(path)
    assert loaded["colors"] == saved["colors"]
    exported = custom_theme.export_theme(saved, tmp_path / "export" / "tema.json")
    assert Path(exported).is_file()
    imported = custom_theme.import_theme(exported)
    assert imported == saved
    default_export = custom_theme.export_theme(None, tmp_path / "default.json")
    assert custom_theme.import_theme(default_export)["name"] == "Custom"
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert custom_theme.load_custom_theme(broken) == {}
    assert custom_theme.load_custom_theme(tmp_path / "missing.json") == {}
    with pytest.raises(ValueError):
        custom_theme.import_theme(broken)
    with pytest.raises(ValueError):
        custom_theme.import_theme(tmp_path / "missing.json")


# ---------------------------------------------------------------- tarjetas y perfil
def test_share_card_match_y_sesion():
    from services import share_card

    card = share_card.card_from_match({
        "won": True, "heroName": "Haze", "resultText": "Victoria", "modeLabel": "Ranked",
        "dateText": "01/01/2026", "kills": 8, "deaths": 2, "assists": 5,
        "kdaText": "6.50", "netWorthText": "30.000", "durationText": "40:00",
    })
    assert card["accent"] == "#67BE97" and card["title"] == "Haze"
    assert len(card["stats"]) == 4
    assert "K / D / A" == card["stats"][0]["label"]
    loss = share_card.card_from_match({"won": False})
    assert loss["accent"] == "#B8483D" and loss["title"] == "Deadlock"
    empty = share_card.card_from_match(None)
    assert empty["title"] == "Deadlock"
    session = share_card.card_from_session({
        "matches": 12, "winRateText": "58.3%", "kdaText": "4.20",
        "topHeroes": [{"name": "Haze"}], "lastMatchText": "hoy",
    }, "Kevin")
    assert session["title"] == "Kevin" and session["accent"] == "#6FBFA0"
    assert session["stats"][0]["value"] == "12"
    assert session["stats"][3]["value"] == "Haze"
    fallback = share_card.card_from_session({})
    assert fallback["title"] == "Deadlock Tracker"
    assert fallback["stats"][3]["value"] == "—"


def test_public_profile_html_escapa_y_muestra_datos():
    from services import public_profile

    html = public_profile.profile_html({
        "player": {"name": "<script>alert(1)</script>", "handle": "#42"},
        "summary": {"matches": 7, "winRateText": "57.1%", "kdaText": "3.50", "soulsMinText": "650"},
        "heroes": [{"name": "Haze", "games": 4, "winRateText": "75.0%", "kdaText": "5.00"}],
        "recent": [{"dateText": "01/01/2026", "heroName": "Haze", "won": 1,
                    "resultText": "Victoria", "kills": 8, "deaths": 2, "assists": 5}],
        "rank": {"name": "Arcanist"},
        "generatedAt": "01/01/2026 12:00",
    })
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<script>alert(1)</script>" not in html
    assert "Haze" in html and "Arcanist" in html and "57.1%" in html
    assert "01/01/2026 12:00" in html
    minimal = public_profile.profile_html({})
    assert "<!doctype html>" in minimal and "Deadlock Tracker" in minimal
    assert public_profile._e(None) == ""


def test_public_profile_exporta_archivo(tmp_path):
    from services import public_profile

    db = tmp_path / "deadlock.db"
    build_db(db, count=4)
    result = public_profile.export_profile(str(db), ACCOUNT, "Kevin", tmp_path / "out")
    path = Path(result["path"])
    assert path.is_file() and result["matches"] == 4
    content = path.read_text(encoding="utf-8")
    assert "Kevin" in content and f"#{ACCOUNT}" in content
    assert content.count("<tr>") >= 1


# ---------------------------------------------------------------- utilidades
def test_i18n_cambia_idioma_y_vuelve():
    from services import i18n

    previous = i18n.language()
    try:
        assert i18n.set_language("es") == "es"
        assert i18n.tr("hola", "hello") == "hola"
        assert i18n.set_language("es-MX") == "es"
        assert i18n.set_language("fr") == "en"
        assert i18n.tr("hola", "hello") == "hello"
        assert i18n.set_language(None) == "en"
    finally:
        i18n.set_language(previous)


def test_roster_equipos_y_nombres():
    from data import roster

    assert roster.team_no("team0") == 0
    assert roster.team_no("Team1") == 1
    assert roster.team_no(0) == 0 and roster.team_no(2) == 1
    assert roster.team_no("?") == 1
    assert roster.team_color(0) == "#E7A04A"
    assert roster.team_color(1) == "#4E90DB"
    assert roster.player_name({"name": "  Kevin "}, 1) == "Kevin"
    assert roster.player_name({"personaname": "Gaben"}, 1) == "Gaben"
    assert roster.player_name({}, 42) == "#42"
    assert roster.player_name({}, 0) in ("Jugador privado", "Private player")


def test_roster_decorate_roster_ordena_y_decora():
    from data import roster

    rows = [
        {"account_id": 2, "hero_id": 1, "team": "team1", "kills": 1, "deaths": 2,
         "assists": 3, "net_worth": 10000},
        {"account_id": 1, "hero_id": 2, "team": "team0", "kills": 5, "deaths": 1,
         "assists": 5, "net_worth": 20000},
        {"account_id": 3, "hero_id": None, "team": 0, "net_worth": 5000},
    ]
    profiles = {1: {"name": "Yo", "avatar_url": "https://example.test/a.png"}}
    decorated = roster.decorate_roster(rows, profiles, {1: "Haze", 2: "Abrams"}, me=1)
    assert [p["accountId"] for p in decorated] == [1, 3, 2]
    me = decorated[0]
    assert me["isMe"] is True and me["teamTitle"] == "Hidden King"
    assert me["kdaText"] == "10.00" and me["soulsText"] == "20.000"
    assert decorated[1]["heroName"] == "?" and decorated[1]["heroId"] == -1
    assert decorated[2]["teamColor"] == "#4E90DB" and decorated[2]["isMe"] is False
    assert me["avatar"] == "https://example.test/a.png"


def test_database_normalize_tags_limites():
    from data import database

    assert database.normalize_tags("Ranked, ranked ,, Mid!") == ["ranked", "mid"]
    assert database.normalize_tags(["a", "A", "b"]) == ["a", "b"]
    assert database.normalize_tags(None) == []
    assert database.normalize_tags(123) == []
    many = database.normalize_tags([f"tag{i}" for i in range(20)])
    assert len(many) == 8
    long_tag = database.normalize_tags(["x" * 50])[0]
    assert len(long_tag) == 24


def test_database_match_filter_normaliza_y_roundtrip():
    from data import database

    f = database.MatchFilter(hero_id=None, result="raro", mode=(1, 4), days=7,
                             search="  haze  ", sort="nope", tag="Mid!, Lane")
    n = f.normalized()
    assert n.result == "all" and n.sort == "date_desc"
    assert n.search == "haze" and n.tag == "mid lane"
    restored = database.MatchFilter.from_dict(n.to_dict())
    assert restored == n
    assert database.MatchFilter.from_dict({"mode": ["x"], "hero_id": "y", "days": "3"}).mode is None
    assert database.MatchFilter.from_dict({"mode": [1, 4]}).mode == (1, 4)
    assert database.MatchFilter.from_dict(None).result == "all"


def test_database_notas_y_etiquetas(tmp_path):
    from data import database

    db = _seed_db(tmp_path / "d.db")
    conn = database.connect(str(db))
    assert database.get_match_note(conn, ACCOUNT, 1) == {"note": "", "tags": []}
    saved = database.save_match_note(conn, ACCOUNT, 1, "  buena partida  ", "Ranked, mid, ranked")
    assert saved["note"] == "buena partida"
    assert saved["tags"] == ["ranked", "mid"]
    assert database.get_match_note(conn, ACCOUNT, 1) == saved
    database.save_match_note(conn, ACCOUNT, 2, "", ["mid"])
    database.save_match_note(conn, ACCOUNT, 2, "", ["mid"])
    tags = dict(database.match_tags(conn, ACCOUNT))
    assert tags["ranked"] == 1 and tags["mid"] == 2
    mapping = database.match_notes_map(conn, ACCOUNT)
    assert mapping[1] == ["ranked", "mid"]
    deleted = database.save_match_note(conn, ACCOUNT, 1, "", [])
    assert deleted == {"note": "", "tags": []}
    assert database.match_notes_map(conn, ACCOUNT) == {2: ["mid"]}
    conn.close()


def test_settings_tipos_y_persistencia(tmp_path):
    from services import settings

    assert settings._as_bool(True, False) is True
    assert settings._as_bool("yes", False) is True
    assert settings._as_bool("0", True) is False
    assert settings._as_bool(None, True) is True
    assert settings._as_int("12", 0) == 12
    assert settings._as_int("x", 7) == 7
    path = tmp_path / "settings.ini"
    store = settings.AppSettings(path)
    store.set("flag", True)
    store.set("count", 5)
    store.set("text", "hola")
    store.sync()
    reloaded = settings.AppSettings(path)
    assert reloaded.get_bool("flag") is True
    assert reloaded.get_int("count") == 5
    assert reloaded.get_str("text") == "hola"
    assert reloaded.get_int("missing", 9) == 9
    assert reloaded.get_str("missing", "def") == "def"


def test_cache_human_size():
    from services import cache

    assert cache.human_size(0) in ("0 B", "0.0 B")
    text = cache.human_size(2048)
    assert "KB" in text or "MB" in text
    assert cache.human_size(1024 ** 3).endswith("GB")


def test_deadlock_tracker_formato_y_rachas():
    assert dt.fmt(None, ".2f") == "-"
    assert dt.fmt(3.14159, ".2f") == "3.14"
    assert dt.fmt_pct(None) == "-"
    assert dt.fmt_pct(0.5) == "50.0%"
    assert dt.fmt_dur(0) == "0:00"
    assert dt.fmt_dur(65) == "1:05"
    assert ":" in dt.fmt_ts(0)
    assert dt.fmt_ts(1_700_000_000).count("-") == 2
    assert dt.streak([]) == (None, 0)
    rows = [_row(1000, 1), _row(2000, 1), _row(3000, 0)]
    summary = dt.summarize(rows)
    assert summary["matches"] == 3 and summary["wins"] == 2
    assert summary["streak"][0] in ("W", "L")
    heroes = dt.by_hero(rows, {1: "Haze"})
    assert heroes[0]["hero"] == "Haze" and len(heroes) == 1


def test_traducciones_completas_y_assets_nuevos():
    import xml.etree.ElementTree as ET
    from services.paths import ASSETS_DIR, QML_DIR

    ts = QML_DIR.parents[1] / "translations" / "deadlock_en.ts"
    if not ts.is_file():
        ts = Path("ui/translations/deadlock_en.ts")
    assert ts.is_file()
    root = ET.parse(ts).getroot()
    unfinished = []
    total = 0
    for msg in root.iter("message"):
        translation = msg.find("translation")
        if translation is None:
            continue
        total += 1
        if translation.get("type") == "unfinished" or not (translation.text or "").strip():
            unfinished.append(msg.findtext("source"))
    assert total >= 400
    assert unfinished == []
    icons = sorted((ASSETS_DIR / "icons").glob("*.svg"))
    assert len(icons) >= 62
    names = {p.stem for p in icons}
    for name in ("trophy", "medal", "tag", "database", "gauge", "sun", "arrow-up", "arrow-down", "layers"):
        assert name in names


def test_qml_componentes_nuevos_sin_marcadores_rotos():
    from services.paths import QML_DIR

    components = QML_DIR / "components"
    ring = (components / "DLScoreRing.qml").read_text(encoding="utf-8")
    assert "Repeater" in ring and "value" in ring
    growth = (components / "DLGrowthRow.qml").read_text(encoding="utf-8")
    assert "DLIcon" in growth and "DLScoreRing" in growth
    extra = (components / "DLTrendsExtraRow.qml").read_text(encoding="utf-8")
    assert "DLIcon" in extra and "modes" in extra and "hours" in extra and "tags" in extra
    for screen_name in ("HistoryScreen.qml", "DetailScreen.qml"):
        screen = (QML_DIR / "screens" / screen_name).read_text(encoding="utf-8")
        assert "DLScoreRing" in screen
    settings = (QML_DIR / "screens" / "SettingsScreen.qml").read_text(encoding="utf-8")
    assert 'icon: "database"' in settings and 'icon: "restore"' in settings and 'icon: "trash"' in settings
