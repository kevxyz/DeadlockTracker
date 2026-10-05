"""Tests offline (pytest). Correr con: python -m pytest -q"""
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import pytest  # solo para asserts y fixtures

import deadlock_tracker as dt

ACC = 22202  # SteamID64 76561197960287930


def entry(match_id, team, result, k, d, a, hero=1, start=1_700_000_000, **extra):
    e = {
        "match_id": match_id, "hero_id": hero, "start_time": start,
        "player_team": team, "match_result": result,
        "player_kills": k, "player_deaths": d, "player_assists": a,
        "denies": 5, "last_hits": 100, "net_worth": 20_000,
        "match_duration_s": 1800, "abandoned_time_s": 0,
    }
    e.update(extra)
    return e


# más nueva primero: W (6/4/12), L (2/8/3), W (10/2/5)
HISTORY = [
    entry(103, 0, 0, 6, 4, 12, start=1_700_003_000),
    entry(102, 1, 0, 2, 8, 3, start=1_700_002_000, hero=2),
    entry(101, 0, 0, 10, 2, 5, start=1_700_001_000),
]
HEROES = [{"id": 1, "name": "Haze"}, {"id": 2, "name": "Abrams"}]


def fake_fetch(history, heroes=HEROES):
    def fetch(path, params=None):
        if path == f"/v1/players/{ACC}/match-history":
            return history
        if path == "/v1/assets/heroes":
            return heroes
        raise AssertionError(f"pedido inesperado: {path}")
    return fetch


@pytest.fixture
def conn(tmp_path):
    c = dt.connect(str(tmp_path / "t.db"))
    yield c
    c.close()


@pytest.mark.parametrize("value", [
    76561197960287930, "76561197960287930", "22202", 22202, "[U:1:22202]",
    "https://steamcommunity.com/profiles/76561197960287930",
])
def test_to_account_id(value):
    assert dt.to_account_id(value) == ACC


@pytest.mark.parametrize("value", ["https://steamcommunity.com/id/gaben", "abc", ""])
def test_to_account_id_rejects_garbage(value):
    with pytest.raises(ValueError):
        dt.to_account_id(value)


def test_resolve_player_account_id_supports_steam_vanity_urls(monkeypatch):
    seen = {}
    payload = f"<profile><steamID64>{ACC + dt.STEAM64_OFFSET}</steamID64></profile>".encode()

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, size):
            assert size == 1_000_001
            return payload

    def open_profile(req, timeout):
        seen["url"] = req.full_url
        seen["timeout"] = timeout
        return Response()

    monkeypatch.setattr(dt.urllib.request, "urlopen", open_profile)
    assert dt.resolve_player_account_id("kev1") == ACC
    assert dt.resolve_player_account_id("/id/kev1") == ACC
    assert dt.resolve_player_account_id("https://steamcommunity.com/id/kev1/") == ACC
    assert seen == {
        "url": "https://steamcommunity.com/id/kev1/?xml=1",
        "timeout": 5,
    }


def test_resolve_player_account_id_does_not_fetch_untrusted_urls(monkeypatch):
    def unexpected_request(*_args, **_kwargs):
        raise AssertionError("untrusted URLs must not be fetched")

    monkeypatch.setattr(dt.urllib.request, "urlopen", unexpected_request)
    with pytest.raises(ValueError):
        dt.resolve_player_account_id("https://example.com/id/kev1")


def test_steam_openid_login_url_contains_openid_setup_parameters():
    return_to = "https://deadlocktracker.streamlit.app/?steam_state=state-value"
    values = parse_qs(urlparse(dt.steam_openid_login_url(
        return_to,
        "https://deadlocktracker.streamlit.app/",
    )).query)
    assert urlparse(dt.steam_openid_login_url(return_to, "https://deadlocktracker.streamlit.app/")).netloc == (
        "steamcommunity.com"
    )
    assert values["openid.mode"] == ["checkid_setup"]
    assert values["openid.return_to"] == [return_to]
    assert values["openid.realm"] == ["https://deadlocktracker.streamlit.app/"]
    assert values["openid.identity"] == [dt.STEAM_OPENID_IDENTIFIER]


