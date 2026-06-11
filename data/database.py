"""Acceso a SQLite: reutiliza deadlock_tracker para esquema y lectura base.

Agrega WAL, indices por jugador/fecha/heroe/resultado y consultas paginadas
con filtros para la pantalla de historial.
"""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass, replace
from typing import Any

import deadlock_tracker as dt
from data.roster import team_no
from services.paths import find_db

PAGE_SIZE = 60

SORTS: dict[str, str] = {
    "date_desc": "m.start_time DESC, m.match_id DESC",
    "date_asc": "m.start_time ASC, m.match_id ASC",
    "kda": "((COALESCE(m.kills, 0) + COALESCE(m.assists, 0)) * 1.0 / MAX(COALESCE(m.deaths, 0), 1)) DESC, m.start_time DESC",
    "souls": "COALESCE(m.net_worth, 0) DESC, m.start_time DESC",
    "duration": "COALESCE(m.duration_s, 0) DESC, m.start_time DESC",
}

_INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_matches_account_time ON matches(account_id, start_time DESC)",
    "CREATE INDEX IF NOT EXISTS idx_matches_account_hero ON matches(account_id, hero_id)",
    "CREATE INDEX IF NOT EXISTS idx_matches_account_won ON matches(account_id, won)",
)

_PLAYER_TABLES = (
    """CREATE TABLE IF NOT EXISTS match_players (
        match_id INTEGER NOT NULL,
        account_id INTEGER NOT NULL,
        hero_id INTEGER,
        team INTEGER,
        kills INTEGER,
        deaths INTEGER,
        assists INTEGER,
        net_worth INTEGER,
        PRIMARY KEY (match_id, account_id)
    )""",
    """CREATE TABLE IF NOT EXISTS players (
        account_id INTEGER PRIMARY KEY,
        name TEXT,
        avatar_url TEXT,
        updated_at INTEGER
    )""",
    """CREATE TABLE IF NOT EXISTS rank_history (
        account_id INTEGER NOT NULL,
        match_id INTEGER NOT NULL,
        start_time INTEGER,
        badge INTEGER,
        delta INTEGER,
        PRIMARY KEY (account_id, match_id)
    )""",
)

RANK_TABLE = _PLAYER_TABLES[-1]


def ensure_rank_table(conn: sqlite3.Connection) -> None:
    """Crea la tabla de progreso de rango si falta (tambien para conexiones del nucleo)."""
    try:
        conn.execute(RANK_TABLE)
    except sqlite3.Error:
        pass


@dataclass(frozen=True)
class MatchFilter:
    """Filtros del historial. `mode` es (game_mode, match_mode)."""

    hero_id: int | None = None
    result: str = "all"  # all | win | loss
    mode: tuple[int, int] | None = None
    days: int | None = None
    search: str = ""
    sort: str = "date_desc"

    def normalized(self) -> "MatchFilter":
        return replace(
            self,
            result=self.result if self.result in ("all", "win", "loss") else "all",
            sort=self.sort if self.sort in SORTS else "date_desc",
            search=(self.search or "").strip()[:64],
        )


def connect(db_path: Any = None) -> sqlite3.Connection:
    """Conexion del hilo actual: esquema del nucleo, WAL e indices."""
    path = str(db_path) if db_path is not None else str(find_db())
    conn = dt.connect(path)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error:
        pass
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=4000")
    for ddl in _INDEXES:
        conn.execute(ddl)
    for ddl in _PLAYER_TABLES:
        conn.execute(ddl)
    conn.commit()
    return conn


