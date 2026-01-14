"""Tests del dashboard (requieren streamlit). Correr con: python -m pytest -q"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

import dashboard as dbd  # noqa: E402
import deadlock_tracker as dt  # noqa: E402
from test_deadlock_tracker import ACC, HEROES, HISTORY, entry, fake_fetch  # noqa: E402

UTC = timezone.utc
NAMES = {1: "Haze", 2: "Abrams"}
APP = str(Path(__file__).with_name("dashboard.py"))


def ts(day, hour):
    return int(datetime(2026, 1, day, hour, tzinfo=UTC).timestamp())


def rows_from(spec):
    """spec: (match_id, equipo_gana?, k, d, a, hero, día, hora) -> filas como las guarda la DB."""
    return [
        dt.parse_entry(ACC, entry(mid, 0, 0 if win else 1, k, d, a, hero=h, start=ts(day, hour)))
        for mid, win, k, d, a, h, day, hour in spec
    ]


# 4 victorias de Haze, 2 derrotas de Abrams; días 1-3
SIX = rows_from([
    (1, True, 10, 2, 5, 1, 1, 20),
    (2, False, 2, 8, 3, 2, 1, 21),
    (3, True, 6, 4, 12, 1, 2, 20),
    (4, True, 8, 2, 10, 1, 2, 22),
    (5, False, 1, 9, 2, 2, 3, 9),
    (6, True, 7, 3, 9, 1, 3, 20),
])


# ------------------------------------------------------------- datos puros
def test_to_frame_orders_oldest_first_and_uses_naive_local_time():
    df = dbd.to_frame(list(reversed(SIX)), NAMES, tz=UTC)
    assert list(df["match_id"]) == [1, 2, 3, 4, 5, 6]
    assert df["when"].dt.tz is None
    assert df.loc[0, "when"] == pd.Timestamp("2026-01-01 20:00")
    assert list(df["hero"][:2]) == ["Haze", "Abrams"]


def test_to_frame_converts_to_requested_timezone():
    buenos_aires = timezone(timedelta(hours=-3))
    df = dbd.to_frame(SIX, NAMES, tz=buenos_aires)
    assert df.loc[0, "when"] == pd.Timestamp("2026-01-01 17:00")


def test_to_frame_tolerates_sparse_rows():
    sparse = dt.parse_entry(ACC, {"match_id": 7})  # la API puede mandar todo null
    df = dbd.to_frame([sparse], NAMES, tz=UTC)
    assert df.loc[0, "hero"] == "?" and pd.isna(df.loc[0, "when"])
    assert df.loc[0, "kills"] == 0


def test_trend_rolling_values():
    rows = rows_from([  # W L L W W W
        (1, True, 4, 2, 2, 1, 1, 10), (2, False, 2, 4, 0, 1, 1, 11), (3, False, 0, 2, 2, 1, 1, 12),
        (4, True, 6, 2, 4, 1, 1, 13), (5, True, 3, 3, 3, 1, 1, 14), (6, True, 5, 1, 5, 1, 1, 15),
    ])
    tr = dbd.trend(dbd.to_frame(rows, NAMES, tz=UTC), window=3)
    assert list(tr["n"]) == [1, 2, 3, 4, 5, 6]
    assert tr["wr"].isna().tolist() == [True, True, False, False, False, False]
    assert tr["wr"].iloc[2:].tolist() == pytest.approx([100 / 3, 100 / 3, 200 / 3, 100])
    assert tr["kda"].iloc[2:].tolist() == pytest.approx([10 / 8, 14 / 8, 18 / 7, 26 / 6])


def test_daily_results():
    d = dbd.daily_results(dbd.to_frame(SIX, NAMES, tz=UTC))
    assert d["day"].tolist() == [pd.Timestamp(f"2026-01-0{i}") for i in (1, 2, 3)]
    assert d["Victorias"].tolist() == [1, 2, 1]
    assert d["Derrotas"].tolist() == [1, 0, 1]


def test_hourly_winrate():
    h = dbd.hourly_winrate(dbd.to_frame(SIX, NAMES, tz=UTC))
    assert len(h) == 24 and h["games"].sum() == 6
    by_hour = h.set_index("hour")
    assert (by_hour.loc[20, "wr"], by_hour.loc[20, "games"]) == (100.0, 3)
    assert (by_hour.loc[21, "wr"], by_hour.loc[9, "wr"]) == (0.0, 0.0)
    assert pd.isna(by_hour.loc[3, "wr"]) and by_hour.loc[3, "games"] == 0


def test_hero_frame_and_min_games():
    hf = dbd.hero_frame(SIX, NAMES)
    assert hf[["hero", "games", "wins", "losses"]].values.tolist() == [["Haze", 4, 4, 0], ["Abrams", 2, 0, 2]]
    assert hf.loc[0, "wr"] == 100.0 and hf.loc[1, "wr"] == 0.0
    assert hf.loc[0, "kda"] == pytest.approx((31 + 36) / 11)
    assert dbd.hero_frame(SIX, NAMES, min_games=3)["hero"].tolist() == ["Haze"]
    assert dbd.hero_frame([], NAMES).empty


def test_matches_table_newest_first_and_missing_values():
    sparse = dt.parse_entry(ACC, {"match_id": 99, "start_time": ts(4, 12)})
    df = dbd.to_frame(SIX + [sparse], NAMES, tz=UTC)
    t = dbd.matches_table(df)
    assert t.loc[0, "Fecha"] == "2026-01-04 12:00" and t.loc[0, "Res"] == "?"
    assert t.loc[0, "Duración"] == "-"
    assert t.loc[1, "K/D/A"] == "7/3/9" and t.loc[1, "Res"] == "W" and t.loc[1, "Duración"] == "30:00"


def test_charts_produce_valid_vega_lite_specs():
    df = dbd.to_frame(SIX, NAMES, tz=UTC)
    tr = dbd.trend(df, 3)
    charts = [
        dbd.line_chart(tr, "wr", "Win rate %", ".1f", rule=50),
        dbd.line_chart(tr, "kda", "KDA", ".2f"),
        dbd.daily_chart(dbd.daily_results(df)),
        dbd.hourly_chart(dbd.hourly_winrate(df)),
    ]
    for chart in charts:
        assert chart.to_dict()  # valida contra el esquema de Vega-Lite


# --------------------------------------------------------- app de punta a punta
@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = str(tmp_path / "app.db")
    monkeypatch.setenv("DEADLOCK_DB", path)
    return path


def seed(path, history):
    conn = dt.connect(path)
    dt.sync_player(conn, ACC, fake_fetch(history))
    conn.close()


def run_app():
    return AppTest.from_file(APP, default_timeout=60).run()


def player_box(at):
    return next(w for w in at.sidebar.text_input if w.label.startswith("SteamID64"))


def metrics(at):
    return {m.label: m.value for m in at.metric}


def test_app_shows_kpis_for_synced_player(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    assert not at.exception
    assert metrics(at) == {
        "Partidas": "3", "Win rate": "66.7%", "KDA": "2.71", "Racha actual": "1W", "Duración prom.": "30:00",
    }
    assert [t.label for t in at.tabs] == ["Evolución", "Actividad", "Héroes", "Partidas"]
    assert at.tabs[0].info  # con 3 partidas: "Hacen falta al menos 5 partidas"


def test_app_draws_all_charts_with_enough_matches(db_path):
    hist = [entry(200 + i, 0, i % 2, 5, 3, 7, hero=1 + i % 2, start=1_700_000_000 + i * 3600) for i in range(12)]
    seed(db_path, hist)
    at = run_app()
    assert not at.exception
    assert [len(t.get("vega_lite_chart")) for t in at.tabs] == [2, 2, 0, 0]
    assert len(at.tabs[2].dataframe) == 1 and len(at.tabs[3].dataframe) == 1


def test_app_shows_hero_cards_with_win_rate(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    assert not at.exception
    tarjetas = [m.value for m in at.tabs[2].get("markdown") if "tarjetas-heroes" in m.value]
    assert len(tarjetas) == 1 and "Haze" in tarjetas[0] and "de victorias" in tarjetas[0]


def test_app_without_player_asks_for_one(db_path):
    at = run_app()
    assert not at.exception
    assert "SteamID64" in at.info[0].value


def test_app_rejects_unrecognized_player(db_path):
    at = run_app()
    player_box(at).input("gaben").run()
    assert not at.exception and "no reconocido" in at.error[0].value


def test_app_filters_by_hero_and_period(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    at.sidebar.multiselect[0].select("Haze").run()
    assert metrics(at)["Partidas"] == "2"
    at.sidebar.multiselect[0].unselect("Haze").run()
    at.sidebar.selectbox[0].select("Últimos 7 días").run()  # los datos de prueba son viejos
    assert not at.exception and "No hay partidas" in at.info[0].value


def test_app_sync_button_loads_matches(db_path, monkeypatch):
    def api(path, params=None, **_):
        return HISTORY if path.endswith("/match-history") else HEROES

    monkeypatch.setattr(dt, "http_get_json", api)
    at = run_app()
    player_box(at).input(str(ACC)).run()
    assert "No hay partidas" in at.info[0].value
    at.sidebar.button[0].click().run()
    assert not at.exception
    assert "3 nuevas" in at.sidebar.success[0].value
    assert metrics(at)["Partidas"] == "3"


def test_app_sync_error_is_shown_not_raised(db_path, monkeypatch):
    def api(path, params=None, **_):
        raise dt.ApiError("403: el jugador no comparte sus datos")

    monkeypatch.setattr(dt, "http_get_json", api)
    at = run_app()
    player_box(at).input(str(ACC)).run()
    at.sidebar.button[0].click().run()
    assert not at.exception and "403" in at.sidebar.error[0].value


def test_app_switching_database_loads_that_databases_player(db_path, tmp_path):
    other = str(tmp_path / "other.db")
    seed(other, HISTORY)
    at = run_app()  # arranca con una base vacía
    assert "SteamID64" in at.info[0].value
    at.sidebar.text_input[0].input(other).run()  # cambia la base desde la barra lateral
    assert not at.exception and metrics(at)["Partidas"] == "3"
    assert player_box(at).value == str(ACC)