def test_verify_steam_openid_response_asks_steam_to_validate_signature(monkeypatch):
    return_to = "https://deadlocktracker.streamlit.app/?steam_state=state-value"
    params = {
        "steam_state": "state-value",
        "openid.ns": dt.STEAM_OPENID_NAMESPACE,
        "openid.mode": "id_res",
        "openid.op_endpoint": dt.STEAM_OPENID_ENDPOINT,
        "openid.claimed_id": f"https://steamcommunity.com/openid/id/{ACC + dt.STEAM64_OFFSET}",
        "openid.identity": f"https://steamcommunity.com/openid/id/{ACC + dt.STEAM64_OFFSET}",
        "openid.return_to": return_to,
        "openid.response_nonce": "2026-12-09T01:00:00Znonce",
        "openid.assoc_handle": "handle",
        "openid.signed": "op_endpoint,claimed_id,identity,return_to,response_nonce,assoc_handle",
        "openid.sig": "steam-signature",
    }

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, size):
            assert size == 4096
            return b"is_valid:true\n"

    def verify(req, timeout):
        assert req.full_url == dt.STEAM_OPENID_ENDPOINT
        assert timeout == 8
        body = parse_qs(req.data.decode("utf-8"))
        assert body["openid.mode"] == ["check_authentication"]
        assert body["openid.sig"] == ["steam-signature"]
        return Response()

    monkeypatch.setattr(dt.urllib.request, "urlopen", verify)
    assert dt.verify_steam_openid_response(params, return_to) == ACC


def test_verify_steam_openid_response_rejects_wrong_return_url():
    with pytest.raises(dt.SteamProfileError, match="pending request"):
        dt.verify_steam_openid_response(
            {"openid.mode": "id_res"},
            "https://deadlocktracker.streamlit.app/?steam_state=expected",
        )


def test_fetch_steam_profile_parses_public_name_and_avatar(monkeypatch):
    seen = {}
    payload = (
        b"<profile><steamID>Test Player</steamID>"
        b"<avatarFull>https://avatars.steamstatic.com/avatar_full.jpg</avatarFull></profile>"
    )

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, size):
            assert size == 1_000_001
            return payload

    def open_profile(req, timeout):
        seen["url"] = req.full_url
        seen["timeout"] = timeout
        return Response()

    monkeypatch.setattr(dt.urllib.request, "urlopen", open_profile)
    assert dt.fetch_steam_profile(ACC) == {
        "name": "Test Player",
        "avatar_url": "https://avatars.steamstatic.com/avatar_full.jpg",
    }
    assert seen == {
        "url": "https://steamcommunity.com/profiles/76561197960287930/?xml=1",
        "timeout": 3,
    }


def test_fetch_steam_profile_rejects_private_profiles(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, _):
            return b"<profile><error>private</error></profile>"

    monkeypatch.setattr(dt.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())
    with pytest.raises(dt.SteamProfileError, match="private or unavailable"):
        dt.fetch_steam_profile(ACC)


def test_fetch_steam_profiles_parses_public_players(monkeypatch):
    seen = {}
    payload = json.dumps({
        "response": {
            "players": [{
                "steamid": str(ACC + dt.STEAM64_OFFSET),
                "personaname": "Test Player",
                "avatarfull": "https://avatars.steamstatic.com/avatar_full.jpg",
            }]
        }
    }).encode()

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, size):
            assert size == 1_000_001
            return payload

    def open_profiles(req, timeout):
        seen["params"] = parse_qs(urlparse(req.full_url).query)
        seen["timeout"] = timeout
        return Response()

    monkeypatch.setattr(dt.urllib.request, "urlopen", open_profiles)
    assert dt.fetch_steam_profiles([ACC], "test-api-key") == {
        ACC: {
            "name": "Test Player",
            "avatar_url": "https://avatars.steamstatic.com/avatar_full.jpg",
        }
    }
    assert seen == {
        "params": {
            "key": ["test-api-key"],
            "steamids": [str(ACC + dt.STEAM64_OFFSET)],
        },
        "timeout": 8,
    }


