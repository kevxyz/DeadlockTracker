"""Acceso a SQLite: reutiliza deadlock_tracker para esquema y lectura base.

Agrega WAL, indices por jugador/fecha/heroe/resultado y consultas paginadas
con filtros para la pantalla de historial.
"""
from __future__ import annotations

import json
import re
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
    """CREATE TABLE IF NOT EXISTS match_notes (
        account_id INTEGER NOT NULL,
        match_id INTEGER NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        tags TEXT NOT NULL DEFAULT '',
        updated_at INTEGER,
        PRIMARY KEY (account_id, match_id)
    )""",
    """CREATE TABLE IF NOT EXISTS saved_filters (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        payload TEXT NOT NULL,
        created_at INTEGER,
        UNIQUE (account_id, name)
    )""",
    """CREATE TABLE IF NOT EXISTS followed_players (
        account_id INTEGER NOT NULL,
        friend_id INTEGER NOT NULL,
        name TEXT NOT NULL DEFAULT '',
        created_at INTEGER,
        PRIMARY KEY (account_id, friend_id)
    )""",
    """CREATE TABLE IF NOT EXISTS match_items (
        account_id INTEGER NOT NULL,
        match_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        name TEXT NOT NULL DEFAULT '',
        cost INTEGER, slot TEXT,
        won INTEGER,
        PRIMARY KEY (account_id, match_id, item_id)
    )""",
)