def _where(account_id: int, f: MatchFilter, now: float | None) -> tuple[str, list[Any]]:
    clauses = ["m.account_id = ?"]
    args: list[Any] = [account_id]
    if f.hero_id is not None:
        clauses.append("m.hero_id = ?")
        args.append(int(f.hero_id))
    if f.result == "win":
        clauses.append("m.won = 1")
    elif f.result == "loss":
        clauses.append("m.won = 0")
    if f.mode is not None:
        clauses.append("m.game_mode = ? AND m.match_mode = ?")
        args.extend([int(f.mode[0]), int(f.mode[1])])
    if f.days:
        clauses.append("m.start_time >= ?")
        args.append(int((now if now is not None else time.time()) - int(f.days) * 86400))
    if f.search:
        escaped = f.search.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        like = f"%{escaped}%"
        clauses.append(
            "(LOWER(COALESCE(h.name, '')) LIKE ? ESCAPE '\\' "
            "OR CAST(m.match_id AS TEXT) LIKE ? ESCAPE '\\' "
            "OR EXISTS (SELECT 1 FROM match_players mp LEFT JOIN players p ON p.account_id = mp.account_id "
            "WHERE mp.match_id = m.match_id AND LOWER(COALESCE(p.name, '')) LIKE ? ESCAPE '\\'))"
        )
        args.extend([like, like, like])
    return " AND ".join(clauses), args


def count_matches(conn: sqlite3.Connection, account_id: int, f: MatchFilter | None = None, now: float | None = None) -> int:
    f = (f or MatchFilter()).normalized()
    where, args = _where(account_id, f, now)
    sql = (
        "SELECT COUNT(*) FROM matches m LEFT JOIN heroes h ON h.id = m.hero_id WHERE " + where
    )
    return int(conn.execute(sql, args).fetchone()[0])


def page_matches(
    conn: sqlite3.Connection,
    account_id: int,
    f: MatchFilter,
    offset: int,
    limit: int = PAGE_SIZE,
    now: float | None = None,
) -> list[dict]:
    """Una pagina de partidas (mas nuevas primero) con el nombre del heroe."""
    f = f.normalized()
    where, args = _where(account_id, f, now)
    sql = (
        "SELECT m.*, h.name AS hero_name FROM matches m "
        "LEFT JOIN heroes h ON h.id = m.hero_id "
        f"WHERE {where} ORDER BY {SORTS[f.sort]} LIMIT ? OFFSET ?"
    )
    args.extend([int(limit), int(offset)])
    return [dict(row) for row in conn.execute(sql, args)]


def match_row(conn: sqlite3.Connection, account_id: int, match_id: int) -> dict | None:
    row = conn.execute(
        "SELECT m.*, h.name AS hero_name FROM matches m LEFT JOIN heroes h ON h.id = m.hero_id "
        "WHERE m.account_id = ? AND m.match_id = ?",
        (account_id, int(match_id)),
    ).fetchone()
    return dict(row) if row else None


def available_modes(conn: sqlite3.Connection, account_id: int) -> list[tuple[int, int, int]]:
    """(game_mode, match_mode, partidas) ordenado por partidas."""
    rows = conn.execute(
        "SELECT game_mode, match_mode, COUNT(*) AS n FROM matches WHERE account_id = ? "
        "GROUP BY game_mode, match_mode ORDER BY n DESC",
        (account_id,),
    )
    return [(r["game_mode"], r["match_mode"], int(r["n"])) for r in rows]


def hero_counts(conn: sqlite3.Connection, account_id: int) -> list[tuple[int, str, int]]:
    """(hero_id, nombre, partidas) de los heroes que el jugador uso."""
    rows = conn.execute(
        "SELECT m.hero_id AS hero_id, COALESCE(h.name, 'Hero ' || m.hero_id) AS name, COUNT(*) AS n "
        "FROM matches m LEFT JOIN heroes h ON h.id = m.hero_id "
        "WHERE m.account_id = ? AND m.hero_id IS NOT NULL "
        "GROUP BY m.hero_id ORDER BY n DESC, name ASC",
        (account_id,),
    )
    return [(int(r["hero_id"]), r["name"], int(r["n"])) for r in rows]


def player_account(conn: sqlite3.Connection, preferred: int | None = None) -> int | None:
    """Jugador activo: el pedido, el guardado en meta o el primero con partidas."""
    if preferred is not None:
        return int(preferred)
    saved = dt.default_player(conn)
    if saved is not None:
        return int(saved)
    row = conn.execute(
        "SELECT account_id FROM matches GROUP BY account_id ORDER BY COUNT(*) DESC LIMIT 1"
    ).fetchone()
    return int(row[0]) if row else None


