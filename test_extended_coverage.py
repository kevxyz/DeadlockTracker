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

