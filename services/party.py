"""Estadisticas de equipo (party): compañeros frecuentes, win rate juntos y sinergia."""
from __future__ import annotations

import sqlite3
from typing import Any

import deadlock_tracker as dt


def _name(conn: sqlite3.Connection, account_id: int) -> str:
    row = conn.execute(
        "SELECT name FROM players WHERE account_id = ?", (int(account_id),)
    ).fetchone()
    if row and row["name"]:
        return str(row["name"])
    return f"#{int(account_id)}"


def party_stats(conn: sqlite3.Connection, account_id: int, limit: int = 8) -> list[dict[str, Any]]:
    """Compañeros de equipo más frecuentes con win rate juntos y sinergia.

    Sinergia = win rate juntos - win rate general del jugador (en puntos porcentuales).
    """
    account_id = int(account_id)
    total_matches = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE account_id = ? AND won IS NOT NULL",
        (account_id,),
    ).fetchone()["n"] or 0
    total_wins = conn.execute(
        "SELECT COUNT(*) AS n FROM matches WHERE account_id = ? AND won = 1",
        (account_id,),
    ).fetchone()["n"] or 0
    overall_wr = (total_wins / total_matches) if total_matches else 0.0

    sql = (
        "SELECT m.match_id, m.won, m.start_time, mp.account_id AS teammate_id "
        "FROM matches m "
        "JOIN match_players me ON me.match_id = m.match_id AND me.account_id = m.account_id "
        "JOIN match_players mp ON mp.match_id = m.match_id AND mp.account_id <> m.account_id "
        "WHERE m.account_id = ? AND m.won IS NOT NULL "
        "  AND me.team IS NOT NULL AND mp.team = me.team"
    )
    agg: dict[int, dict[str, Any]] = {}
    for r in conn.execute(sql, (account_id,)):
        tid = int(r["teammate_id"])
        item = agg.setdefault(tid, {"accountId": tid, "games": 0, "wins": 0, "lastPlayed": 0})
        item["games"] += 1
        if r["won"] == 1:
            item["wins"] += 1
        ts = r["start_time"] or 0
        if ts > item["lastPlayed"]:
            item["lastPlayed"] = ts

    result = []
    for tid, item in agg.items():
        games = item["games"]
        wins = item["wins"]
        wr = wins / games if games else 0.0
        item["name"] = _name(conn, tid)
        item["winRate"] = round(wr, 3)
        item["synergy"] = round((wr - overall_wr) * 100, 1)
        item["lastPlayedText"] = dt.fmt_ts(item["lastPlayed"]) if item["lastPlayed"] else "—"
        result.append(item)

    result.sort(key=lambda x: (-x["games"], -x["wins"]))
    return result[: int(limit)]


# alias para compatibilidad con tests/integraciones
teammate_stats = party_stats
team_stats = party_stats
teammates = party_stats


def party_summary(conn: sqlite3.Connection, account_id: int, limit: int = 8) -> list[dict[str, Any]]:
    return party_stats(conn, account_id, limit=limit)
