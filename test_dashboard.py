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


def test_recent_hero_samples_are_limited_independently():
    rows = [
        {"match_id": match_id, "hero_id": 1 if match_id <= 22 else 2}
        for match_id in range(24, 0, -1)
    ]
    samples = dbd.recent_hero_match_samples(rows, limit=20)
    assert samples[1] == list(range(22, 2, -1))
    assert samples[2] == [24, 23]


def test_common_items_count_once_per_match_and_only_for_player():
    rows = [
        {"match_id": 3, "hero_id": 1},
        {"match_id": 2, "hero_id": 1},
        {"match_id": 1, "hero_id": 2},
    ]
    metadata = [
        {"match_id": 3, "players": [{"account_id": ACC, "items": [{"item_id": 10}, {"item_id": 10}]}]},
        {"match_id": 2, "players": [{"account_id": ACC, "items": [{"item_id": 10}, {"item_id": 20}]}]},
        {"match_id": 1, "players": [{"account_id": ACC + 1, "items": [{"item_id": 20}]}]},
    ]
    catalog = {
        10: {"name": "Sprint Boots", "image_url": None},
        20: {"name": "Mystic Burst", "image_url": None},
    }
    builds = dbd.common_items_by_hero(rows, metadata, catalog, ACC)
    assert builds[1]["sample_games"] == 2 and builds[1]["analyzed_games"] == 2
    assert [(item["name"], item["games"]) for item in builds[1]["items"]] == [
        ("Sprint Boots", 2),
        ("Mystic Burst", 1),
    ]
    assert builds[2]["analyzed_games"] == 0


def test_hero_portrait_uses_strict_win_rate_thresholds():
    visuals = {
        "portrait_url": "default.webp",
        "critical_portrait_url": "critical.webp",
        "gloat_portrait_url": "gloat.webp",
    }
    assert dbd.hero_portrait(visuals, 55) == ("default.webp", True)
    assert dbd.hero_portrait(visuals, 55.1) == ("gloat.webp", True)
    assert dbd.hero_portrait(visuals, 35) == ("default.webp", True)
    assert dbd.hero_portrait(visuals, 34.9) == ("critical.webp", True)
    assert dbd.hero_portrait({}, 50) == (None, False)


@pytest.mark.parametrize(
    ("match", "expected"),
    [
        ({"game_mode": "Normal", "match_mode": "Ranked"}, "Clasificatoria"),
        ({"game_mode": "Normal", "match_mode": "Unranked"}, "Estándar"),
        ({"game_mode": "StreetBrawl", "match_mode": "Unranked"}, "Pelea callejera"),
    ],
)
def test_match_queue_labels(match, expected):
    assert dbd.match_queue_label(match) == expected


@pytest.mark.parametrize(
    ("match", "expected"),
    [
        ({"game_mode": "Normal", "match_mode": "Ranked"}, "Ranked"),
        ({"game_mode": "Normal", "match_mode": "Unranked"}, "Standard"),
        ({"game_mode": "StreetBrawl", "match_mode": "Unranked"}, "Street Brawl"),
    ],
)
def test_match_queue_labels_in_english(match, expected):
    assert dbd.match_queue_label(match, "en") == expected


def test_match_player_analysis_keeps_official_top_three_and_estimates_others():
    players = [
        {"account_id": 1, "team": "Team0", "player_slot": 1, "mvp_rank": 1, "kills": 10, "assists": 4,
         "net_worth": 40_000, "last_hits": 300, "final_stats": {"player_damage": 50_000}},
        {"account_id": 2, "team": "Team1", "player_slot": 2, "mvp_rank": 2, "kills": 8, "assists": 5,
         "net_worth": 35_000, "last_hits": 250, "final_stats": {"player_damage": 40_000}},
        {"account_id": 3, "team": "Team0", "player_slot": 3, "mvp_rank": 3, "kills": 6, "assists": 7,
         "net_worth": 30_000, "last_hits": 200, "final_stats": {"player_damage": 30_000}},
        {"account_id": 4, "team": "Team1", "player_slot": 4, "kills": 5, "assists": 5,
         "net_worth": 25_000, "last_hits": 150, "final_stats": {"player_damage": 20_000}},
        {"account_id": 5, "team": "Team1", "player_slot": 5, "kills": 2, "assists": 4,
         "net_worth": 20_000, "last_hits": 100, "final_stats": {"player_damage": 10_000}},
    ]
    analyzed = dbd.match_player_analysis(players, 4)
    ranks = {player["account_id"]: player["placement"] for player in analyzed}
    sources = {player["account_id"]: player["placement_source"] for player in analyzed}
    assert ranks == {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}
    assert sources == {1: "official", 2: "official", 3: "official", 4: "estimated", 5: "estimated"}
    assert next(player for player in analyzed if player["account_id"] == 4)["is_subject"]