def test_fetch_steam_profiles_does_not_expose_api_key_on_http_error(monkeypatch):
    def reject_request(req, timeout):
        raise dt.urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    monkeypatch.setattr(dt.urllib.request, "urlopen", reject_request)
    with pytest.raises(dt.SteamProfileError, match="HTTP 403") as error:
        dt.fetch_steam_profiles([ACC], "test-api-key")
    assert "test-api-key" not in str(error.value)


def test_fetch_steam_profiles_rejects_boolean_account_ids():
    with pytest.raises(ValueError, match="non-negative integers"):
        dt.fetch_steam_profiles([True], "test-api-key")


def test_win_is_player_team_equals_match_result():
    assert dt.parse_entry(ACC, entry(1, 0, 0, 1, 1, 1))["won"] == 1
    assert dt.parse_entry(ACC, entry(1, 1, 0, 1, 1, 1))["won"] == 0
    assert dt.parse_entry(ACC, entry(1, None, 0, 1, 1, 1))["won"] is None


def test_streak():
    assert dt.streak([{"won": 1}, {"won": 1}, {"won": 0}]) == ("W", 2)
    assert dt.streak([{"won": 0}, {"won": 1}]) == ("L", 1)
    assert dt.streak([]) == (None, 0)


def test_summarize(conn):
    dt.sync_player(conn, ACC, fake_fetch(HISTORY))
    s = dt.summarize(dt.load_matches(conn, ACC))
    assert (s["matches"], s["wins"], s["losses"]) == (3, 2, 1)
    assert s["win_rate"] == pytest.approx(2 / 3)
    assert s["kda"] == pytest.approx((18 + 20) / 14)  # (K+A)/D sobre totales
    assert s["avg_kills"] == pytest.approx(6.0)
    assert s["streak"] == ("W", 1)
    assert s["form"] == "WLW"
    assert (s["first_ts"], s["last_ts"]) == (1_700_001_000, 1_700_003_000)


def test_kda_with_zero_deaths_does_not_divide_by_zero(conn):
    dt.sync_player(conn, ACC, fake_fetch([entry(1, 0, 0, 5, 0, 5)]))
    assert dt.summarize(dt.load_matches(conn, ACC))["kda"] == pytest.approx(10.0)


def test_missing_fields_are_tolerated(conn):
    sparse = {"match_id": 7, "hero_id": 1}  # la API puede mandar campos null/ausentes
    dt.sync_player(conn, ACC, fake_fetch([sparse]))
    s = dt.summarize(dt.load_matches(conn, ACC))
    assert s["matches"] == 1 and s["win_rate"] is None and s["avg_kills"] is None


def test_fetch_hero_catalog_returns_trusted_visuals():
    heroes = [
        {
            "id": 1,
            "name": "Haze",
            "images": {
                "icon_hero_card_webp": "https://assets-bucket.deadlock-api.com/images/haze.webp",
                "hero_card_critical_webp": "https://assets-bucket.deadlock-api.com/images/haze_critical.webp",
                "hero_card_gloat_webp": "https://assets-bucket.deadlock-api.com/images/haze_gloat.webp",
                "name_image": "https://assets-bucket.deadlock-api.com/icons/haze.svg",
            },
        },
        {
            "id": 2,
            "name": "Abrams",
            "images": {
                "icon_hero_card_webp": "https://evil.example/abrams.webp",
                "name_image": "http://assets-bucket.deadlock-api.com/abrams.svg",
            },
        },
    ]
    names, visuals = dt.fetch_hero_catalog(lambda *_args: heroes)
    assert names == {1: "Haze", 2: "Abrams"}
    assert visuals[1] == {
        "portrait_url": "https://assets-bucket.deadlock-api.com/images/haze.webp",
        "critical_portrait_url": "https://assets-bucket.deadlock-api.com/images/haze_critical.webp",
        "gloat_portrait_url": "https://assets-bucket.deadlock-api.com/images/haze_gloat.webp",
        "name_image_url": "https://assets-bucket.deadlock-api.com/icons/haze.svg",
    }
    assert visuals[2] == {
        "portrait_url": None,
        "critical_portrait_url": None,
        "gloat_portrait_url": None,
        "name_image_url": None,
    }


