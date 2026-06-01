"""Tests del dashboard. Necesitan streamlit: python -m pytest -q"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

import dashboard as dbd  # modulo bajo prueba
import deadlock_tracker as dt
from test_deadlock_tracker import ACC, HEROES, HISTORY, entry, fake_fetch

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


def test_playing_since_uses_the_oldest_saved_match():
    rows = [
        {"start_time": ts(3, 10)},
        {"start_time": None},
        {"start_time": ts(1, 20)},
    ]

    assert dbd._playing_since_label(rows, "en") == "January 2026"
    assert dbd._playing_since_label(rows, "es") == "enero de 2026"
    assert dbd._playing_since_label([{"start_time": None}], "en") is None


def test_to_frame_tolerates_sparse_rows():
    sparse = dt.parse_entry(ACC, {"match_id": 7})  # la API puede mandar todo null
    df = dbd.to_frame([sparse], NAMES, tz=UTC)
    assert df.loc[0, "hero"] == "?" and pd.isna(df.loc[0, "when"])
    assert df.loc[0, "kills"] == 0


def test_match_header_adapter_handles_current_and_legacy_renderer(monkeypatch):
    args = ("Win", "Haze", "Ranked", "2026-01-01", "30:00", None)
    assert dbd._match_header_art_supported()
    header = dbd._match_header_html(
        *args,
        "https://assets-bucket.deadlock-api.com/images/haze.webp",
        hero_name_image_url="https://assets-bucket.deadlock-api.com/images/haze_name.svg",
    )
    assert "haze.webp" in header
    assert "haze_name.svg" in header

    def legacy_renderer(result, hero_name, queue, started_at, duration, placement):
        return f"{result}: {hero_name}"

    monkeypatch.setattr(dbd.diseno, "match_header_html", legacy_renderer)
    assert not dbd._match_header_art_supported()
    header = dbd._match_header_html(*args, "https://example.test/haze.webp")
    assert header == "Win: Haze"


def test_wiki_403_uses_non_blocking_fallback_notice(monkeypatch):
    notices = []
    monkeypatch.setattr(dbd.st, "caption", lambda message: notices.append(("caption", message)))
    monkeypatch.setattr(dbd.st, "warning", lambda message: notices.append(("warning", message)))
    error = dt.ApiError("no se pudieron cargar recursos: HTTP Error 403: Forbidden")
    error.__cause__ = dt.urllib.error.HTTPError(
        "https://deadlock.wiki/api.php", 403, "Forbidden", None, None
    )

    dbd._show_wiki_fallback_notice("es", "wiki_error", error)

    assert notices == [("caption", dbd.tx("es", "wiki_403_fallback"))]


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
    assert builds[1]["phase_data_games"] == 0
    assert builds[1]["phases"] == {"early": [], "mid": [], "late": []}
    assert builds[2]["analyzed_games"] == 0


def test_common_items_are_grouped_by_purchase_phase_per_player_and_hero():
    rows = [
        {"match_id": 3, "hero_id": 1},
        {"match_id": 2, "hero_id": 1},
        {"match_id": 1, "hero_id": 1},
        {"match_id": 4, "hero_id": 2},
    ]
    metadata = [
        {
            "match_id": 3,
            "players": [
                {
                    "account_id": ACC,
                    "items": [
                        {"item_id": 10, "game_time_s": 599, "sold_time_s": 800},
                        {"item_id": 10, "game_time_s": 599},
                        {"item_id": 20, "game_time_s": 600},
                    ],
                },
                {"account_id": ACC + 1, "items": [{"item_id": 30, "game_time_s": 100}]},
            ],
        },
        {
            "match_id": 2,
            "players": [{
                "account_id": ACC,
                "items": [
                    {"item_id": 10, "game_time_s": 1199},
                    {"item_id": 20, "game_time_s": 1200},
                ],
            }],
        },
        {
            "match_id": 1,
            "players": [{
                "account_id": ACC,
                "items": [{"item_id": 10, "game_time_s": 1200}],
            }],
        },
        {
            "match_id": 4,
            "players": [{
                "account_id": ACC,
                "items": [{"item_id": 30, "game_time_s": 100}],
            }],
        },
    ]
    catalog = {
        10: {"name": "Sprint Boots", "image_url": None},
        20: {"name": "Mystic Burst", "image_url": None},
        30: {"name": "Other Hero Item", "image_url": None},
    }

    builds = dbd.common_items_by_hero(rows, metadata, catalog, ACC)

    assert builds[1]["phase_data_games"] == 3
    assert {
        phase: [(item["name"], item["games"]) for item in builds[1]["phases"][phase]]
        for phase in ("early", "mid", "late")
    } == {
        "early": [("Sprint Boots", 1)],
        "mid": [("Mystic Burst", 1), ("Sprint Boots", 1)],
        "late": [("Mystic Burst", 1), ("Sprint Boots", 1)],
    }
    assert builds[2]["phases"]["early"] == [
        {"name": "Other Hero Item", "image_url": None, "games": 1}
    ]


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
    wiki_art = "https://cdn.deadlock.wiki/images/Haze.jpg"
    assert dbd.hero_portrait({"wiki_portrait_url": wiki_art}, 50) == (wiki_art, True)
    assert dbd.hero_portrait(
        {"portrait_url": "official.webp", "wiki_portrait_url": wiki_art},
        50,
    ) == ("official.webp", True)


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
                {
                    "account_id": 20,
                    "team": "Team0",
                    "hero_id": 1,
                    "starting_rank": "Gold",
                    "personaname": "Older Name",
                    "avatar": "https://steamstatic.com/old.jpg",
                },
                {"account_id": 30, "team": "Team1"},
            ],
        },
        {
            "match_id": 2,
            "players": [
                {"account_id": ACC, "team": "Team0"},
                {
                    "account_id": 20,
                    "team": "Team0",
                    "hero_id": 2,
                    "player_rank_initial_display_rank": 52,
                    "persona_name": "Current Name",
                    "avatarfull": "https://steamstatic.com/current.jpg",
                },
                {"account_id": 40, "team": "Team1", "starting_rank": "Silver"},
            ],
        },
    ]
    result, covered = dbd.aggregate_encounters(rows, matches, ACC)
    assert covered == 2
    assert result["teammates"][0] == {
        "account_id": 20,
        "name": "Current Name",
        "avatar_url": "https://steamstatic.com/current.jpg",
        "rank": "Mystic II",
        "rank_badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
        "rank_percentile": None,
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
    if expected:
        badge_url = dbd._rank_badge_url({"player_rank_initial_display_rank": display_rank})
        assert badge_url is not None
    else:
        assert dbd._rank_badge_url({"player_rank_initial_display_rank": display_rank}) is None


def test_player_rank_percentile_supports_api_fields():
    assert dbd._rank_percentile({"rank_percentile": 12.5}) == 12.5
    assert dbd._rank_percentile({"top_percent": "5.25"}) == 5.25
    assert dbd._rank_percentile({"percentile": 101}) is None


def test_latest_player_rank_uses_latest_available_roster():
    rows = [{"match_id": 2}, {"match_id": 1}]
    matches = [
        {"match_id": 1, "players": [{"account_id": ACC, "player_rank_initial_display_rank": 42}]},
        {"match_id": 2, "players": [{"account_id": ACC, "player_rank_initial_display_rank": 52}]},
    ]
    assert dbd.latest_player_rank(rows, matches, ACC) == {
        "rank": "Mystic II",
        "rank_badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
        "rank_percentile": None,
        "match_id": 2,
        "display_rank": 52,
    }


# ============================================================
# Tests para _rank_neighbors y _rank_badge_url_from_rank
# ============================================================
from dashboard import _rank_neighbors, _rank_badge_url_from_rank


def test_rank_neighbors_obscurus_sin_anterior():
    """Obscurus (0) no tiene anterior, siguiente es Initiate I."""
    vecinos = _rank_neighbors(0)
    assert vecinos["anterior"] is None
    assert vecinos["actual"]["label"] == "Obscurus"
    assert vecinos["siguiente"]["label"] == "Initiate I"


def test_rank_neighbors_initiate_i():
    """Initiate I (11): anterior es Obscurus (0), siguiente es Initiate II."""
    vecinos = _rank_neighbors(11)
    assert vecinos["anterior"]["label"] == "Obscurus"
    assert vecinos["actual"]["label"] == "Initiate I"
    assert vecinos["siguiente"]["label"] == "Initiate II"


def test_rank_neighbors_mystic_ii():
    """Mystic II (52): anterior Mystic I (51), siguiente Mystic III (53)."""
    vecinos = _rank_neighbors(52)
    assert vecinos["anterior"]["label"] == "Mystic I"
    assert vecinos["actual"]["label"] == "Mystic II"
    assert vecinos["siguiente"]["label"] == "Mystic III"


def test_rank_neighbors_eternus_vi_sin_siguiente():
    """Eternus VI (116) es el maximo, no tiene siguiente."""
    vecinos = _rank_neighbors(116)
    assert vecinos["anterior"]["label"] == "Eternus V"
    assert vecinos["actual"]["label"] == "Eternus VI"
    assert vecinos["siguiente"] is None


def test_rank_neighbors_none():
    """Sin rango: todo None."""
    vecinos = _rank_neighbors(None)
    assert vecinos == {"anterior": None, "actual": None, "siguiente": None}


def test_rank_badge_url_from_rank_obscurus():
    assert _rank_badge_url_from_rank(0) == "https://assets-bucket.deadlock-api.com/assets-api-res/images/ranks/rank00_lg.webp"


def test_rank_badge_url_from_rank_under_10_none():
    """Rangos 1-9 no tienen badge."""
    assert _rank_badge_url_from_rank(5) is None


def test_rank_badge_url_from_rank_tier_1_subrank_1():
    assert _rank_badge_url_from_rank(11) == "https://api.deadlock-api.com/v1/assets/ranks/1/1/image?format=webp"


def test_rank_badge_url_from_rank_tier_11_subrank_6():
    assert _rank_badge_url_from_rank(116) == "https://api.deadlock-api.com/v1/assets/ranks/11/6/image?format=webp"


def test_rank_badge_url_from_rank_invalid_tier():
    """Tier 12 no existe."""
    assert _rank_badge_url_from_rank(120) is None


# ============================================================
# Tests para latest_player_rank con display_rank
# ============================================================
def test_latest_player_rank_incluye_display_rank():
    rows = [{"match_id": 2}, {"match_id": 1}]
    matches = [
        {"match_id": 1, "players": [{"account_id": ACC, "player_rank_initial_display_rank": 42}]},
        {"match_id": 2, "players": [{"account_id": ACC, "player_rank_initial_display_rank": 52}]},
    ]
    resultado = dbd.latest_player_rank(rows, matches, ACC)
    assert resultado["display_rank"] == 52
    assert resultado["rank"] == "Mystic II"
    assert resultado["match_id"] == 2


# ============================================================
# Tests de integracion: tab Rango existe y tiene contenido
# ============================================================
def test_tab_rank_esta_presente(db_path):
    seed(db_path, HISTORY)
    at = run_app(ACC)
    assert not at.exception
    tab_labels = [t.label for t in at.tabs]
    assert "Rango" in tab_labels


def test_tab_rank_texto_vacio_sin_rango(db_path, monkeypatch):
    """Si no hay rango, el tab muestra estado vacio."""
    import dashboard as dbd_mod

    def falso_latest(rows, matches, account_id):
        return None

    monkeypatch.setattr(dbd_mod, "latest_player_rank", falso_latest)
    try:
        seed(db_path, HISTORY)
        at = run_app(ACC)
        assert not at.exception
        # Abrir el tab de Rango (índice 5) para renderizar su contenido
        at = open_tab(at, 5)
        assert not at.exception
        rank_tab = at.tabs[5]
        hay_vacio = any(
            "Rango no disponible" in m.value
            for m in rank_tab.markdown
        )
        assert hay_vacio
    finally:
        monkeypatch.undo()


def test_steam_profile_failure_is_not_cached(monkeypatch):
    calls = []

    def fetch_profile(_account_id):
        calls.append(1)
        if len(calls) == 1:
            raise dt.SteamProfileError("temporary failure")
        return {"name": "Recovered", "avatar_url": None}

    monkeypatch.setattr(dt, "fetch_steam_profile", fetch_profile)
    dbd._steam_profile.clear()
    try:
        assert dbd._load_steam_profile(ACC + 999_999) == (None, True)
        assert dbd._load_steam_profile(ACC + 999_999) == (
            {"name": "Recovered", "avatar_url": None},
            False,
        )
        assert len(calls) == 2
    finally:
        dbd._steam_profile.clear()


def test_cached_steam_profiles_batches_api_and_falls_back_for_missing_profiles(monkeypatch):
    api_account_id, fallback_account_id = ACC + 100, ACC + 101
    api_profile = {"name": "API Player", "avatar_url": "https://avatars.steamstatic.com/api.jpg"}
    fallback_profile = {"name": "XML Player", "avatar_url": None}
    api_calls = []
    fallback_calls = []

    def fetch_profiles(account_ids, api_key):
        api_calls.append((account_ids, api_key))
        return {api_account_id: api_profile}

    def fetch_profile(account_id):
        fallback_calls.append(account_id)
        return fallback_profile

    monkeypatch.setattr(dbd, "_steam_api_key", lambda: "test-api-key")
    monkeypatch.setattr(dt, "fetch_steam_profiles", fetch_profiles)
    monkeypatch.setattr(dt, "fetch_steam_profile", fetch_profile)
    dbd._steam_profile.clear()
    dbd._cached_steam_api_profiles.clear()
    dbd._cached_steam_profiles.clear()
    try:
        profiles, error = dbd._cached_steam_profiles(
            (api_account_id, fallback_account_id)
        )
    finally:
        dbd._steam_profile.clear()
        dbd._cached_steam_api_profiles.clear()
        dbd._cached_steam_profiles.clear()

    assert profiles == {
        api_account_id: (api_profile, False),
        fallback_account_id: (fallback_profile, False),
    }
    assert error is None
    assert api_calls == [((api_account_id, fallback_account_id), "test-api-key")]
    assert fallback_calls == [fallback_account_id]


def test_cached_steam_profiles_returns_api_error_for_ui(monkeypatch):
    account_id = ACC + 102

    def fail_profiles(_account_ids, _api_key):
        raise dt.SteamProfileError("Steam Web API request failed (HTTP 403)")

    def fail_profile(_account_id):
        raise dt.SteamProfileError("Steam profile is private or unavailable")

    monkeypatch.setattr(dbd, "_steam_api_key", lambda: "test-api-key")
    monkeypatch.setattr(dt, "fetch_steam_profiles", fail_profiles)
    monkeypatch.setattr(dt, "fetch_steam_profile", fail_profile)
    dbd._steam_profile.clear()
    dbd._cached_steam_api_profiles.clear()
    dbd._cached_steam_profiles.clear()
    try:
        profiles, error = dbd._cached_steam_profiles((account_id,))
    finally:
        dbd._steam_profile.clear()
        dbd._cached_steam_api_profiles.clear()
        dbd._cached_steam_profiles.clear()

    assert profiles == {account_id: (None, True)}
    assert error == "Steam Web API request failed (HTTP 403)"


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
    monkeypatch.setattr(dbd, "_cached_shop_item_catalog", dict)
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
    monkeypatch.delenv("STEAM_API_KEY", raising=False)
    monkeypatch.delenv("STEAM_LOGIN_SECRET", raising=False)
    monkeypatch.delenv("STEAM_OPENID_RETURN_URL", raising=False)
    monkeypatch.setattr(dbd, "_steam_login_secret", lambda: "")
    for cached in (
        dbd._steam_profile,
        dbd._cached_steam_api_profiles,
        dbd._cached_steam_profiles,
        dbd._cached_hero_visuals_with_states,
        dbd._cached_match_metadata,
        dbd._cached_match_details,
        dbd._cached_player_rosters,
        dbd._cached_match_progression,
        dbd._cached_shop_item_catalog,
        dbd._cached_wiki_item_icons,
        dbd._cached_wiki_hero_images,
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
    monkeypatch.setattr(dt, "fetch_wiki_hero_images", lambda _names: {})
    return path


def seed(path, history):
    conn = dt.connect(path)
    dt.sync_player(conn, ACC, fake_fetch(history))
    conn.close()


def run_app(player=None, language="ES"):
    app = AppTest.from_file(APP, default_timeout=60)
    app.session_state["language-choice"] = language
    if player is not None:
        app.session_state["player"] = str(player)
    return app.run()


def player_box(at):
    return next(w for w in at.text_input if w.label.startswith("SteamID64"))


def metrics(at):
    return {m.label: m.value for m in at.metric}


def open_tab(at, index):
    at.session_state["dashboard-tabs"] = at.tabs[index].label
    return at.run()


def test_signed_steam_cookie_rejects_tampering_and_expiration():
    secret = "test-secret-value-that-is-at-least-32-characters"
    cookie = dbd._steam_login_cookie_value(ACC, secret, now=100)

    assert dbd._account_id_from_steam_cookie(cookie, secret, now=101) == ACC
    assert dbd._account_id_from_steam_cookie(cookie + "x", secret, now=101) is None
    assert dbd._account_id_from_steam_cookie(
        cookie,
        secret,
        now=100 + dbd.STEAM_LOGIN_MAX_AGE,
    ) is None


def test_steam_login_url_waits_for_browser_state_cookie(monkeypatch):
    class CookieManager:
        def __init__(self, cookies):
            self.cookies = dict(cookies)

        def set(self, cookie, value, **_kwargs):
            self.cookies[cookie] = value

    monkeypatch.setattr(dbd, "_steam_openid_base_url", lambda: "https://deadlocktracker.streamlit.app/")
    monkeypatch.setattr(dt, "steam_openid_login_url", lambda return_to, _realm: return_to)
    manager = CookieManager({})

    assert dbd._steam_login_url(manager) is None
    state = manager.cookies[dbd.STEAM_LOGIN_STATE_COOKIE]
    confirmed_manager = CookieManager({dbd.STEAM_LOGIN_STATE_COOKIE: state})

    assert dbd._steam_login_url(confirmed_manager).endswith(f"steam_state={state}")


def test_app_disables_steam_login_until_state_cookie_is_confirmed(db_path, monkeypatch):
    class CookieManager:
        def __init__(self, key):
            self.cookies = {}

        def get_all(self):
            return self.cookies

        def set(self, cookie, value, **_kwargs):
            self.cookies[cookie] = value

    monkeypatch.setenv("STEAM_LOGIN_SECRET", "s" * 32)
    monkeypatch.setattr(dbd.stx, "CookieManager", CookieManager)

    at = run_app()

    assert not at.exception
    button = next(button for button in at.button if button.key == "steam-login-preparing")
    assert button.disabled


def test_app_waits_for_callback_cookie_readiness_before_validating(db_path, monkeypatch):
    class CookieManager:
        def __init__(self, key):
            self.cookies = {}

        def get_all(self):
            return self.cookies

        def cookie_manager(self, **_kwargs):
            return None

    monkeypatch.setenv("STEAM_LOGIN_SECRET", "s" * 32)
    monkeypatch.setattr(dbd.stx, "CookieManager", CookieManager)
    at = AppTest.from_file(APP, default_timeout=60)
    at.query_params["openid.mode"] = "id_res"
    at.query_params["steam_state"] = "pending-state"

    at.run()

    assert not at.exception
    assert "openid.mode" in at.query_params
    button = next(button for button in at.button if button.key == "steam-login-callback-pending")
    assert button.disabled


def test_app_shows_kpis_for_synced_player(db_path):
    seed(db_path, HISTORY)
    at = run_app(ACC)
    assert not at.exception
    assert {
        "Partidas": "3", "Win rate": "66.7%", "KDA": "2.71", "Racha actual": "1W", "Duración prom.": "30:00",
    }.items() <= metrics(at).items()
    assert [t.label for t in at.tabs] == ["Evolución", "Actividad", "Héroes", "Partidas", "Jugadores", "Rango"]
    assert at.tabs[0].info  # con 3 partidas: "Hacen falta al menos 5 partidas"


def test_app_defaults_to_english_with_click_only_language_control(db_path):
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    assert at.radio[0].key == "language-choice"
    assert at.radio[0].value == "EN"
    assert at.text_input[0].label == "SteamID64, account ID, or Steam vanity name"
    steam_button = next(button for button in at.button if button.key == "steam-login-unconfigured")
    assert steam_button.disabled


def test_app_renders_the_title_asset(db_path, monkeypatch):
    images = []
    monkeypatch.setattr(
        dbd.st,
        "image",
        lambda image, width, alt: images.append((image, width, alt)),
    )
    at = run_app()

    assert not at.exception
    assert images == [(str(dbd.diseno.TITULO), "stretch", "Deadlock Tracker")]


def test_app_shows_steam_profile_card(db_path):
    seed(db_path, HISTORY)
    at = run_app(ACC)
    card = next(
        markdown.value for markdown in at.markdown if '<section class="perfil-jugador">' in markdown.value
    )
    assert (
        "Test Player" in card
        and "Jugando desde" in card
        and "Steam ID" not in card
        and "Todo el historial" not in card
        and "Horas jugadas" in card
        and "1.5 h" in card
    )


def test_app_english_toggle_translates_every_tab(db_path):
    hist = [
        entry(300 + i, 0, i % 2, 5, 3, 7, hero=1 + i % 2, start=1_700_000_000 + i * 3600)
        for i in range(12)
    ]
    seed(db_path, hist)
    at = run_app(ACC)
    language_box = next(widget for widget in at.radio if widget.key == "language-choice")
    language_box.set_value("EN").run()
    assert not at.exception
    assert [tab.label for tab in at.tabs] == ["Trends", "Activity", "Heroes", "Matches", "Players", "Rank"]
    assert {metric.label for metric in at.metric} >= {
        "Matches", "Win rate", "KDA", "Current streak", "Avg. duration",
    }
    profile = next(
        markdown.value for markdown in at.markdown if '<section class="perfil-jugador">' in markdown.value
    )
    assert "Playing since" in profile and "Steam ID" not in profile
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
    match_toggle = next(
        button for button in at.tabs[3].button if button.key.startswith("match-toggle-")
    )
    at = match_toggle.click().run()
    assert any("The API supplies official placements" in caption.value for caption in at.tabs[3].caption)
    assert any(
        heading.value == "Coaching · what to review"
        for heading in at.tabs[3].get("subheader")
    )
    assert not at.tabs[3].get("expander")
    open_tab(at, 4)
    assert any("Click a player's name" in caption.value for caption in at.tabs[4].caption)


def test_app_draws_all_charts_with_enough_matches(db_path):
    hist = [entry(200 + i, 0, i % 2, 5, 3, 7, hero=1 + i % 2, start=1_700_000_000 + i * 3600) for i in range(12)]
    seed(db_path, hist)
    at = run_app(ACC)
    assert not at.exception
    assert [len(t.get("vega_lite_chart")) for t in at.tabs] == [2, 0, 0, 0, 0, 0]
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
                "name_image_url": "https://assets-bucket.deadlock-api.com/images/haze_name.svg",
                "gloat_portrait_url": "https://assets-bucket.deadlock-api.com/images/haze_gloat.webp",
            },
            2: {
                "portrait_url": "https://assets-bucket.deadlock-api.com/images/abrams.webp",
                "name_image_url": "https://assets-bucket.deadlock-api.com/images/abrams_name.svg",
                "critical_portrait_url": "https://assets-bucket.deadlock-api.com/images/abrams_critical.webp",
            },
        },
    )
    dbd.st.cache_data.clear()
    at = run_app(ACC)
    open_tab(at, 2)
    assert not at.exception
    assert any("100.0% de victorias" in markdown.value for markdown in at.tabs[2].markdown)
    art = "\n".join(markdown.value for markdown in at.tabs[2].markdown)
    assert "haze_gloat.webp" in art and "Arte de killstreak" not in art
    assert "selector-heroe-arte killstreak" in art
    assert "seleccionado hero-haze" in art
    assert "haze_name.svg" in art and "hero-spotlight-type-shadow" in art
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
    at = run_app(ACC)
    open_tab(at, 2)
    at.tabs[2].button[1].click().run()
    assert not at.exception
    assert any(metric.label == "Partidas del héroe" and metric.value == "1" for metric in at.tabs[2].metric)
    assert any(metric.label == "Victorias / derrotas" and metric.value == "0 / 1" for metric in at.tabs[2].metric)
    assert any("Héroe seleccionado" in markdown.value for markdown in at.tabs[2].markdown)
    assert any("seleccionado hero-abrams" in markdown.value for markdown in at.tabs[2].markdown)


def test_app_shows_personal_hero_items_in_three_purchase_phases(db_path, monkeypatch):
    seed(db_path, HISTORY)
    monkeypatch.setattr(
        dt,
        "fetch_match_metadata",
        lambda *_args: [
            {
                "match_id": 103,
                "players": [{
                    "account_id": ACC,
                    "items": [{"item_id": 10, "game_time_s": 200}],
                }],
            },
            {
                "match_id": 101,
                "players": [{
                    "account_id": ACC,
                    "items": [{"item_id": 20, "game_time_s": 700}],
                }],
            },
        ],
    )
    monkeypatch.setattr(
        dt,
        "fetch_item_catalog",
        lambda _fetch: {
            10: {"name": "Sprint Boots", "image_url": None},
            20: {"name": "Mystic Burst", "image_url": None},
        },
    )
    dbd.st.cache_data.clear()

    at = open_tab(run_app(ACC), 2)

    assert not at.exception
    assert any(
        "Tus compras con tiempo registrado aparecen en 2 de 2" in caption.value
        for caption in at.caption
    ), [caption.value for caption in at.caption]
    assert any("Sprint Boots" in markdown.value for markdown in at.markdown)
    assert any("Mystic Burst" in markdown.value for markdown in at.markdown)
    assert [tab.label for tab in at.tabs[2].get("tab")] == [
        "Early game · 0–10 min",
        "Mid game · 10–20 min",
        "Late game · 20+ min",
    ]


def test_app_renders_match_queue_mvp_and_roster(db_path, monkeypatch):
    history = [dict(record, match_id=900_000 + int(record["match_id"])) for record in HISTORY]
    seed(db_path, history)
    players = [
        {
            "account_id": ACC,
            "team": "Team0",
            "hero_id": 1,
            "player_slot": 1,
            "mvp_rank": 1,
            "player_rank_initial_display_rank": 52,
            "kills": 6,
            "deaths": 4,
            "assists": 12,
            "net_worth": 30_000,
            "last_hits": 200,
            "final_stats": {"player_damage": 20_000, "player_healing": 0},
        },
        {
            "account_id": ACC + 1,
            "team": "Team0",
            "hero_id": 2,
            "player_slot": 2,
            "player_rank_initial_display_rank": 42,
            "kills": 4,
            "deaths": 3,
            "assists": 8,
            "net_worth": 28_000,
            "last_hits": 150,
            "final_stats": {"player_damage": 15_000, "player_healing": 0},
        },
        {
            "account_id": ACC + 2,
            "team": "Team1",
            "hero_id": 2,
            "player_slot": 3,
            "player_rank_initial_display_rank": 33,
            "kills": 2,
            "deaths": 6,
            "assists": 5,
            "net_worth": 20_000,
            "last_hits": 100,
            "final_stats": {"player_damage": 10_000, "player_healing": 0},
        },
    ]
    monkeypatch.setattr(
        dt,
        "fetch_match_details",
        lambda match_ids, _fetch, **_options: [
            {
                "match_id": 900_103,
                "game_mode": "Normal",
                "match_mode": "Ranked",
                "duration_s": 1800,
                "winning_team": "Team0",
                "players": players,
            }
            for match_id in match_ids
            if match_id == 900_103
        ],
    )
    monkeypatch.setattr(
        dt,
        "fetch_steam_profile",
        lambda account_id: {
            "name": f"Steam Player {account_id}",
            "avatar_url": f"https://steamstatic.com/avatar-{account_id}.jpg",
        },
    )
    monkeypatch.setattr(
        dt,
        "fetch_hero_visuals",
        lambda _fetch: {
            1: {
                "portrait_url": "https://assets-bucket.deadlock-api.com/images/haze.webp",
                "name_image_url": "https://assets-bucket.deadlock-api.com/images/haze_name.svg",
            },
            2: {
                "portrait_url": "https://assets-bucket.deadlock-api.com/images/abrams.webp",
                "name_image_url": "https://assets-bucket.deadlock-api.com/images/abrams_name.svg",
            },
        },
    )
    monkeypatch.setattr(
        dt,
        "http_get_json",
        lambda path, params=None, **kwargs: (
            history if path.endswith("/match-history")
            else HEROES if path == "/v1/assets/heroes"
            else (_ for _ in ()).throw(dt.ApiError(f"Unexpected API path: {path}"))
        ),
    )
    dbd.st.cache_data.clear()
    at = run_app(ACC)
    open_tab(at, 3)
    assert not at.exception
    collapsed_content = "\n".join(
        markdown.value for markdown in at.tabs[3].markdown
    )
    assert "Clasificatoria" in collapsed_content
    assert "partida-cabecera-heroe" in collapsed_content and "images/haze.webp" in collapsed_content
    assert "partida-cabecera-wordmark" in collapsed_content and "images/haze_name.svg" in collapsed_content
    assert "MVP oficial: Haze" not in collapsed_content
    match_toggle = next(
        button for button in at.tabs[3].button if button.key == "match-toggle-900103"
    )
    at = match_toggle.click().run()
    assert not at.exception
    match_content = "\n".join(markdown.value for markdown in at.tabs[3].markdown)
    assert "MVP oficial: Haze" in match_content and "SVP estimado: Abrams" in match_content
    assert "Daño a héroes" in match_content and "20,000" in match_content
    assert not at.tabs[3].get("expander")
    roster_content = "\n".join(markdown.value for markdown in at.tabs[3].markdown)
    assert "Hidden King" in roster_content and "Archmother" in roster_content
    assert "Ganó" in roster_content and "Equipo ganador" not in roster_content
    assert f"Steam Player {ACC}" in roster_content
    assert f"https://steamstatic.com/avatar-{ACC}.jpg" in roster_content
    assert "images/haze.webp" in roster_content and "images/abrams.webp" in roster_content
    assert "Hidden_King_name.png" in roster_content and "Archmother_name.png" in roster_content
    assert "partida-jugador-rank" in roster_content and "Mystic II" in roster_content
    assert "es-mvp" in roster_content and ">MVP</span>" in roster_content
    assert "es-svp" in roster_content and ">SVP</span>" in roster_content
    toggle = next(
        button for button in at.tabs[3].button if button.key == "match-toggle-900103"
    )
    at = toggle.click().run()
    collapsed_content = "\n".join(markdown.value for markdown in at.tabs[3].markdown)
    assert not at.exception and "MVP oficial: Haze" not in collapsed_content
    assert "Hidden King" not in collapsed_content
    toggle = next(
        button for button in at.tabs[3].button if button.key == "match-toggle-900103"
    )
    at = toggle.click().run()
    assert not at.exception
    language_box = next(widget for widget in at.radio if widget.key == "language-choice")
    at = language_box.set_value("EN").run()
    at = open_tab(at, 3)
    english_roster_content = "\n".join(markdown.value for markdown in at.tabs[3].markdown)
    assert "The Hidden King" in english_roster_content
    assert "The Archmother" in english_roster_content
    assert '<span class="partida-equipo-ganador">Won</span>' in english_roster_content
    at = open_tab(at, 3)
    svp_button = next(
        button
        for button in at.tabs[3].button
        if button.key == f"match-player-switch-900103-{ACC + 2}"
    )
    at = svp_button.click().run()
    assert not at.exception
    assert player_box(at).value == str(ACC + 2)


def test_header_fetches_latest_roster_and_matches_fetch_details_on_tab_open(db_path, monkeypatch):
    seed(db_path, HISTORY)
    calls = []

    def fetch_details(match_ids, _fetch, **_options):
        calls.append(tuple(match_ids))
        return []

    monkeypatch.setattr(dt, "fetch_match_details", fetch_details)
    dbd.st.cache_data.clear()
    at = run_app(ACC)
    conn = dt.connect(db_path)
    match_ids = tuple(row["match_id"] for row in dt.load_matches(conn, ACC))
    conn.close()
    assert not at.exception and calls == [match_ids]
    open_tab(at, 3)
    assert not at.exception and calls == [match_ids, match_ids]


def test_players_tab_lazily_fetches_rosters_and_shows_encounter_records(db_path, monkeypatch):
    seed(db_path, HISTORY)
    calls = []

    def fetch_details(match_ids, _fetch, **options):
        if options.get("include_player_kda") is not False:
            return []
        calls.append(tuple(match_ids))
        conn = dt.connect(db_path)
        history_by_id = {row["match_id"]: row for row in dt.load_matches(conn, ACC)}
        conn.close()
        return [
            {
                "match_id": match_id,
                "winning_team": f"Team{history_by_id[match_id]['match_result']}",
                "players": [
                    {
                        "account_id": ACC,
                        "team": f"Team{history_by_id[match_id]['player_team']}",
                        "player_rank_initial_display_rank": 52,
                        "rank_percentile": 12.5,
                    },
                    {"account_id": 333, "team": f"Team{history_by_id[match_id]['player_team']}", "hero_id": 1, "starting_rank": "Gold"},
                    {"account_id": 444, "team": f"Team{1 - history_by_id[match_id]['player_team']}", "hero_id": 2, "starting_rank": "Silver"},
                ],
            }
            for match_id in match_ids
        ]

    monkeypatch.setattr(dt, "fetch_match_details", fetch_details)
    dbd.st.cache_data.clear()
    at = run_app(ACC)
    conn = dt.connect(db_path)
    match_ids = tuple(row["match_id"] for row in dt.load_matches(conn, ACC))
    conn.close()
    assert not at.exception and calls == [match_ids]
    header_html = "\n".join(markdown.value for markdown in at.markdown)
    assert "Mystic II" in header_html and "Top 12.5%" in header_html
    open_tab(at, 4)
    assert not at.exception and calls == [match_ids]
    content = "\n".join(markdown.value for markdown in at.tabs[4].markdown)
    assert "Test Player" in content
    assert "Haze" in content and "Gold" in content
    assert "2–1 · 66.7%" in content
    assert "Silver" in content
    assert "Cuenta de Steam" not in content and "Steam account" not in content
    assert "Último rango registrado" not in content and "Latest recorded rank" not in content


def test_clicking_encountered_player_loads_their_dashboard(db_path, monkeypatch):
    seed(db_path, HISTORY)
    target_id = 333
    roster = [
        {"account_id": ACC, "team": "Team0"},
        {"account_id": target_id, "team": "Team0", "hero_id": 1, "starting_rank": "Gold"},
        {"account_id": 444, "team": "Team1", "hero_id": 2, "starting_rank": "Silver"},
    ]

    def fetch_details(match_ids, _fetch, **options):
        if options.get("include_player_kda") is not False:
            return []
        return [
            {"match_id": match_id, "winning_team": "Team0", "players": roster}
            for match_id in match_ids
        ]

    def api(path, params=None, **_kwargs):
        if path.endswith("/match-history"):
            return HISTORY
        if path == "/v1/assets/heroes":
            return HEROES
        raise dt.ApiError(f"Unexpected API path: {path}")

    monkeypatch.setattr(dt, "fetch_match_details", fetch_details)
    monkeypatch.setattr(dt, "http_get_json", api)
    monkeypatch.setattr(
        dt,
        "fetch_steam_profile",
        lambda account_id: {
            "name": "Target Player" if account_id == target_id else f"Player {account_id}",
            "avatar_url": None,
        },
    )
    dbd.st.cache_data.clear()
    at = run_app(ACC)
    open_tab(at, 4)
    switch_button = next(
        button
        for button in at.tabs[4].button
        if button.key == f"player-switch-teammates-{target_id}"
    )
    at = switch_button.click().run()

    assert not at.exception
    assert player_box(at).value == str(target_id)
    assert metrics(at)["Partidas"] == "3"
    assert any("Target Player" in markdown.value for markdown in at.markdown)
    assert "Evolución" == at.session_state["dashboard-tabs"]
    conn = dt.connect(db_path)
    assert dt.default_player(conn) == target_id
    conn.close()


def test_laning_data_is_fetched_only_after_match_expand(db_path, monkeypatch):
    seed(db_path, HISTORY)
    calls = []

    def fetch_details(match_ids, _fetch, **options):
        if not options.get("include_player_stats"):
            return []
        calls.extend(match_ids)
        return [
            {
                "match_id": match_id,
                "players": [
                    {
                        "account_id": ACC,
                        "team": "Team0",
                        "assigned_lane": "Mid",
                        "stats": [
                            {"time_stamp_s": 180, "net_worth": 1_000, "kills": 1, "assists": 2, "deaths": 3, "player_damage": 100, "creep_kills": 10}
                        ],
                    },
                    {
                        "account_id": ACC + 1,
                        "team": "Team0",
                        "stats": [
                            {"time_stamp_s": 180, "net_worth": 2_000, "kills": 2, "assists": 1, "deaths": 1, "player_damage": 200, "creep_kills": 20}
                        ],
                    },
                ],
            }
            for match_id in match_ids
        ]

    monkeypatch.setattr(dt, "fetch_match_details", fetch_details)
    at = run_app(ACC)
    open_tab(at, 3)
    assert not at.exception and calls == []
    match_toggle = next(
        button for button in at.tabs[3].button if button.key.startswith("match-toggle-")
    )
    match_toggle.click().run()
    assert not at.exception and len(calls) == 1
    assert any(metric.label == "Net worth" and metric.value == "1,000" for metric in at.tabs[3].metric)
    assert any("Muestra a los 3:00" in caption.value for caption in at.tabs[3].caption)


def test_laning_404_is_reported_as_missing_data_and_cached_in_session(db_path, monkeypatch):
    history = [{**match, "match_id": int(match["match_id"]) + 100_000} for match in HISTORY]
    seed(db_path, history)
    calls = []

    def fetch_details(match_ids, _fetch, **options):
        if not options.get("include_player_stats"):
            return []
        calls.extend(match_ids)
        error = dt.ApiError("no se pudo cargar: HTTP Error 404: Not Found")
        error.__cause__ = dt.urllib.error.HTTPError(
            "https://api.deadlock-api.com/v1/matches/metadata", 404, "Not Found", None, None
        )
        raise error

    monkeypatch.setattr(dt, "fetch_match_details", fetch_details)
    at = open_tab(run_app(ACC), 3)
    match_toggle = next(
        button for button in at.tabs[3].button if button.key.startswith("match-toggle-")
    )
    at = match_toggle.click().run()

    assert not at.exception and len(calls) == 1
    assert any("La API no tiene datos de evolución" in info.value for info in at.tabs[3].info)
    assert not at.tabs[3].warning

    at.run()
    assert len(calls) == 1
    assert any("La API no tiene datos de evolución" in info.value for info in at.tabs[3].info)


def test_app_without_player_asks_for_one(db_path):
    seed(db_path, HISTORY)
    at = run_app()
    assert not at.exception
    assert player_box(at).value == ""
    assert any("SteamID64" in markdown.value for markdown in at.markdown)


def test_app_rejects_unrecognized_player(db_path):
    at = run_app()
    player_box(at).input("https://example.com/id/gaben").run()
    assert not at.exception and "no reconocido" in at.error[0].value


def test_app_accepts_steam_vanity_profile_input(db_path, monkeypatch):
    seed(db_path, HISTORY)
    resolved = []

    def resolve(value):
        resolved.append(value)
        return ACC

    monkeypatch.setattr(dt, "resolve_player_account_id", resolve)
    at = run_app()
    player_box(at).input("kev1").run()

    assert not at.exception
    assert resolved == ["kev1"]
    assert metrics(at)["Partidas"] == "3"


def test_app_filters_by_hero_and_period(db_path):
    seed(db_path, HISTORY)
    at = open_tab(run_app(ACC), 3)
    hero_filter = next(widget for widget in at.multiselect if widget.key == "hero-filter")
    hero_filter.select("Haze").run()
    assert metrics(at)["Partidas"] == "3"
    match_cards = [
        markdown.value
        for markdown in at.tabs[3].markdown
        if "partida-cabecera-heroe" in markdown.value
    ]
    assert len(match_cards) == 2
    hero_filter = next(widget for widget in at.multiselect if widget.key == "hero-filter")
    hero_filter.unselect("Haze").run()
    period_box = next(widget for widget in at.selectbox if widget.key == "period-days")
    period_box.select(7).run()  # los datos de prueba son viejos
    assert not at.exception and metrics(at)["Partidas"] == "3"
    assert any("No hay partidas" in info.value for info in at.tabs[3].info)


def test_app_sync_button_loads_matches(db_path, monkeypatch):
    def api(path, params=None, **_):
        return HISTORY if path.endswith("/match-history") else HEROES

    monkeypatch.setattr(dt, "http_get_json", api)
    at = run_app()
    player_box(at).input(str(ACC)).run()
    assert "No hay partidas" in at.info[0].value
    next(button for button in at.button if button.key == "sync-player").click().run()
    assert not at.exception
    assert "3 nuevas" in at.success[0].value
    assert metrics(at)["Partidas"] == "3"


def test_app_sync_error_is_shown_not_raised(db_path, monkeypatch):
    def api(path, params=None, **_):
        raise dt.ApiError("403: el jugador no comparte sus datos")

    monkeypatch.setattr(dt, "http_get_json", api)
    at = run_app()
    player_box(at).input(str(ACC)).run()
    next(button for button in at.button if button.key == "sync-player").click().run()
    assert not at.exception and "403" in at.error[0].value


def test_app_has_no_sidebar_and_no_database_field(db_path):
    seed(db_path, HISTORY)
    at = run_app(ACC)
    assert not at.exception
    assert len(at.sidebar.text_input) == 0 and len(at.sidebar.button) == 0 and len(at.sidebar.selectbox) == 0
    assert all("base de datos" not in w.label.lower() for w in at.text_input)
    assert metrics(at)["Partidas"] == "3"  # la base sale de DEADLOCK_DB, sin campo en pantalla