def test_match_player_analysis_preserves_large_steam_account_ids():
    account_id = 76_561_198_012_345_678
    player = dbd.match_player_analysis(
        [{"account_id": account_id, "team": "Team0", "kills": 1}],
        account_id,
    )[0]
    assert player["account_id_value"] == account_id
    assert player["is_subject"]
    assert dbd._player_account_id({"account_id": str(account_id)}) == account_id


def test_match_insights_compare_only_observed_team_stats():
    players = dbd.match_player_analysis(
        [
            {"account_id": 1, "team": "Team0", "kills": 2, "assists": 3, "net_worth": 1_000,
             "last_hits": 100, "final_stats": {"player_damage": 20}},
            {"account_id": ACC, "team": "Team0", "kills": 4, "assists": 5, "net_worth": 900,
             "last_hits": 150, "final_stats": {"player_damage": 30}},
            {"account_id": 3, "team": "Team0", "kills": 1, "assists": 1, "net_worth": 1_200,
             "last_hits": 200, "final_stats": {"player_damage": 40}},
        ],
        ACC,
    )
    subject = next(player for player in players if player["is_subject"])
    insights = dbd.match_player_insights(players, subject, 600)
    assert "Souls bajo la mediana del equipo" in insights
    assert not any(insight.startswith("Last hits/min") for insight in insights)
    assert "Mayor daño del equipo" not in insights


def test_coaching_suggestions_are_cautious_and_team_relative():
    players = dbd.match_player_analysis(
        [
            {"account_id": ACC, "team": "Team0", "deaths": 7, "last_hits": 100,
             "final_stats": {"player_damage": 10_000}},
            {"account_id": ACC + 1, "team": "Team0", "deaths": 2, "last_hits": 200,
             "final_stats": {"player_damage": 40_000}},
            {"account_id": ACC + 2, "team": "Team0", "deaths": 3, "last_hits": 250,
             "final_stats": {"player_damage": 50_000}},
            {"account_id": ACC + 3, "team": "Team0", "deaths": 4, "last_hits": 180,
             "final_stats": {"player_damage": 30_000}},
        ],
        ACC,
    )
    subject = next(player for player in players if player["is_subject"])
    suggestions = dbd.coaching_signals(players, subject, 600, "en")
    assert len(suggestions) == 3
    assert "Your deaths" in suggestions[0]
    assert "last hits/min" in suggestions[1]
    assert "hero damage" in suggestions[2]
    assert dbd.coaching_signals(players[:2], subject, 600) == [
        dbd.tx("es", "coach_no_signals")
    ]


def test_encounter_aggregation_tracks_team_records_and_latest_rank():
    rows = [
        {"match_id": 1, "player_team": 0, "won": 1, "start_time": 100},
        {"match_id": 2, "player_team": 0, "won": 0, "start_time": 200},
    ]
    matches = [
        {
            "match_id": 1,
            "players": [
                {"account_id": ACC, "team": "Team0"},
                {"account_id": 20, "team": "Team0", "hero_id": 1, "starting_rank": "Gold"},
                {"account_id": 30, "team": "Team1"},
            ],
        },
        {
            "match_id": 2,
            "players": [
                {"account_id": ACC, "team": "Team0"},
                {"account_id": 20, "team": "Team0", "hero_id": 2, "player_rank_initial_display_rank": 52},
                {"account_id": 40, "team": "Team1", "starting_rank": "Silver"},
            ],
        },
    ]
    result, covered = dbd.aggregate_encounters(rows, matches, ACC)
    assert covered == 2
    assert result["teammates"][0] == {
        "account_id": 20,
        "name": None,
        "rank": "Mystic II",
        "games": 2,
        "wins": 1,
        "losses": 1,
        "last_seen": 200,
        "last_hero_id": 2,
    }
    assert [(player["account_id"], player["wins"], player["losses"]) for player in result["opponents"]] == [
        (30, 1, 0),
        (40, 0, 1),
    ]


