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


def win_probability(rows: list[dict], window: int = 5) -> float:
    """Probabilidad simple de victoria basada en las ultimas partidas."""
    decided = [r for r in rows if r.get("won") is not None][:window]
    if not decided:
        return 0.5
    return round(sum(1 for r in decided if r.get("won")) / len(decided), 3)


def hero_picks(rows: list[dict], names: dict, limit: int = 3) -> list[dict]:
    """Heroes recomendados por win rate (minimo 2 partidas)."""
    out = []
    for h in top_heroes(rows, names, limit=limit + 3):
        games = int(h.get("games") or 0)
        if games < 2:
            continue
        out.append({"hero": h.get("name"), "winRate": h.get("winRate"), "games": games})
        if len(out) >= limit:
            break
    return out


def achievements(rows: list[dict], names: dict) -> list[dict]:
    """Logros desbloqueados segun las estadisticas del jugador."""
    s = dt.summarize(rows)
    bs = best_streak(rows)
    out = []
    if s["matches"] >= 1:
        out.append({"id": "first_match", "title": "Primera partida", "unlocked": True})
    if s["wins"] >= 1:
        out.append({"id": "first_win", "title": "Primera victoria", "unlocked": True})
    if s["matches"] >= 10:
        out.append({"id": "ten_matches", "title": "10 partidas", "unlocked": True})
    if bs.get("win", 0) >= 3:
        out.append({"id": "streak_3", "title": "Racha de 3", "unlocked": True})
    if (s["win_rate"] or 0) >= 0.6 and s["matches"] >= 5:
        out.append({"id": "high_wr", "title": "Win rate alto", "unlocked": True})
    return out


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
        "bestStreak": best_streak(rows),
        "achievements": achievements(rows, names),
        "heroPicks": hero_picks(rows, names, 3),
        "winProbability": win_probability(rows),
        "lastMatchId": int(last["match_id"]) if last else 0,
    }


