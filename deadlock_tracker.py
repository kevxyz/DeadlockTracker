#!/usr/bin/env python3
"""Deadlock match tracker.

Baja el historial de un jugador desde la API comunitaria (api.deadlock-api.com),
lo acumula en SQLite y muestra estadísticas. Solo librería estándar.

    python deadlock_tracker.py sync <account_id | SteamID64 | [U:1:N] | URL /profiles/...>
    python deadlock_tracker.py stats  [--days 30]
    python deadlock_tracker.py heroes [--days 30] [--min-games 3]
    python deadlock_tracker.py recent [-n 15]
    python deadlock_tracker.py watch  [--interval 600]

Dashboard web (gráficos): streamlit run dashboard.py

Variables opcionales: DEADLOCK_API_KEY (más límite en la API) y DEADLOCK_DB (ruta del .db).

La API es comunitaria (no afiliada a Valve) y puede tener las partidas con demora
o incompletas; por eso cada sync las acumula en la base local.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

API_BASE = "https://api.deadlock-api.com"
STEAM64_OFFSET = 76561197960265728  # SteamID64 = account_id + offset


# ------------------------------------------------------------------ Steam IDs
def to_account_id(value) -> int:
    """Acepta account_id, SteamID64, [U:1:N] o URL steamcommunity.com/profiles/<steamid64>."""
    text = str(value).strip()
    m = re.search(r"steamcommunity\.com/profiles/(\d+)", text)
    if m:
        text = m.group(1)
    m = re.fullmatch(r"\[U:1:(\d+)\]", text)
    if m:
        return int(m.group(1))
    if text.isdigit():
        n = int(text)
        return n - STEAM64_OFFSET if n >= STEAM64_OFFSET else n
    raise ValueError(
        f"Jugador no reconocido: {value!r}. Formatos válidos: account_id, SteamID64, "
        "[U:1:N] o URL steamcommunity.com/profiles/<steamid64> (las URL /id/<nombre> no sirven)."
    )


# ------------------------------------------------------------------------ API
class ApiError(Exception):
    """Fallo al hablar con la API (red, HTTP o formato inesperado)."""


_HTTP_HINTS = {
    403: "403: el jugador no comparte sus datos (opt-out) o la API rechazó el pedido",
    404: "404: jugador o recurso no encontrado",
    429: "429: demasiados pedidos, esperar y reintentar",
    503: "503: la API está ocupada, reintentar más tarde",
    504: "504: la consulta tardó demasiado",
}


def _retry_after(err: urllib.error.HTTPError, attempt: int) -> int:
    try:
        return min(int(err.headers.get("Retry-After", "")), 60)
    except (TypeError, ValueError):
        return 2**attempt


def http_get_json(path, params=None, api_key=None, retries=3, timeout=30):
    """GET JSON con reintentos para 429/503 (respeta Retry-After) y errores de red."""
    url = API_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": "deadlock-tracker/0.1"}
    if api_key:
        headers["X-API-KEY"] = api_key
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code in (429, 503) and attempt < retries:
                time.sleep(_retry_after(err, attempt))
                continue
            raise ApiError(_HTTP_HINTS.get(err.code, f"HTTP {err.code}")) from err
        except (urllib.error.URLError, TimeoutError) as err:
            if attempt < retries:
                time.sleep(2**attempt)
                continue
            raise ApiError(f"error de red: {err}") from err
        except json.JSONDecodeError as err:
            raise ApiError("la respuesta no es JSON válido") from err


def default_fetch():
    """Cliente HTTP por defecto (usa DEADLOCK_API_KEY si está definida)."""
    return functools.partial(http_get_json, api_key=os.environ.get("DEADLOCK_API_KEY"))


def fetch_match_history(account_id: int, fetch) -> list:
    data = fetch(f"/v1/players/{account_id}/match-history")
    if not isinstance(data, list):
        raise ApiError("formato inesperado en match-history")
    return data


def fetch_heroes(fetch) -> dict:
    data = fetch("/v1/assets/heroes", {"only_active": "false"})
    if not isinstance(data, list):
        raise ApiError("formato inesperado en assets/heroes")
    return {h["id"]: h["name"] for h in data if isinstance(h, dict) and "id" in h and "name" in h}


def parse_entry(account_id: int, e: dict) -> dict:
    """Una entrada de match-history -> fila de la tabla. Victoria = player_team == match_result."""
    team, result = e.get("player_team"), e.get("match_result")
    return {
        "account_id": account_id,
        "match_id": e["match_id"],
        "hero_id": e.get("hero_id"),
        "hero_level": e.get("hero_level"),
        "start_time": e.get("start_time"),
        "game_mode": e.get("game_mode"),
        "match_mode": e.get("match_mode"),
        "player_team": team,
        "match_result": result,
        "won": None if team is None or result is None else int(team == result),
        "kills": e.get("player_kills"),
        "deaths": e.get("player_deaths"),
        "assists": e.get("player_assists"),
        "denies": e.get("denies"),
        "last_hits": e.get("last_hits"),
        "net_worth": e.get("net_worth"),
        "duration_s": e.get("match_duration_s"),
        "abandoned_time_s": e.get("abandoned_time_s"),
    }


# -------------------------------------------------------------------- Storage
COLUMNS = [
    "account_id", "match_id", "hero_id", "hero_level", "start_time", "game_mode",
    "match_mode", "player_team", "match_result", "won", "kills", "deaths", "assists",
    "denies", "last_hits", "net_worth", "duration_s", "abandoned_time_s",
]
_UPSERT = (
    f"INSERT INTO matches ({', '.join(COLUMNS)}) "
    f"VALUES ({', '.join(':' + c for c in COLUMNS)}) "
    "ON CONFLICT(account_id, match_id) DO UPDATE SET "
    + ", ".join(f"{c}=excluded.{c}" for c in COLUMNS if c not in ("account_id", "match_id"))
)


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS matches (
            account_id INTEGER NOT NULL, match_id INTEGER NOT NULL,
            hero_id INTEGER, hero_level INTEGER, start_time INTEGER,
            game_mode INTEGER, match_mode INTEGER,
            player_team INTEGER, match_result INTEGER, won INTEGER,
            kills INTEGER, deaths INTEGER, assists INTEGER,
            denies INTEGER, last_hits INTEGER, net_worth INTEGER,
            duration_s INTEGER, abandoned_time_s INTEGER,
            PRIMARY KEY (account_id, match_id)
        );
        CREATE TABLE IF NOT EXISTS heroes (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
        """
    )
    return conn


