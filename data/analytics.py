"""Calculos puros para las pantallas (sin Qt): resumen, tendencias y heatmap."""
from __future__ import annotations

import math
from collections import deque
from datetime import datetime

import deadlock_tracker as dt

from data.game import hero_visual, queue_label
from services.i18n import tr


def match_kda(row: dict) -> float:
    return ((row.get("kills") or 0) + (row.get("assists") or 0)) / max(row.get("deaths") or 0, 1)


def souls_per_min(rows: list[dict]) -> float | None:
    """Souls por minuto del conjunto: suma de net worth / suma de duracion."""
    duration = sum(r.get("duration_s") or 0 for r in rows)
    worth = sum(r.get("net_worth") or 0 for r in rows)
    if duration <= 0 or worth <= 0:
        return None
    return worth / duration * 60.0


def row_souls_per_min(row: dict) -> float | None:
    duration = row.get("duration_s") or 0
    worth = row.get("net_worth")
    if duration <= 0 or worth is None:
        return None
    return worth / duration * 60.0


def chrono(rows: list[dict]) -> list[dict]:
    """De la mas vieja a la mas nueva."""
    return sorted(rows, key=lambda r: (r.get("start_time") or 0, r.get("match_id") or 0))


def rolling_mean(values: list[float], window: int) -> list[float | None]:
    """Media movil; los primeros puntos salen None hasta tener `min(window, 5)` datos."""
    min_periods = min(window, 5)
    out: list[float | None] = []
    queue: deque[float] = deque()
    total = 0.0
    for value in values:
        queue.append(float(value))
        total += value
        if len(queue) > window:
            total -= queue.popleft()
        out.append(total / len(queue) if len(queue) >= min_periods else None)
    return out


def decimate(points: list[dict], max_points: int = 240) -> list[dict]:
    """Reduce una serie a lo sumo `max_points` puntos, conservando el ultimo."""
    if len(points) <= max_points:
        return points
    step = math.ceil(len(points) / max_points)
    reduced = points[::step]
    if reduced[-1] is not points[-1]:
        reduced.append(points[-1])
    return reduced


def series_points(values: list[float | None], max_points: int = 240) -> list[dict]:
    """Pares {x, y} con x = indice de partida (1..N) para valores no nulos."""
    pts = [{"x": i + 1, "y": round(v, 2)} for i, v in enumerate(values) if v is not None]
    return decimate(pts, max_points)


def win_rate_points(rows: list[dict], window: int = 20) -> list[dict]:
    decided = [1.0 if r.get("won") else 0.0 for r in chrono(rows) if r.get("won") is not None]
    return series_points([None if v is None else v * 100.0 for v in rolling_mean(decided, window)])


def souls_points(rows: list[dict], window: int = 20) -> list[dict]:
    values = [row_souls_per_min(r) for r in chrono(rows)]
    filled = [v for v in values if v is not None]
    rolling = rolling_mean(filled, window)
    return series_points(rolling)


def weekly_kda(rows: list[dict], weeks: int = 16) -> list[dict]:
    """KDA por semana ISO (lunes a domingo), de la mas vieja a la mas nueva."""
    groups: dict[tuple[int, int], dict] = {}
    for r in chrono(rows):
        ts = r.get("start_time")
        if not ts:
            continue
        iso = datetime.fromtimestamp(ts).isocalendar()
        slot = groups.setdefault((iso[0], iso[1]), {"k": 0, "a": 0, "d": 0, "games": 0, "ts": ts})
        slot["k"] += r.get("kills") or 0
        slot["a"] += r.get("assists") or 0
        slot["d"] += r.get("deaths") or 0
        slot["games"] += 1
        slot["ts"] = min(slot["ts"], ts)
    out = []
    for (year, week), g in sorted(groups.items()):
        out.append({
            "label": datetime.fromtimestamp(g["ts"]).strftime("%d/%m"),
            "year": year,
            "week": week,
            "kda": round((g["k"] + g["a"]) / max(g["d"], 1), 2),
            "games": g["games"],
        })
    return out[-weeks:]


def heatmap(rows: list[dict], tz=None) -> list[dict]:
    """168 celdas (dia de semana 0=lunes..6=domingo, hora local 0..23)."""
    cells = [
        {"day": d, "hour": h, "games": 0, "wins": 0, "winRate": -1.0}
        for d in range(7)
        for h in range(24)
    ]
    for r in rows:
        ts = r.get("start_time")
        if not ts:
            continue
        when = datetime.fromtimestamp(ts, tz) if tz else datetime.fromtimestamp(ts)
        cell = cells[when.weekday() * 24 + when.hour]
        cell["games"] += 1
        if r.get("won"):
            cell["wins"] += 1
    for cell in cells:
        cell["winRate"] = round(cell["wins"] / cell["games"], 3) if cell["games"] else -1.0
    return cells


def last_matches_strip(rows: list[dict], limit: int = 20) -> list[dict]:
    """Ultimas N partidas (de la mas nueva a la mas vieja) para la tira de resultados."""
    out = []
    for r in rows[:limit]:
        name = r.get("hero_name") or "?"
        visual = hero_visual(name)
        won = r.get("won")
        out.append({
            "matchId": int(r["match_id"]),
            "won": bool(won) if won is not None else False,
            "known": won is not None,
            "result": tr("V", "W") if won else (tr("D", "L") if won is not None else "?"),
            "heroName": name,
            "heroKey": visual["key"],
            "accent": visual["accent"],
            "art": visual["art"],
        })
    return out


