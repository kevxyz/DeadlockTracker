"""Comparativa con amigos usando las plantillas de partidas ya guardadas en la base local."""
from __future__ import annotations

import sqlite3
from typing import Any

import deadlock_tracker as dt
from services.i18n import tr


def _kda(k: int, d: int, a: int) -> float:
    return (k + a) / max(d, 1)


def compare_players(conn: sqlite3.Connection, account_id: int, friend_id: int) -> dict:
    """Estadisticas mias y del amigo en las partidas donde ambos aparecen.

    Usa `matches` + `match_players` (plantillas de 12 jugadores). Devuelve ceros si no
    hay partidas compartidas guardadas.
    """
    sql = (
        "SELECT m.match_id, m.won, m.player_team, m.start_time, "
        "me.kills AS my_k, me.deaths AS my_d, me.assists AS my_a, me.net_worth AS my_nw, "
        "fr.kills AS fr_k, fr.deaths AS fr_d, fr.assists AS fr_a, fr.net_worth AS fr_nw, "
        "me.team AS my_team, fr.team AS fr_team "
        "FROM matches m "
        "JOIN match_players me ON me.match_id = m.match_id AND me.account_id = m.account_id "
        "JOIN match_players fr ON fr.match_id = m.match_id AND fr.account_id = ? "
        "WHERE m.account_id = ? AND m.won IS NOT NULL "
        "ORDER BY m.start_time DESC, m.match_id DESC"
    )
    rows = [dict(r) for r in conn.execute(sql, (int(friend_id), int(account_id)))]
    my_wins = friend_wins = 0
    totals = {"my_k": 0, "my_d": 0, "my_a": 0, "my_nw": 0, "fr_k": 0, "fr_d": 0, "fr_a": 0, "fr_nw": 0}
    for r in rows:
        for key in totals:
            totals[key] += int(r.get(key) or 0)
        my_won = r.get("won") == 1
        if my_won:
            my_wins += 1
        same_team = r.get("my_team") == r.get("fr_team") if r.get("my_team") is not None and r.get("fr_team") is not None else None
        if same_team is True:
            friend_won = my_won
        elif same_team is False:
            friend_won = not my_won
        else:
            friend_won = False
        if friend_won:
            friend_wins += 1
    shared = len(rows)
    my_kda = _kda(totals["my_k"], totals["my_d"], totals["my_a"])
    fr_kda = _kda(totals["fr_k"], totals["fr_d"], totals["fr_a"])

    recent_shared = []
    for r in rows[:6]:
        same = r.get("my_team") == r.get("fr_team") if r.get("my_team") is not None and r.get("fr_team") is not None else None
        my_won = r.get("won") == 1
        friend_won = my_won if same is True else (not my_won if same is False else False)
        recent_shared.append({
            "matchId": int(r.get("match_id") or 0),
            "dateText": dt.fmt_ts(r.get("start_time")),
            "resultText": tr("V", "W") if my_won else tr("D", "L"),
            "friendResultText": tr("V", "W") if friend_won else tr("D", "L"),
            "myKdaText": f"{_kda(int(r.get('my_k') or 0), int(r.get('my_d') or 0), int(r.get('my_a') or 0)):.2f}",
            "friendKdaText": f"{_kda(int(r.get('fr_k') or 0), int(r.get('fr_d') or 0), int(r.get('fr_a') or 0)):.2f}",
            "sameTeam": bool(same) if same is not None else False,
        })

    return {
        "friendId": int(friend_id),
        "shared": shared,
        "myWins": my_wins, "friendWins": friend_wins,
        "myWinRate": round(my_wins / shared, 3) if shared else -1.0,
        "friendWinRate": round(friend_wins / shared, 3) if shared else -1.0,
        "myKda": round(my_kda, 2), "friendKda": round(fr_kda, 2),
        "myAvgKills": round(totals["my_k"] / shared, 1) if shared else 0.0,
        "friendAvgKills": round(totals["fr_k"] / shared, 1) if shared else 0.0,
        "myAvgDeaths": round(totals["my_d"] / shared, 1) if shared else 0.0,
        "friendAvgDeaths": round(totals["fr_d"] / shared, 1) if shared else 0.0,
        "myAvgSouls": round(totals["my_nw"] / shared) if shared else 0,
        "friendAvgSouls": round(totals["fr_nw"] / shared) if shared else 0,
        "headToHead": _head_to_head(rows),
        "lastSharedText": dt.fmt_ts(rows[0].get("start_time")) if rows else "—",
        "recentShared": recent_shared,
    }


def _head_to_head(rows: list[dict]) -> dict:
    """Victorias cuando estan en el mismo equipo y cuando estan en equipos rivales."""
    together_wins = together_games = rival_wins = rival_games = 0
    for r in rows:
        same = r.get("my_team") == r.get("fr_team") if r.get("my_team") is not None and r.get("fr_team") is not None else None
        my_won = r.get("won") == 1
        if same is None:
            continue
        if same:
            together_games += 1
            if my_won:
                together_wins += 1
        else:
            rival_games += 1
            if my_won:
                rival_wins += 1
    return {
        "togetherGames": together_games, "togetherWins": together_wins,
        "rivalGames": rival_games, "rivalWins": rival_wins,
    }


def friend_summary(conn: sqlite3.Connection, account_id: int, friend: dict[str, Any]) -> dict:
    """Fila lista para la lista de amigos (comparativa resumida)."""
    cmp = compare_players(conn, account_id, int(friend["id"]))
    return {**friend, **{
        "shared": cmp["shared"],
        "myWins": cmp["myWins"], "friendWins": cmp["friendWins"],
        "myWinRate": cmp["myWinRate"], "friendWinRate": cmp["friendWinRate"],
        "myWinRateText": f"{cmp['myWinRate'] * 100:.0f}%" if cmp["shared"] else "—",
        "friendWinRateText": f"{cmp['friendWinRate'] * 100:.0f}%" if cmp["shared"] else "—",
        "myKda": cmp["myKda"], "friendKda": cmp["friendKda"],
        "myKdaText": f"{cmp['myKda']:.2f}", "friendKdaText": f"{cmp['friendKda']:.2f}",
    }}