def save_matches(conn, rows: list) -> list:
    """Upsert de partidas; devuelve los match_id que no estaban guardados."""
    rows = list({r["match_id"]: r for r in rows}.values())
    if not rows:
        return []
    known = {
        r[0]
        for r in conn.execute(
            "SELECT match_id FROM matches WHERE account_id=?", (rows[0]["account_id"],)
        )
    }
    new_ids = [r["match_id"] for r in rows if r["match_id"] not in known]
    with conn:
        conn.executemany(_UPSERT, rows)
    return new_ids


def count_matches(conn, account_id: int) -> int:
    return conn.execute("SELECT COUNT(*) FROM matches WHERE account_id=?", (account_id,)).fetchone()[0]


def save_heroes(conn, names: dict) -> None:
    with conn:
        conn.executemany(
            "INSERT INTO heroes (id, name) VALUES (?, ?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name",
            names.items(),
        )


def hero_names(conn) -> dict:
    return {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM heroes")}


def set_default_player(conn, account_id: int) -> None:
    with conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('player', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(account_id),),
        )


def default_player(conn):
    row = conn.execute("SELECT value FROM meta WHERE key='player'").fetchone()
    return int(row[0]) if row else None


def load_matches(conn, account_id: int, days=None, now=None) -> list:
    """Partidas del jugador, de la más nueva a la más vieja (opcional: últimos N días)."""
    sql, args = "SELECT * FROM matches WHERE account_id=?", [account_id]
    if days:
        sql += " AND start_time >= ?"
        args.append(int((now if now is not None else time.time()) - days * 86400))
    sql += " ORDER BY start_time DESC, match_id DESC"
    return [dict(r) for r in conn.execute(sql, args)]


def sync_player(conn, player, fetch):
    """Baja el historial y lo guarda. Devuelve (account_id, partidas_en_api, ids_nuevos)."""
    account_id = to_account_id(player)
    data = fetch_match_history(account_id, fetch)
    rows = [
        parse_entry(account_id, e)
        for e in data
        if isinstance(e, dict) and e.get("match_id") is not None
    ]
    new_ids = save_matches(conn, rows)
    try:
        save_heroes(conn, fetch_heroes(fetch))
    except ApiError as err:
        print(f"Aviso: no se pudieron actualizar los nombres de héroes ({err})", file=sys.stderr)
    set_default_player(conn, account_id)