RANK_TABLE = _PLAYER_TABLES[2]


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
    tag: str = ""

    def normalized(self) -> "MatchFilter":
        tag = re.sub(r"[^a-z0-9áéíóúñü _-]", "", (self.tag or "").strip().lower())[:24]
        return replace(
            self,
            result=self.result if self.result in ("all", "win", "loss") else "all",
            sort=self.sort if self.sort in SORTS else "date_desc",
            search=(self.search or "").strip()[:64],
            tag=tag,
        )

    def to_dict(self) -> dict:
        n = self.normalized()
        return {
            "hero_id": n.hero_id, "result": n.result,
            "mode": list(n.mode) if n.mode else None,
            "days": n.days, "search": n.search, "sort": n.sort, "tag": n.tag,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "MatchFilter":
        data = data if isinstance(data, dict) else {}
        mode = data.get("mode")
        try:
            mode_t = (int(mode[0]), int(mode[1])) if isinstance(mode, (list, tuple)) and len(mode) == 2 else None
        except (TypeError, ValueError):
            mode_t = None
        hero = data.get("hero_id")
        try:
            hero_id = int(hero) if hero is not None else None
        except (TypeError, ValueError):
            hero_id = None
        return cls(
            hero_id=hero_id,
            result=str(data.get("result") or "all"),
            mode=mode_t,
            days=data.get("days") if isinstance(data.get("days"), int) else None,
            search=str(data.get("search") or ""),
            sort=str(data.get("sort") or "date_desc"),
            tag=str(data.get("tag") or ""),
        ).normalized()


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
    if f.tag:
        clauses.append(
            "EXISTS (SELECT 1 FROM match_notes mn WHERE mn.account_id = m.account_id "
            "AND mn.match_id = m.match_id AND ',' || mn.tags || ',' LIKE ?)"
        )
        args.append(f"%,{f.tag},%")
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


# ------------------------------------------------------- notas, filtros, amigos, objetos
def normalize_tags(tags: Any) -> list[str]:
    """Etiquetas limpias: minusculas, sin comas, unicas, maximo 8 de 24 caracteres."""
    if isinstance(tags, str):
        raw = tags.split(",")
    elif isinstance(tags, (list, tuple, set)):
        raw = [str(t) for t in tags]
    else:
        raw = []
    out: list[str] = []
    for item in raw:
        clean = re.sub(r"[^a-z0-9áéíóúñü _-]", "", str(item).strip().lower())
        clean = " ".join(clean.split())[:24]
        if clean and clean not in out:
            out.append(clean)
        if len(out) >= 8:
            break
    return out


def get_match_note(conn: sqlite3.Connection, account_id: int, match_id: int) -> dict:
    """Nota y etiquetas de una partida (listas vacias si no hay)."""
    row = conn.execute(
        "SELECT note, tags FROM match_notes WHERE account_id = ? AND match_id = ?",
        (int(account_id), int(match_id)),
    ).fetchone()
    if row is None:
        return {"note": "", "tags": []}
    tags = [t for t in str(row["tags"] or "").split(",") if t]
    return {"note": str(row["note"] or ""), "tags": tags}


def save_match_note(conn: sqlite3.Connection, account_id: int, match_id: int, note: str, tags: Any) -> dict:
    """Guarda nota (max 500) y etiquetas; si todo esta vacio, borra la fila."""
    clean_note = str(note or "").strip()[:500]
    clean_tags = normalize_tags(tags)
    if not clean_note and not clean_tags:
        with conn:
            conn.execute(
                "DELETE FROM match_notes WHERE account_id = ? AND match_id = ?",
                (int(account_id), int(match_id)),
            )
        return {"note": "", "tags": []}
    with conn:
        conn.execute(
            "INSERT INTO match_notes(account_id, match_id, note, tags, updated_at) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(account_id, match_id) DO UPDATE SET note=excluded.note, tags=excluded.tags, "
            "updated_at=excluded.updated_at",
            (int(account_id), int(match_id), clean_note, ",".join(clean_tags), int(time.time())),
        )
    return {"note": clean_note, "tags": clean_tags}


def match_tags(conn: sqlite3.Connection, account_id: int) -> list[tuple[str, int]]:
    """Etiquetas usadas por el jugador con su numero de partidas."""
    counts: dict[str, int] = {}
    for row in conn.execute("SELECT tags FROM match_notes WHERE account_id = ?", (int(account_id),)):
        for tag in str(row["tags"] or "").split(","):
            if tag:
                counts[tag] = counts.get(tag, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def match_notes_map(conn: sqlite3.Connection, account_id: int) -> dict[int, list[str]]:
    """Etiquetas por partida (solo partidas con al menos una etiqueta)."""
    out: dict[int, list[str]] = {}
    try:
        rows = conn.execute(
            "SELECT match_id, tags FROM match_notes WHERE account_id = ?",
            (int(account_id),),
        )
    except sqlite3.Error:
        return out
    for row in rows:
        tags = [t for t in str(row["tags"] or "").split(",") if t]
        if tags:
            out[int(row["match_id"])] = tags
    return out


def list_saved_filters(conn: sqlite3.Connection, account_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT id, name, payload FROM saved_filters WHERE account_id = ? ORDER BY name COLLATE NOCASE",
        (int(account_id),),
    )
    out = []
    for r in rows:
        try:
            payload = json.loads(r["payload"])
        except (TypeError, ValueError):
            payload = {}
        out.append({"id": int(r["id"]), "name": str(r["name"]), "filter": MatchFilter.from_dict(payload).to_dict()})
    return out


def save_filter(conn: sqlite3.Connection, account_id: int, name: str, payload: dict) -> dict:
    """Guarda (o reemplaza por nombre) un filtro del historial."""
    clean = " ".join(str(name or "").split())[:40]
    if not clean:
        raise ValueError("filter name is required")
    data = MatchFilter.from_dict(payload).to_dict()
    with conn:
        conn.execute(
            "INSERT INTO saved_filters(account_id, name, payload, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(account_id, name) DO UPDATE SET payload=excluded.payload, created_at=excluded.created_at",
            (int(account_id), clean, json.dumps(data, ensure_ascii=False), int(time.time())),
        )
    row = conn.execute(
        "SELECT id FROM saved_filters WHERE account_id = ? AND name = ?", (int(account_id), clean)
    ).fetchone()
    return {"id": int(row["id"]), "name": clean, "filter": data}


def delete_saved_filter(conn: sqlite3.Connection, account_id: int, filter_id: int) -> bool:
    with conn:
        cur = conn.execute(
            "DELETE FROM saved_filters WHERE account_id = ? AND id = ?",
            (int(account_id), int(filter_id)),
        )
    return cur.rowcount > 0


def list_friends(conn: sqlite3.Connection, account_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT f.friend_id, f.name, f.created_at FROM followed_players f "
        "WHERE f.account_id = ? ORDER BY f.created_at ASC, f.friend_id ASC",
        (int(account_id),),
    )
    out = []
    for r in rows:
        profile = player_profiles(conn, [int(r["friend_id"])]).get(int(r["friend_id"])) or {}
        name = profile.get("name") or r["name"] or f"#{int(r['friend_id'])}"
        out.append({
            "id": int(r["friend_id"]), "name": str(name),
            "avatar": str(profile.get("avatar_url") or ""),
            "addedAt": int(r["created_at"] or 0),
        })
    return out


def add_friend(conn: sqlite3.Connection, account_id: int, friend_id: int, name: str = "") -> dict:
    friend_id = int(friend_id)
    if friend_id <= 0 or friend_id == int(account_id):
        raise ValueError("invalid friend id")
    clean = str(name or "").strip()[:64]
    with conn:
        conn.execute(
            "INSERT INTO followed_players(account_id, friend_id, name, created_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(account_id, friend_id) DO UPDATE SET name=CASE WHEN excluded.name <> '' "
            "THEN excluded.name ELSE followed_players.name END",
            (int(account_id), friend_id, clean, int(time.time())),
        )
    return {"id": friend_id, "name": clean or f"#{friend_id}"}


def remove_friend(conn: sqlite3.Connection, account_id: int, friend_id: int) -> bool:
    with conn:
        cur = conn.execute(
            "DELETE FROM followed_players WHERE account_id = ? AND friend_id = ?",
            (int(account_id), int(friend_id)),
        )
    return cur.rowcount > 0


def save_match_items(conn: sqlite3.Connection, account_id: int, match_id: int, won: Any, items: list[dict]) -> int:
    """Guarda los objetos comprados en una partida (upsert por objeto)."""
    won_flag = 1 if won else (0 if won is not None else -1)
    rows = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        try:
            item_id = int(item.get("itemId") if item.get("itemId") is not None else item.get("item_id"))
        except (TypeError, ValueError):
            continue
        rows.append((
            int(account_id), int(match_id), item_id, str(item.get("name") or "")[:64],
            int(item.get("cost") or 0), str(item.get("slot") or ""), won_flag,
        ))
    if not rows:
        return 0
    with conn:
        conn.executemany(
            "INSERT INTO match_items(account_id, match_id, item_id, name, cost, slot, won) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(account_id, match_id, item_id) DO UPDATE SET name=excluded.name, cost=excluded.cost, "
            "slot=excluded.slot, won=excluded.won",
            rows,
        )
    return len(rows)


def item_rows(conn: sqlite3.Connection, account_id: int) -> list[dict]:
    try:
        rows = conn.execute(
            "SELECT match_id, item_id, name, cost, slot, won FROM match_items WHERE account_id = ?",
            (int(account_id),),
        )
        return [dict(r) for r in rows]
    except sqlite3.Error:
        return []