@pytest.mark.parametrize(
    ("display_rank", "expected"),
    [
        (0, "Obscurus"),
        (11, "Initiate I"),
        (53, "Mystic III"),
        (116, "Eternus VI"),
        (9, None),
    ],
)
def test_player_rank_decodes_api_display_rank(display_rank, expected):
    assert dbd._player_rank({"player_rank_initial_display_rank": display_rank}) == expected


def test_laning_analysis_uses_latest_shared_sample_within_ten_minutes():
    players = [
        {
            "account_id": ACC,
            "team": "Team0",
            "assigned_lane": "Mid",
            "stats": [
                {"time_stamp_s": 180, "net_worth": 1_000, "kills": 1, "assists": 3, "deaths": 3, "player_damage": 100, "creep_kills": 10},
                {"time_stamp_s": 600, "net_worth": 5_000},
                {"time_stamp_s": 700, "net_worth": 9_000},
            ],
        },
        {
            "account_id": ACC + 1,
            "team": "Team0",
            "stats": [
                {"time_stamp_s": 180, "net_worth": 2_000, "kills": 2, "assists": 1, "deaths": 1, "player_damage": 200, "creep_kills": 20},
                {"time_stamp_s": 540, "net_worth": 4_000},
            ],
        },
        {
            "account_id": ACC + 2,
            "team": "Team0",
            "stats": [
                {"time_stamp_s": 180, "net_worth": 3_000, "kills": 4, "assists": 2, "deaths": 1, "player_damage": 300, "creep_kills": 30},
            ],
        },
        {
            "account_id": ACC + 3,
            "team": "Team1",
            "stats": [{"time_stamp_s": 180, "net_worth": 99_000}],
        },
    ]
    analysis = dbd.laning_analysis(players, ACC)
    assert analysis["time"] == 180
    assert analysis["lane"] == "Mid"
    assert analysis["values"] == {
        "net_worth": 1_000,
        "kills": 1,
        "assists": 3,
        "deaths": 3,
        "damage": 100,
        "creep_kills": 10,
        "kills_assists": 4,
    }
    assert analysis["medians"] == {"net_worth": 2_500, "deaths": 1, "damage": 250, "creep_kills": 25}
    assert dbd.laning_analysis([{"account_id": ACC, "team": "Team0"}], ACC) is None


def test_common_items_fetches_only_the_selected_hero(monkeypatch):
    rows = [
        {"match_id": 9, "hero_id": 1},
        {"match_id": 8, "hero_id": 2},
        {"match_id": 7, "hero_id": 1},
        {"match_id": 6, "hero_id": 2},
    ]
    batches = []
    monkeypatch.setattr(
        dbd,
        "_cached_match_metadata",
        lambda _account_id, match_ids: batches.append(match_ids) or [],
    )
    monkeypatch.setattr(dbd, "_cached_item_catalog", lambda: {})
    builds = dbd._common_items(rows, ACC, 2)
    assert batches == [(8, 6)]
    assert set(builds) == {2}
    assert builds[2]["sample_games"] == 2


def test_translations_cover_the_same_dashboard_copy():
    assert set(dbd.TEXTS["es"]) == set(dbd.TEXTS["en"])
    assert dbd.tx("en", "mvp", hero="Haze") == "Official MVP: Haze"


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
    daily_spec = dbd.daily_chart(dbd.daily_results(df)).to_dict()
    assert daily_spec["encoding"]["color"]["scale"]["range"] == [
        dbd.diseno.RESULTADO_VICTORIA,
        dbd.diseno.RESULTADO_DERROTA,
    ]
    assert daily_spec["mark"]["size"] == 6 and daily_spec["mark"]["opacity"] == 1