def test_fetch_match_metadata_requests_filtered_player_items():
    seen = {}

    def fetch(path, params):
        seen["path"], seen["params"] = path, params
        return [{"match_id": 101}]

    assert dt.fetch_match_metadata(ACC, [101, 102], fetch) == [{"match_id": 101}]
    assert seen == {
        "path": "/v1/matches/metadata",
        "params": {
            "match_ids": "101,102",
            "account_ids": str(ACC),
            "only_filtered_players": "true",
            "include_player_items": "true",
            "limit": "2",
        },
    }
    with pytest.raises(ValueError, match="entre 1 y 1000"):
        dt.fetch_match_metadata(ACC, [], fetch)


def test_fetch_match_details_requests_full_rosters_and_mvp_ranks():
    seen = {}

    def fetch(path, params):
        seen["path"], seen["params"] = path, params
        return [{"match_id": 101, "players": []}]

    assert dt.fetch_match_details([101, 102], fetch) == [{"match_id": 101, "players": []}]
    assert seen == {
        "path": "/v1/matches/metadata",
        "params": {
            "match_ids": "101,102",
            "include_info": "true",
            "include_player_info": "true",
            "include_player_kda": "true",
            "include_player_stats": "false",
            "include_player_final_stats": "true",
            "extra_player_columns": "mvp_rank",
            "limit": "2",
        },
    }
    with pytest.raises(ValueError, match="entre 1 y 1000"):
        dt.fetch_match_details([], fetch)


def test_fetch_match_details_can_request_timeline_without_duplicate_final_stats():
    seen = {}

    def fetch(path, params):
        seen["path"], seen["params"] = path, params
        return []

    dt.fetch_match_details(
        [101],
        fetch,
        include_player_stats=True,
        include_player_final_stats=False,
    )
    assert seen["params"]["include_player_stats"] == "true"
    assert seen["params"]["include_player_final_stats"] == "false"


def test_fetch_match_details_can_request_roster_without_full_player_stats():
    seen = {}

    def fetch(_path, params):
        seen.update(params)
        return []

    dt.fetch_match_details(
        [101],
        fetch,
        include_player_kda=False,
        include_player_final_stats=False,
    )
    assert seen["include_player_info"] == "true"
    assert seen["include_player_kda"] == "false"
    assert seen["include_player_stats"] == "false"
    assert seen["include_player_final_stats"] == "false"


def test_fetch_item_catalog_includes_only_purchase_upgrades():
    data = [
        {
            "type": "upgrade",
            "id": 101,
            "name": "Sprint Boots",
            "image_webp": "https://assets-bucket.deadlock-api.com/upgrades/101.webp",
            "shop_image_webp": "https://assets-bucket.deadlock-api.com/items/101.webp",
        },
        {"type": "ability", "id": 102, "name": "Dash"},
        {"type": "upgrade", "id": 103, "name": "Mystic Burst", "image": "https://assets-bucket.deadlock-api.com/items/103.png"},
        {
            "type": "upgrade",
            "id": 104,
            "name": "Fallback Item",
            "shop_image": "https://assets-bucket.deadlock-api.com/items/104.png",
            "image_webp": "https://assets-bucket.deadlock-api.com/upgrades/104.webp",
        },
    ]
    assert dt.fetch_item_catalog(lambda *_args: data) == {
        101: {"name": "Sprint Boots", "image_url": "https://assets-bucket.deadlock-api.com/items/101.webp"},
        103: {"name": "Mystic Burst", "image_url": "https://assets-bucket.deadlock-api.com/items/103.png"},
        104: {"name": "Fallback Item", "image_url": "https://assets-bucket.deadlock-api.com/items/104.png"},
    }