def top_heroes(rows: list[dict], names: dict, limit: int = 5) -> list[dict]:
    out = []
    for h in dt.by_hero(rows, names)[:limit]:
        visual = hero_visual(h["hero"])
        out.append({
            "heroId": h["hero_id"] if h["hero_id"] is not None else -1,
            "name": h["hero"],
            "key": visual["key"],
            "accent": visual["accent"],
            "art": visual["art"],
            "icon": visual["icon"],
            "gloat": visual["gloat"],
            "critical": visual["critical"],
            "games": h["matches"],
            "wins": h["wins"],
            "losses": h["losses"],
            "winRate": h["win_rate"] if h["win_rate"] is not None else -1,
            "winRateText": dt.fmt_pct(h["win_rate"]),
            "kdaText": dt.fmt(h["kda"], ".2f"),
            "kda": h["kda"] if h["kda"] is not None else 0.0,
            "form": h["form"],
        })
    return out


def hero_table(rows: list[dict], names: dict) -> list[dict]:
    """Todos los heroes jugados con sus estadisticas y arte."""
    out = []
    for h in dt.by_hero(rows, names):
        visual = hero_visual(h["hero"])
        out.append({
            "heroId": h["hero_id"] if h["hero_id"] is not None else -1,
            "name": h["hero"],
            "key": visual["key"],
            "accent": visual["accent"],
            "art": visual["art"],
            "icon": visual["icon"],
            "gloat": visual["gloat"],
            "critical": visual["critical"],
            "games": h["matches"],
            "wins": h["wins"],
            "losses": h["losses"],
            "winRate": h["win_rate"] if h["win_rate"] is not None else -1,
            "winRateText": dt.fmt_pct(h["win_rate"]),
            "kda": h["kda"] if h["kda"] is not None else 0.0,
            "kdaText": dt.fmt(h["kda"], ".2f"),
            "kText": dt.fmt(h["avg_kills"], ".1f"),
            "dText": dt.fmt(h["avg_deaths"], ".1f"),
            "aText": dt.fmt(h["avg_assists"], ".1f"),
            "soulsText": _compact(souls_per_min_from_summary(h)),
            "form": h["form"],
        })
    return out


def souls_per_min_from_summary(summary: dict) -> float | None:
    duration = summary.get("avg_duration_s")
    worth = summary.get("avg_net_worth")
    if not duration or worth is None or duration <= 0:
        return None
    return worth / duration * 60.0


def _compact(value: float | None) -> str:
    if value is None:
        return "—"
    if value >= 1000:
        return f"{value / 1000:.1f}k"
    return f"{value:.0f}"


def dashboard_data(rows: list[dict], names: dict) -> dict:
    """Todo lo que muestra el Resumen, ya formateado."""
    s = dt.summarize(rows)
    kind, count = s["streak"]
    spm = souls_per_min(rows)
    heroes = top_heroes(rows, names, limit=5)
    last = rows[0] if rows else None
    return {
        "matches": s["matches"],
        "wins": s["wins"],
        "losses": s["losses"],
        "winRate": s["win_rate"],
        "winRateText": dt.fmt_pct(s["win_rate"]),
        "kda": s["kda"],
        "kdaText": dt.fmt(s["kda"], ".2f"),
        "avgKillsText": dt.fmt(s["avg_kills"], ".1f"),
        "avgDeathsText": dt.fmt(s["avg_deaths"], ".1f"),
        "avgAssistsText": dt.fmt(s["avg_assists"], ".1f"),
        "soulsMin": spm,
        "soulsMinText": "—" if spm is None else f"{spm:,.0f}".replace(",", "."),
        "streakKind": "win" if kind == "W" else ("loss" if kind == "L" else ""),
        "streak": count,
        "streakText": f"{count}" if kind else "—",
        "streakLabel": (
            (tr("rachas ganadas", "win streak") if kind == "W" else tr("rachas perdidas", "loss streak"))
            if count != 1 else
            (tr("victoria seguida", "win in a row") if kind == "W" else tr("derrota seguida", "loss in a row"))
        ),
        "abandons": s["abandons"],
        "last20": last_matches_strip(rows, 20),
        "sparkline": win_rate_points(rows, window=5),
        "topHeroes": heroes,
        "lastMatchText": dt.fmt_ts(last.get("start_time")) if last else "—",
        "lastMatchMode": queue_label(last.get("game_mode"), last.get("match_mode")) if last else "",
        "lastMatchId": int(last["match_id"]) if last else 0,
    }


def rank_points(rows: list[dict], max_points: int = 240) -> dict:
    """Progreso de rango (badge de display_rank) en orden cronologico."""
    entries = [r for r in rows if r.get("badge") and r.get("start_time") is not None]
    entries.sort(key=lambda r: (r.get("start_time") or 0, r.get("match_id") or 0))
    if not entries:
        return {"points": [], "start": 0, "end": 0, "change": 0, "games": 0, "netDelta": 0}
    points = decimate([{"x": i + 1, "y": int(e["badge"])} for i, e in enumerate(entries)], max_points)
    first, last = int(entries[0]["badge"]), int(entries[-1]["badge"])
    deltas = [int(e["delta"]) for e in entries if isinstance(e.get("delta"), (int, float))]
    return {
        "points": points,
        "start": first,
        "end": last,
        "change": last - first,
        "games": len(entries),
        "netDelta": sum(deltas) if deltas else 0,
    }


def trends_data(rows: list[dict], window: int = 20) -> dict:
    s = dt.summarize(rows)
    spm = souls_per_min(rows)
    return {
        "window": window,
        "winRate": win_rate_points(rows, window),
        "souls": souls_points(rows, window),
        "weekly": weekly_kda(rows),
        "heatmap": heatmap(rows),
        "winRateText": dt.fmt_pct(s["win_rate"]),
        "kdaText": dt.fmt(s["kda"], ".2f"),
        "soulsMinText": "—" if spm is None else f"{spm:,.0f}".replace(",", "."),
        "matches": s["matches"],
    }