# --------------------------------------------------------- app de punta a punta
@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = str(tmp_path / "app.db")
    monkeypatch.setenv("DEADLOCK_DB", path)
    for cached in (
        dbd._steam_profile,
        dbd._cached_steam_profiles,
        dbd._cached_hero_visuals_with_states,
        dbd._cached_match_metadata,
        dbd._cached_match_details,
        dbd._cached_player_rosters,
        dbd._cached_match_progression,
        dbd._cached_item_catalog,
        dbd._cached_wiki_item_icons,
    ):
        cached.clear()
    monkeypatch.setattr(
        dt,
        "fetch_steam_profile",
        lambda _: {"name": "Test Player", "avatar_url": None},
    )
    monkeypatch.setattr(dt, "fetch_hero_visuals", lambda _fetch: {})
    monkeypatch.setattr(dt, "fetch_match_metadata", lambda *_args: [])
    monkeypatch.setattr(dt, "fetch_match_details", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(dt, "fetch_item_catalog", lambda _fetch: {})
    monkeypatch.setattr(dt, "fetch_wiki_item_icons", lambda _names: {})
    return path


def seed(path, history):
    conn = dt.connect(path)
    dt.sync_player(conn, ACC, fake_fetch(history))
    conn.close()


def run_app():
    return AppTest.from_file(APP, default_timeout=60).run()


def player_box(at):
    return next(w for w in at.text_input if w.label.startswith("SteamID64"))


def metrics(at):
    return {m.label: m.value for m in at.metric}


def open_tab(at, index):
    at.session_state["dashboard-tabs"] = at.tabs[index].label
    return at.run()


def test_app_shows_kpis_for_synced_player(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    assert not at.exception
    assert {
        "Partidas": "3", "Win rate": "66.7%", "KDA": "2.71", "Racha actual": "1W", "Duración prom.": "30:00",
    }.items() <= metrics(at).items()
    assert [t.label for t in at.tabs] == ["Evolución", "Actividad", "Héroes", "Partidas", "Jugadores"]
    assert at.tabs[0].info  # con 3 partidas: "Hacen falta al menos 5 partidas"


def test_app_shows_steam_profile_card(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    card = next(
        markdown.value for markdown in at.markdown if '<section class="perfil-jugador">' in markdown.value
    )
    assert (
        "Test Player" in card
        and f"Steam ID {ACC}" in card
        and "Todo el historial" in card
        and "Horas jugadas" in card
        and "1.5 h" in card
    )


def test_app_english_toggle_translates_every_tab(db_path):
    hist = [
        entry(300 + i, 0, i % 2, 5, 3, 7, hero=1 + i % 2, start=1_700_000_000 + i * 3600)
        for i in range(12)
    ]
    seed(db_path, hist)
    at = run_app()
    language_box = next(widget for widget in at.selectbox if widget.key == "language-choice")
    assert at.selectbox[0].key == "language-choice"
    language_box.select("EN").run()
    assert not at.exception
    assert [tab.label for tab in at.tabs] == ["Trends", "Activity", "Heroes", "Matches", "Players"]
    assert {metric.label for metric in at.metric} >= {
        "Matches", "Win rate", "KDA", "Current streak", "Avg. duration",
    }
    profile = next(
        markdown.value for markdown in at.markdown if '<section class="perfil-jugador">' in markdown.value
    )
    assert "All time" in profile
    assert "Hours played" in profile
    assert any("Each point summarizes" in caption.value for caption in at.tabs[0].caption)

    open_tab(at, 1)
    assert any("Each bar shows your win rate" in caption.value for caption in at.tabs[1].caption)
    open_tab(at, 2)
    assert {metric.label for metric in at.tabs[2].metric} >= {
        "Hero matches", "Hero win rate", "Hero KDA", "Wins / losses",
    }
    assert all(
        button.label.startswith("Select ") or button.label.endswith(" selected")
        for button in at.tabs[2].button
    )
    open_tab(at, 3)
    assert any("The API supplies official placements" in caption.value for caption in at.tabs[3].caption)
    assert any(expander.label == "Coaching · what to review" for expander in at.tabs[3].get("expander"))
    open_tab(at, 4)
    assert any("Click a player's name" in caption.value for caption in at.tabs[4].caption)


def test_app_draws_all_charts_with_enough_matches(db_path):
    hist = [entry(200 + i, 0, i % 2, 5, 3, 7, hero=1 + i % 2, start=1_700_000_000 + i * 3600) for i in range(12)]
    seed(db_path, hist)
    at = run_app()
    assert not at.exception
    assert [len(t.get("vega_lite_chart")) for t in at.tabs] == [2, 0, 0, 0, 0]
    open_tab(at, 1)
    assert len(at.tabs[1].get("vega_lite_chart")) == 2
    open_tab(at, 2)
    assert len(at.tabs[2].dataframe) == 0 and len(at.tabs[2].button) == 2
    open_tab(at, 3)
    assert len(at.tabs[3].dataframe) == 0


def test_app_shows_visual_hero_selector_with_win_rate(db_path, monkeypatch):
    seed(db_path, HISTORY)
    monkeypatch.setattr(
        dt,
        "fetch_hero_visuals",
        lambda _fetch: {
            1: {
                "portrait_url": "https://assets-bucket.deadlock-api.com/images/haze.webp",
                "gloat_portrait_url": "https://assets-bucket.deadlock-api.com/images/haze_gloat.webp",
            },
            2: {
                "portrait_url": "https://assets-bucket.deadlock-api.com/images/abrams.webp",
                "critical_portrait_url": "https://assets-bucket.deadlock-api.com/images/abrams_critical.webp",
            },
        },
    )
    dbd.st.cache_data.clear()
    at = run_app()
    open_tab(at, 2)
    assert not at.exception
    assert any("100.0% de victorias" in markdown.value for markdown in at.tabs[2].markdown)
    art = "\n".join(markdown.value for markdown in at.tabs[2].markdown)
    assert "haze_gloat.webp" in art and "Arte de killstreak" not in art
    assert "selector-heroe-arte killstreak" in art
    assert "seleccionado hero-haze" in art
    markdown = [element.value for element in at.tabs[2].markdown]
    assert next(i for i, value in enumerate(markdown) if "hero-spotlight-visual" in value) < next(
        i for i, value in enumerate(markdown) if "selector-heroe-arte" in value
    )
    assert "abrams_critical.webp" in art and "Arte con poca vida" not in art
    assert "Tu héroe principal" in art and "K / D / A promedio" in art
    assert len(at.tabs[2].button) == 2
    assert any(metric.label == "Win rate del héroe" and metric.value == "100.0%" for metric in at.tabs[2].metric)


def test_app_hero_selector_changes_the_selected_hero(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    open_tab(at, 2)
    at.tabs[2].button[1].click().run()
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
    at.multiselect[0].select("Haze").run()
    assert metrics(at)["Partidas"] == "2"
    at.multiselect[0].unselect("Haze").run()
    at.selectbox[0].select("Últimos 7 días").run()  # los datos de prueba son viejos
    assert not at.exception and "No hay partidas" in at.info[0].value


def test_app_sync_button_loads_matches(db_path, monkeypatch):
    def api(path, params=None, **_):
        return HISTORY if path.endswith("/match-history") else HEROES

    monkeypatch.setattr(dt, "http_get_json", api)
    at = run_app()
    player_box(at).input(str(ACC)).run()
    assert "No hay partidas" in at.info[0].value
    at.button[0].click().run()
    assert not at.exception
    assert "3 nuevas" in at.success[0].value
    assert metrics(at)["Partidas"] == "3"


def test_app_sync_error_is_shown_not_raised(db_path, monkeypatch):
    def api(path, params=None, **_):
        raise dt.ApiError("403: el jugador no comparte sus datos")

    monkeypatch.setattr(dt, "http_get_json", api)
    at = run_app()
    player_box(at).input(str(ACC)).run()
    at.button[0].click().run()
    assert not at.exception and "403" in at.error[0].value


def test_app_has_no_sidebar_and_no_database_field(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    assert not at.exception
    assert len(at.sidebar.text_input) == 0 and len(at.sidebar.button) == 0 and len(at.sidebar.selectbox) == 0
    assert all("base de datos" not in w.label.lower() for w in at.text_input)
    assert metrics(at)["Partidas"] == "3"  # la base sale de DEADLOCK_DB, sin campo en pantalla