def rank_points(rows: list[dict], max_points: int = 240) -> dict:
    """Progreso de rango (badge de display_rank) en orden cronologico."""
    entries = [r for r in rows if r.get("badge") and r.get("start_time") is not None]
    entries.sort(key=lambda r: (r.get("start_time") or 0, r.get("match_id") or 0))
    if not entries:
        return {"points": [], "start": 0, "end": 0, "change": 0, "games": 0, "netDelta": 0, "peak": 0, "low": 0}
    points = decimate([{"x": i + 1, "y": int(e["badge"])} for i, e in enumerate(entries)], max_points)
    first, last = int(entries[0]["badge"]), int(entries[-1]["badge"])
    deltas = [int(e["delta"]) for e in entries if isinstance(e.get("delta"), (int, float))]
    badges = [int(e["badge"]) for e in entries]
    return {
        "points": points,
        "start": first,
        "end": last,
        "change": last - first,
        "games": len(entries),
        "netDelta": sum(deltas) if deltas else 0,
        "peak": max(badges),
        "low": min(badges),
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


# ------------------------------------------------------- metas, informe y coach
_DAYS_ES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_DAYS_EN = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def best_streak(rows: list[dict]) -> dict:
    """Mejor racha ganadora y perdedora (partidas decididas, orden cronologico)."""
    best_w = best_l = 0
    cur_kind = ""
    cur = 0
    for r in chrono(rows):
        won = r.get("won")
        if won is None:
            continue
        kind = "W" if won else "L"
        if kind == cur_kind:
            cur += 1
        else:
            cur_kind, cur = kind, 1
        if kind == "W":
            best_w = max(best_w, cur)
        else:
            best_l = max(best_l, cur)
    return {"win": best_w, "loss": best_l}


def _week_start(now: float) -> float:
    when = datetime.fromtimestamp(now)
    start = when.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.timestamp() - ((when.weekday() + 1) % 7) * 86400


def weekly_goal_progress(rows: list[dict], games_goal: int = 5, wins_goal: int = 3, now: float | None = None) -> dict:
    """Progreso de la semana natural actual (domingo a hoy) frente a las metas."""
    now_ts = float(now if now is not None else __import__("time").time())
    start = _week_start(now_ts)
    week_rows = [
        r for r in rows
        if start <= (r.get("start_time") or 0) <= now_ts + 86400
    ]
    games = len(week_rows)
    wins = sum(1 for r in week_rows if r.get("won") == 1)
    g_goal = max(0, int(games_goal or 0))
    w_goal = max(0, int(wins_goal or 0))
    return {
        "games": games, "wins": wins,
        "gamesGoal": g_goal, "winsGoal": w_goal,
        "gamesPct": round(min(1.0, games / g_goal), 3) if g_goal else 0.0,
        "winsPct": round(min(1.0, wins / w_goal), 3) if w_goal else 0.0,
        "gamesDone": bool(g_goal) and games >= g_goal,
        "winsDone": bool(w_goal) and wins >= w_goal,
        "done": bool(g_goal or w_goal) and (not g_goal or games >= g_goal) and (not w_goal or wins >= w_goal),
        "enabled": bool(g_goal or w_goal),
    }


def _summ(rows: list[dict]) -> dict:
    return dt.summarize(rows) if rows else {"matches": 0, "wins": 0, "win_rate": None}


def weekly_report(rows: list[dict], names: dict, now: float | None = None) -> dict:
    """Informe de los ultimos 7 dias comparado con los 7 anteriores."""
    now_ts = float(now if now is not None else __import__("time").time())
    cur_start = now_ts - 7 * 86400
    prev_start = now_ts - 14 * 86400
    cur = [r for r in rows if cur_start <= (r.get("start_time") or 0) <= now_ts + 86400]
    prev = [r for r in rows if prev_start <= (r.get("start_time") or 0) < cur_start]
    s_cur, s_prev = _summ(cur), _summ(prev)
    wr_cur = s_cur.get("win_rate")
    wr_prev = s_prev.get("win_rate")
    trend = "flat"
    delta_text = "—"
    if wr_cur is not None and wr_prev is not None:
        delta = (wr_cur - wr_prev) * 100.0
        delta_text = f"{delta:+.1f} pp"
        if delta >= 3.0:
            trend = "up"
        elif delta <= -3.0:
            trend = "down"

    best_hero: dict = {}
    by_hero = [
        h for h in dt.by_hero(cur, names)
        if h.get("matches", 0) >= 1 and h.get("win_rate") is not None
    ]
    if by_hero:
        top = max(by_hero, key=lambda h: (h["win_rate"], h["matches"]))
        best_hero = {
            "name": top["hero"], "winRateText": dt.fmt_pct(top["win_rate"]),
            "games": int(top["matches"]),
        }

    best_day: dict = {}
    worst_day: dict = {}
    day_stats: dict[int, list[int]] = {}
    for r in cur:
        ts = r.get("start_time")
        if not ts:
            continue
        d = datetime.fromtimestamp(ts).weekday()
        slot = day_stats.setdefault(d, [0, 0])
        slot[0] += 1
        if r.get("won") == 1:
            slot[1] += 1
    ranked_days = [(d, n, w / n) for d, (n, w) in day_stats.items() if n >= 2]
    if ranked_days:
        names_days = [tr(_DAYS_ES[i], _DAYS_EN[i]) for i in range(7)]
        best = max(ranked_days, key=lambda x: (x[2], x[1]))
        worst = min(ranked_days, key=lambda x: (x[2], -x[1]))
        best_day = {"name": names_days[best[0]], "winRateText": dt.fmt_pct(best[2])}
        worst_day = {"name": names_days[worst[0]], "winRateText": dt.fmt_pct(worst[2])}

    lines = []
    if not cur:
        lines.append(tr("Sin partidas en los últimos 7 días.", "No matches in the last 7 days."))
    else:
        lines.append(tr(
            f"{len(cur)} partidas esta semana · {s_cur.get('wins', 0)} victorias · winrate {dt.fmt_pct(wr_cur)}.",
            f"{len(cur)} matches this week · {s_cur.get('wins', 0)} wins · {dt.fmt_pct(wr_cur)} win rate.",
        ))
        if wr_prev is not None:
            word = tr("sube", "up") if trend == "up" else (tr("baja", "down") if trend == "down" else tr("sigue igual", "is flat"))
            lines.append(tr(
                f"El winrate {word} ({delta_text}) frente a la semana anterior ({dt.fmt_pct(wr_prev)}).",
                f"Win rate is {word} ({delta_text}) vs the previous week ({dt.fmt_pct(wr_prev)}).",
            ))
        if best_hero:
            lines.append(tr(
                f"Mejor héroe: {best_hero['name']} ({best_hero['winRateText']} en {best_hero['games']}).",
                f"Best hero: {best_hero['name']} ({best_hero['winRateText']} in {best_hero['games']}).",
            ))
    return {
        "hasData": bool(cur), "games": len(cur), "wins": int(s_cur.get("wins", 0)),
        "winRateText": dt.fmt_pct(wr_cur), "prevWinRateText": dt.fmt_pct(wr_prev),
        "trend": trend, "deltaText": delta_text,
        "bestHero": best_hero, "bestDay": best_day, "worstDay": worst_day,
        "lines": lines,
    }


def coach_insights(rows: list[dict], names: dict, limit: int = 4, now: float | None = None) -> list[dict]:
    """Observaciones utiles calculadas de los datos locales (sin red)."""
    if len(rows) < 3:
        return []
    out: list[dict] = []
    decided = [r for r in rows if r.get("won") is not None]

    hero_rows = dt.by_hero(rows, names)
    solid = [h for h in hero_rows if h.get("matches", 0) >= 3 and h.get("win_rate") is not None]
    if solid:
        best = max(solid, key=lambda h: (h["win_rate"], h["matches"]))
        if best["win_rate"] >= 0.55:
            out.append({
                "id": "best-hero", "tone": "good", "icon": "heroes",
                "title": tr("Tu mejor héroe", "Your best hero"),
                "text": tr(
                    f"{best['hero']} gana el {dt.fmt_pct(best['win_rate'])} en {best['matches']} partidas. Úsalo cuando quieras asegurar.",
                    f"{best['hero']} wins {dt.fmt_pct(best['win_rate'])} across {best['matches']} matches. Pick it when you need a win.",
                ),
            })
        elif best["win_rate"] < 0.45:
            worst = min(solid, key=lambda h: (h["win_rate"], -h["matches"]))
            out.append({
                "id": "weak-hero", "tone": "warn", "icon": "heroes",
                "title": tr("Héroe flojo", "Weak hero"),
                "text": tr(
                    f"{worst['hero']} solo gana el {dt.fmt_pct(worst['win_rate'])} en {worst['matches']} partidas. Prueba otro héroe.",
                    f"{worst['hero']} wins only {dt.fmt_pct(worst['win_rate'])} across {worst['matches']} matches. Try another hero.",
                ),
            })

    day_stats: dict[int, list[int]] = {}
    for r in decided:
        ts = r.get("start_time")
        if not ts:
            continue
        d = datetime.fromtimestamp(ts).weekday()
        slot = day_stats.setdefault(d, [0, 0])
        slot[0] += 1
        if r.get("won") == 1:
            slot[1] += 1
    days = [(d, n, w / n) for d, (n, w) in day_stats.items() if n >= 4]
    day_names = [tr(_DAYS_ES[i], _DAYS_EN[i]) for i in range(7)]
    if days:
        worst = min(days, key=lambda x: (x[2], -x[1]))
        best = max(days, key=lambda x: (x[2], x[1]))
        if worst[2] <= 0.40:
            out.append({
                "id": "weak-day", "tone": "warn", "icon": "trends",
                "title": tr("Día flojo", "Weak day"),
                "text": tr(
                    f"Los {day_names[worst[0]]} ganas el {dt.fmt_pct(worst[2])} ({worst[1]} partidas). Juega otro día o con más calma.",
                    f"On {day_names[worst[0]]} you win {dt.fmt_pct(worst[2])} ({worst[1]} matches). Play another day or when you are fresh.",
                ),
            })
        if best[2] >= 0.60 and best[0] != worst[0]:
            out.append({
                "id": "strong-day", "tone": "good", "icon": "clock",
                "title": tr("Tu mejor día", "Your best day"),
                "text": tr(
                    f"Los {day_names[best[0]]} ganas el {dt.fmt_pct(best[2])} ({best[1]} partidas).",
                    f"On {day_names[best[0]]} you win {dt.fmt_pct(best[2])} ({best[1]} matches).",
                ),
            })

    wins = [r for r in decided if r.get("won") == 1 and (r.get("duration_s") or 0) > 0]
    losses = [r for r in decided if r.get("won") == 0 and (r.get("duration_s") or 0) > 0]
    if len(wins) >= 3 and len(losses) >= 3:
        avg_w = sum(r.get("duration_s") or 0 for r in wins) / len(wins) / 60.0
        avg_l = sum(r.get("duration_s") or 0 for r in losses) / len(losses) / 60.0
        if abs(avg_w - avg_l) >= 2.5:
            longer = avg_w > avg_l
            out.append({
                "id": "duration", "tone": "info", "icon": "clock",
                "title": tr("Duración de partida", "Match length"),
                "text": tr(
                    f"Ganas más en partidas {'largas' if longer else 'cortas'}: {avg_w:.0f} min de media al ganar frente a {avg_l:.0f} min al perder.",
                    f"You win more in {'long' if longer else 'short'} games: {avg_w:.0f} min on average in wins vs {avg_l:.0f} min in losses.",
                ),
            })

    if len(decided) >= 10:
        overall = sum(r.get("deaths") or 0 for r in decided) / len(decided)
        recent_rows = sorted(decided, key=lambda r: (r.get("start_time") or 0), reverse=True)[:10]
        recent = sum(r.get("deaths") or 0 for r in recent_rows) / len(recent_rows)
        if recent <= overall - 1.0:
            out.append({
                "id": "deaths-good", "tone": "good", "icon": "shield",
                "title": tr("Menos muertes", "Fewer deaths"),
                "text": tr(
                    f"Mueres {overall - recent:.1f} veces menos de media en tus últimas 10 partidas ({recent:.1f} frente a {overall:.1f}).",
                    f"You die {overall - recent:.1f} times less on average in your last 10 matches ({recent:.1f} vs {overall:.1f}).",
                ),
            })
        elif recent >= overall + 1.5:
            out.append({
                "id": "deaths-bad", "tone": "warn", "icon": "shield",
                "title": tr("Cuidado con las muertes", "Watch your deaths"),
                "text": tr(
                    f"Tus últimas 10 partidas tienen {recent:.1f} muertes de media frente a {overall:.1f} en total.",
                    f"Your last 10 matches average {recent:.1f} deaths vs {overall:.1f} overall.",
                ),
            })

    best = best_streak(rows)
    if best["win"] >= 3:
        out.append({
            "id": "streak", "tone": "good", "icon": "burst",
            "title": tr("Mejor racha", "Best streak"),
            "text": tr(
                f"Tu mejor racha es de {best['win']} victorias seguidas.",
                f"Your best run is {best['win']} wins in a row.",
            ),
        })
    return out[:limit]


def item_stats(rows: list[dict], min_games: int = 1, limit: int = 8) -> list[dict]:
    """Rendimiento por objeto comprado: partidas, victorias y winrate."""
    groups: dict[int, dict] = {}
    for r in rows:
        try:
            item_id = int(r.get("item_id"))
        except (TypeError, ValueError):
            continue
        slot = groups.setdefault(item_id, {
            "itemId": item_id, "name": str(r.get("name") or f"Item {item_id}"),
            "slot": str(r.get("slot") or ""), "cost": int(r.get("cost") or 0),
            "games": 0, "wins": 0, "losses": 0,
        })
        won = r.get("won")
        if won in (1, 0, True, False):
            if won in (1, True):
                slot["wins"] += 1
            else:
                slot["losses"] += 1
            slot["games"] += 1
    out = []
    for g in groups.values():
        if g["games"] < min_games:
            continue
        decided = g["wins"] + g["losses"]
        wr = (g["wins"] / decided) if decided else None
        out.append({
            **g,
            "winRate": round(wr, 3) if wr is not None else -1.0,
            "winRateText": dt.fmt_pct(wr) if wr is not None else "—",
        })
    out.sort(key=lambda g: (-g["winRate"], -g["games"], g["name"]))
    return out[:limit]