def test_fetch_wiki_item_icons_uses_trusted_thumbnail_urls(monkeypatch):
    seen = {}
    payload = {
        "query": {
            "pages": {
                "1": {
                    "title": "File:Active Reload.png",
                    "imageinfo": [{
                        "thumburl": "https://cdn.deadlock.wiki/thumb/a/Active_Reload.png/128px-Active_Reload.png"
                    }],
                },
                "2": {
                    "title": "File:Bullet Resist Shredder.png",
                    "imageinfo": [{"thumburl": "https://cdn.deadlock.wiki.attacker.test/icon.png"}],
                },
            }
        }
    }

    def open_wiki(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(dt.urllib.request, "urlopen", open_wiki)
    icons = dt.fetch_wiki_item_icons(["Active Reload", "Bullet Resist Shredder"])
    assert icons == {
        "Active Reload": "https://cdn.deadlock.wiki/thumb/a/Active_Reload.png/128px-Active_Reload.png"
    }
    query = parse_qs(urlparse(seen["url"]).query)
    assert query["titles"] == ["File:Active Reload.png|File:Bullet Resist Shredder.png"]
    assert seen["timeout"] == 10


def test_fetch_wiki_hero_images_resolves_page_thumbnails_from_trusted_host(monkeypatch):
    seen = {}
    payload = {
        "query": {
            "pages": {
                "1": {
                    "title": "Haze",
                    "thumbnail": {
                        "source": "https://cdn.deadlock.wiki/images/Haze.jpg",
                    },
                },
                "2": {
                    "title": "Mo & Krill",
                    "thumbnail": {
                        "source": "https://cdn.deadlock.wiki.attacker.test/hero.jpg",
                    },
                },
            }
        }
    }

    def open_wiki(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return io.BytesIO(json.dumps(payload).encode())

    monkeypatch.setattr(dt.urllib.request, "urlopen", open_wiki)
    images = dt.fetch_wiki_hero_images(["Haze", "Mo & Krill", "Haze"])
    assert images == {"Haze": "https://cdn.deadlock.wiki/images/Haze.jpg"}
    query = parse_qs(urlparse(seen["url"]).query)
    assert query["titles"] == ["Haze|Mo & Krill"]
    assert query["prop"] == ["pageimages"] and query["pithumbsize"] == ["640"]
    assert seen["timeout"] == 10


def test_sync_is_idempotent_and_refreshes_changes(conn):
    hist = list(HISTORY)
    fetch = fake_fetch(hist)
    _, n_api, new = dt.sync_player(conn, str(ACC), fetch)
    assert (n_api, sorted(new)) == (3, [101, 102, 103])
    _, _, new = dt.sync_player(conn, str(ACC), fetch)
    assert new == [] and dt.count_matches(conn, ACC) == 3
    hist[0] = entry(103, 0, 0, 7, 4, 12, start=1_700_003_000)  # la API corrige un dato
    dt.sync_player(conn, str(ACC), fetch)
    assert conn.execute("SELECT kills FROM matches WHERE match_id=103").fetchone()["kills"] == 7
    assert dt.count_matches(conn, ACC) == 3


def test_by_hero(conn):
    dt.sync_player(conn, ACC, fake_fetch(HISTORY + [entry(104, 0, 0, 1, 1, 1, hero=99, start=1)]))
    heroes = dt.by_hero(dt.load_matches(conn, ACC), dt.hero_names(conn))
    # orden: más partidas primero; a igual cantidad, mayor win rate primero
    assert [h["hero"] for h in heroes] == ["Haze", "Hero 99", "Abrams"]
    assert [h["win_rate"] for h in heroes] == [1.0, 1.0, 0.0]


def test_days_filter(conn):
    now, day = 1_800_000_000, 86400
    hist = [entry(1, 0, 0, 1, 1, 1, start=now - day), entry(2, 0, 0, 1, 1, 1, start=now - 10 * day),
            entry(3, 0, 0, 1, 1, 1, start=now - 40 * day)]
    dt.sync_player(conn, ACC, fake_fetch(hist))
    assert [r["match_id"] for r in dt.load_matches(conn, ACC, days=30, now=now)] == [1, 2]
    assert len(dt.load_matches(conn, ACC)) == 3


def test_cli_end_to_end(tmp_path, capsys):
    db, fetch = str(tmp_path / "cli.db"), fake_fetch(HISTORY)
    assert dt.main(["--db", db, "sync", "76561197960287930"], fetch=fetch) == 0
    assert "3 nuevas" in capsys.readouterr().out
    assert dt.main(["--db", db, "stats"], fetch=fetch) == 0  # usa el último jugador sincronizado
    out = capsys.readouterr().out
    assert "66.7%" in out and "2W-1L" in out and "W L W" in out and "2.71" in out
    assert dt.main(["--db", db, "heroes"], fetch=fetch) == 0
    out = capsys.readouterr().out
    assert "Haze" in out and "Abrams" in out
    assert dt.main(["--db", db, "recent", "-n", "2"], fetch=fetch) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 + 2  # encabezado + separador + 2 partidas


def test_cli_without_data_or_player(tmp_path, capsys):
    db = str(tmp_path / "empty.db")
    assert dt.main(["--db", db, "stats"], fetch=fake_fetch([])) == 1  # sin jugador guardado
    assert "sync" in capsys.readouterr().err
    assert dt.main(["--db", db, "stats", "--player", str(ACC)], fetch=fake_fetch([])) == 0
    assert "No hay partidas" in capsys.readouterr().out


def test_cli_reports_api_errors(tmp_path, capsys):
    def boom(path, params=None):
        raise dt.ApiError("403: privado")
    assert dt.main(["--db", str(tmp_path / "e.db"), "sync", str(ACC)], fetch=boom) == 1
    assert "403" in capsys.readouterr().err


def test_hero_names_failure_is_not_fatal(tmp_path, capsys):
    def fetch(path, params=None):
        if path.endswith("/match-history"):
            return HISTORY
        raise dt.ApiError("503: ocupada")
    assert dt.main(["--db", str(tmp_path / "h.db"), "sync", str(ACC)], fetch=fetch) == 0
    assert "Aviso" in capsys.readouterr().err


def test_watch_prints_new_matches_and_stops_on_ctrl_c(tmp_path, capsys, monkeypatch):
    def stop(_seconds):
        raise KeyboardInterrupt
    monkeypatch.setattr(dt.time, "sleep", stop)
    assert dt.main(["--db", str(tmp_path / "w.db"), "watch", "--player", str(ACC)],
                   fetch=fake_fetch(HISTORY)) == 0
    out = capsys.readouterr().out
    assert "3 partida(s) nueva(s)" in out and "Haze" in out


# --- capa HTTP real contra un servidor local --------------------------------
def serve(handler_fn):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            handler_fn(self)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def reply(h, code, body=b"", headers=()):
    h.send_response(code)
    for k, v in headers:
        h.send_header(k, v)
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)


@pytest.fixture
def local_api(monkeypatch):
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    servers = []

    def start(handler_fn):
        server = serve(handler_fn)
        servers.append(server)
        monkeypatch.setattr(dt, "API_BASE", f"http://127.0.0.1:{server.server_port}")

    yield start
    for s in servers:
        s.shutdown()


def test_http_retries_429_and_sends_api_key(local_api):
    seen = []

    def handler(h):
        seen.append((h.path, h.headers.get("X-API-KEY")))
        if len(seen) == 1:
            reply(h, 429, headers=[("Retry-After", "0")])
        else:
            reply(h, 200, json.dumps([{"ok": True}]).encode(), [("Content-Type", "application/json")])

    local_api(handler)
    assert dt.http_get_json("/v1/x", {"a": "b"}, api_key="k") == [{"ok": True}]
    assert seen == [("/v1/x?a=b", "k"), ("/v1/x?a=b", "k")]


def test_http_403_is_not_retried_and_explains(local_api):
    calls = []

    def handler(h):
        calls.append(1)
        reply(h, 403)

    local_api(handler)
    with pytest.raises(dt.ApiError, match="403"):
        dt.http_get_json("/v1/x")
    assert len(calls) == 1


def test_http_invalid_json(local_api):
    local_api(lambda h: reply(h, 200, b"<html>no json</html>"))
    with pytest.raises(dt.ApiError, match="JSON"):
        dt.http_get_json("/v1/x")