def all_rows(conn: sqlite3.Connection, account_id: int) -> list[dict]:
    """Todas las partidas del jugador, de la mas nueva a la mas vieja (nucleo)."""
    return dt.load_matches(conn, account_id)


def heroes_map(conn: sqlite3.Connection) -> dict:
    return dt.hero_names(conn)


# ------------------------------------------------------- jugadores de partidas
def save_match_players(conn: sqlite3.Connection, match_id: int, players: list[dict]) -> None:
    """Guarda la plantilla de una partida (12 jugadores) en la base local."""
    rows = [
        (
            int(match_id), int(p["account_id"]), p.get("hero_id"), team_no(p.get("team")),
            p.get("kills"), p.get("deaths"), p.get("assists"), p.get("net_worth"),
        )
        for p in players
        if isinstance(p, dict) and isinstance(p.get("account_id"), int) and p["account_id"] > 0
    ]
    if not rows:
        return
    with conn:
        conn.executemany(
            "INSERT INTO match_players(match_id, account_id, hero_id, team, kills, deaths, assists, net_worth) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(match_id, account_id) DO UPDATE SET hero_id=excluded.hero_id, team=excluded.team, "
            "kills=excluded.kills, deaths=excluded.deaths, assists=excluded.assists, net_worth=excluded.net_worth",
            rows,
        )


def match_players_rows(conn: sqlite3.Connection, match_ids: list[int]) -> dict[int, list[dict]]:
    """Filas de match_players agrupadas por partida (solo las pedidas)."""
    ids = [int(m) for m in match_ids]
    out: dict[int, list[dict]] = {}
    for start in range(0, len(ids), 400):
        batch = ids[start:start + 400]
        marks = ",".join("?" for _ in batch)
        for row in conn.execute(
            f"SELECT match_id, account_id, hero_id, team, kills, deaths, assists, net_worth "
            f"FROM match_players WHERE match_id IN ({marks})",
            batch,
        ):
            item = dict(row)
            out.setdefault(int(item["match_id"]), []).append(item)
    return out


def matches_without_players(conn: sqlite3.Connection, match_ids: list[int]) -> list[int]:
    """Ids de partidas que todavia no tienen plantilla guardada."""
    have = set(match_players_rows(conn, match_ids))
    return [int(m) for m in match_ids if int(m) not in have]


def player_profiles(conn: sqlite3.Connection, account_ids: list[int]) -> dict[int, dict]:
    """Perfiles (nombre, avatar) guardados para las cuentas pedidas."""
    ids = list({int(a) for a in account_ids if int(a) > 0})
    out: dict[int, dict] = {}
    for start in range(0, len(ids), 400):
        batch = ids[start:start + 400]
        marks = ",".join("?" for _ in batch)
        for row in conn.execute(
            f"SELECT account_id, name, avatar_url, updated_at FROM players WHERE account_id IN ({marks})",
            batch,
        ):
            item = dict(row)
            out[int(item["account_id"])] = item
    return out


def rank_history_rows(conn: sqlite3.Connection, account_id: int) -> list[dict]:
    """Progreso de rango guardado por partida (solo partidas con badge)."""
    ensure_rank_table(conn)
    try:
        rows = conn.execute(
            "SELECT match_id, start_time, badge, delta FROM rank_history "
            "WHERE account_id = ? ORDER BY start_time ASC, match_id ASC",
            (int(account_id),),
        )
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []


def save_player_profiles(conn: sqlite3.Connection, profiles: dict[int, dict]) -> None:
    """Upsert de perfiles de Steam (nombre y URL de avatar)."""
    rows = [
        (int(acc), str(p.get("name") or "")[:64], str(p.get("avatar_url") or ""), int(time.time()))
        for acc, p in profiles.items()
        if int(acc) > 0
    ]
    if not rows:
        return
    with conn:
        conn.executemany(
            "INSERT INTO players(account_id, name, avatar_url, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(account_id) DO UPDATE SET name=excluded.name, avatar_url=excluded.avatar_url, "
            "updated_at=excluded.updated_at",
            rows,
        )
