"""Cálculos puros de las funciones nuevas (sin Qt ni red).

Récords personales, forma reciente, análisis de sesión y tilt, desglose por modo,
mejores horarios, dominio por héroe, pool de héroes, nota por partida y etiquetas.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import deadlock_tracker as dt

from data.analytics import best_streak, match_kda, souls_per_min
from data.game import hero_visual, match_mode_kind
from services.i18n import tr

FORM_SAMPLE = 20
FORM_MIN_GAMES = 5
FORM_TREND_PP = 3.0
SESSION_GAP_MIN = 120
TILT_MIN_SAMPLE = 5
TILT_DROP = 0.15
RATING_SOULS_TARGET = 700.0
RATING_WEIGHTS = {"kda": 35, "souls": 25, "deaths": 20, "win": 20}
MASTERY_STEP = 300
MASTERY_MAX_LEVEL = 30
MASTERY_MIN_GAMES = 3
POOL_COMFORT_WR = 0.55
POOL_WEAK_WR = 0.45
HOUR_BLOCK_HOURS = 3
HOUR_BLOCK_MIN_GAMES = 3


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def _match_date(row: dict) -> str:
    ts = row.get("start_time")
    if not ts:
        return ""
    try:
        return datetime.fromtimestamp(ts).strftime("%d/%m/%Y")
    except (OSError, ValueError, OverflowError, TypeError):
        return ""


def _record(rid: str, label: str, value: str, row: dict | None = None, icon: str = "") -> dict:
    row = row or {}
    name = str(row.get("hero_name") or "")
    visual = hero_visual(name) if name else {"key": "", "accent": "", "art": "", "icon": ""}
    return {
        "id": rid,
        "label": label,
        "value": str(value),
        "heroName": name,
        "heroKey": visual["key"],
        "art": visual["art"],
        "heroIcon": visual["icon"],
        "accent": visual["accent"],
        "dateText": _match_date(row),
        "matchId": int(row.get("match_id") or 0),
        "icon": icon,
    }


def personal_records(rows: list[dict]) -> list[dict]:
    """Récords personales calculados sobre las partidas locales."""
    clean = [r for r in rows if isinstance(r, dict)]
    if not clean:
        return []
    out: list[dict] = []

    best_kda = max(clean, key=lambda r: match_kda(r))
    if match_kda(best_kda) > 0:
        out.append(_record("kda", tr("Mejor KDA", "Best KDA"), dt.fmt(match_kda(best_kda), ".2f"), best_kda, "burst"))

    most_kills = max(clean, key=lambda r: int(r.get("kills") or 0))
    if int(most_kills.get("kills") or 0) > 0:
        out.append(_record("kills", tr("Más bajas", "Most kills"), int(most_kills.get("kills") or 0), most_kills, "burst"))

    most_assists = max(clean, key=lambda r: int(r.get("assists") or 0))
    if int(most_assists.get("assists") or 0) > 0:
        out.append(_record("assists", tr("Más asistencias", "Most assists"), int(most_assists.get("assists") or 0), most_assists, "users"))

    most_souls = max(clean, key=lambda r: int(r.get("net_worth") or 0))
    if int(most_souls.get("net_worth") or 0) > 0:
        out.append(_record(
            "souls", tr("Más souls", "Most souls"),
            f"{int(most_souls.get('net_worth') or 0):,}".replace(",", "."), most_souls, "soul",
        ))

    timed = [r for r in clean if (r.get("duration_s") or 0) > 0]
    if timed:
        longest = max(timed, key=lambda r: r.get("duration_s") or 0)
        out.append(_record("longest", tr("Partida más larga", "Longest match"), dt.fmt_dur(longest.get("duration_s")), longest, "clock"))
        wins_timed = [r for r in timed if r.get("won") in (1, True)]
        if wins_timed:
            fastest = min(wins_timed, key=lambda r: r.get("duration_s") or 0)
            out.append(_record("fastest_win", tr("Victoria más rápida", "Fastest win"), dt.fmt_dur(fastest.get("duration_s")), fastest, "clock"))

    wins = [r for r in clean if r.get("won") in (1, True)]
    if wins:
        cleanest = min(wins, key=lambda r: int(r.get("deaths") or 0))
        out.append(_record(
            "fewest_deaths", tr("Menos muertes en victoria", "Fewest deaths in a win"),
            int(cleanest.get("deaths") or 0), cleanest, "shield",
        ))
    best = best_streak(clean)
    if best.get("win", 0) > 0:
        out.append(_record("streak", tr("Mejor racha", "Best win streak"), f"{best['win']}", None, "bolt"))
    return out


def _summary(rows: list[dict]) -> dict:
    return dt.summarize(rows) if rows else {"matches": 0, "wins": 0, "win_rate": None, "kda": None}


def _window_summary(rows: list[dict]) -> dict:
    s = _summary(rows)
    spm = souls_per_min(rows)
    deaths = [int(r.get("deaths") or 0) for r in rows]
    return {
        "games": len(rows),
        "wins": int(s.get("wins", 0)),
        "winRate": s.get("win_rate"),
        "kda": s.get("kda"),
        "deaths": (sum(deaths) / len(deaths)) if deaths else None,
        "spm": spm,
    }


def form_comparison(rows: list[dict], sample: int = FORM_SAMPLE) -> dict:
    """Últimas N partidas frente a las N anteriores: winrate, KDA, muertes y souls/min."""
    sample = max(1, int(sample or FORM_SAMPLE))
    ordered = sorted(
        (r for r in rows if isinstance(r, dict)),
        key=lambda r: (r.get("start_time") or 0, r.get("match_id") or 0),
        reverse=True,
    )
    recent_rows = ordered[:sample]
    prev_rows = ordered[sample:sample * 2]
    empty = {
        "hasData": False, "sample": sample,
        "recentGames": len(recent_rows), "prevGames": len(prev_rows),
        "winRateText": "—", "prevWinRateText": "—", "deltaText": "—",
        "trend": "flat", "kdaDeltaText": "—", "deathsDeltaText": "—",
        "soulsDeltaText": "—", "verdict": tr(
            "Hacen falta más partidas para comparar tu forma reciente.",
            "Not enough matches to compare your recent form.",
        ),
    }
    if len(recent_rows) < FORM_MIN_GAMES or len(prev_rows) < FORM_MIN_GAMES:
        return empty
    recent, prev = _window_summary(recent_rows), _window_summary(prev_rows)
    trend = "flat"
    delta_text = "—"
    if recent["winRate"] is not None and prev["winRate"] is not None:
        pp = (recent["winRate"] - prev["winRate"]) * 100.0
        delta_text = f"{pp:+.1f} pp"
        if pp >= FORM_TREND_PP:
            trend = "up"
        elif pp <= -FORM_TREND_PP:
            trend = "down"

    def delta(value, base, decimals: int, invert: bool = False) -> str:
        if value is None or base is None:
            return "—"
        diff = float(value) - float(base)
        sign = "+" if diff > 0 else ""
        word = ""
        if invert and abs(diff) > 1e-9:
            word = tr(" (mejor)", " (better)") if diff < 0 else tr(" (peor)", " (worse)")
        return f"{sign}{diff:.{decimals}f}{word}"

    if trend == "up":
        verdict = tr(
            "Estás en buena forma: tu winrate reciente sube.",
            "You are in good form: your recent win rate is climbing.",
        )
    elif trend == "down":
        verdict = tr(
            "Tu winrate reciente baja: revisa qué cambió en estas partidas.",
            "Your recent win rate is dropping: check what changed in these matches.",
        )
    else:
        verdict = tr(
            "Tu forma reciente se mantiene estable.",
            "Your recent form is steady.",
        )
    return {
        "hasData": True, "sample": sample,
        "recentGames": len(recent_rows), "prevGames": len(prev_rows),
        "winRateText": dt.fmt_pct(recent["winRate"]),
        "prevWinRateText": dt.fmt_pct(prev["winRate"]),
        "winRatePct": round(recent["winRate"] * 100.0, 1) if recent["winRate"] is not None else -1,
        "prevWinRatePct": round(prev["winRate"] * 100.0, 1) if prev["winRate"] is not None else -1,
        "deltaText": delta_text,
        "trend": trend,
        "recentKdaText": dt.fmt(recent["kda"], ".2f"),
        "prevKdaText": dt.fmt(prev["kda"], ".2f"),
        "kdaDeltaText": delta(recent["kda"], prev["kda"], 2),
        "recentDeathsText": dt.fmt(recent["deaths"], ".1f"),
        "prevDeathsText": dt.fmt(prev["deaths"], ".1f"),
        "deathsDeltaText": delta(recent["deaths"], prev["deaths"], 1, invert=True),
        "soulsDeltaText": delta(recent["spm"], prev["spm"], 0),
        "verdict": verdict,
    }


def _win_rate(rows: list[dict]) -> float | None:
    decided = [r for r in rows if r.get("won") in (0, 1, True, False)]
    if not decided:
        return None
    return sum(1 for r in decided if r.get("won") in (1, True)) / len(decided)


def session_analysis(rows: list[dict], gap_minutes: int = SESSION_GAP_MIN) -> dict:
    """Agrupa partidas en sesiones (descanso > gap) y mide el rendimiento tras 2 derrotas."""
    gap = max(1, int(gap_minutes or SESSION_GAP_MIN)) * 60
    timed = sorted(
        (r for r in rows if isinstance(r, dict) and r.get("start_time")),
        key=lambda r: (r.get("start_time") or 0, r.get("match_id") or 0),
    )
    sessions: list[list[dict]] = []
    for row in timed:
        ts = row.get("start_time") or 0
        if not sessions or (ts - (sessions[-1][-1].get("start_time") or 0)) > gap:
            sessions.append([row])
        else:
            sessions[-1].append(row)

    last = sessions[-1] if sessions else []
    last_wr = _win_rate(last)
    best_session = max(
        sessions,
        key=lambda s: (sum(1 for r in s if r.get("won") in (1, True)), len(s)),
    ) if sessions else []
    best_wins = sum(1 for r in best_session if r.get("won") in (1, True))

    decided = [r for r in timed if r.get("won") in (0, 1, True, False)]
    baseline = _win_rate(decided)
    after_losses: list[dict] = []
    for i in range(2, len(decided)):
        prev = decided[i - 2:i]
        if all(r.get("won") in (0, False) for r in prev):
            after_losses.append(decided[i])
    tilt_wr = _win_rate(after_losses)
    tilt = {
        "sample": len(after_losses),
        "winRateText": dt.fmt_pct(tilt_wr),
        "baselineText": dt.fmt_pct(baseline),
        "hasWarning": False,
        "text": tr(
            "Aún no hay suficientes partidas para medir el efecto tilt.",
            "Not enough matches yet to measure tilt.",
        ),
    }
    if len(after_losses) >= TILT_MIN_SAMPLE and tilt_wr is not None and baseline is not None:
        if baseline - tilt_wr >= TILT_DROP:
            tilt["hasWarning"] = True
            tilt["text"] = tr(
                f"Tras dos derrotas seguidas ganas el {dt.fmt_pct(tilt_wr)} ({len(after_losses)} partidas) frente al {dt.fmt_pct(baseline)} general. Considera parar o cambiar de héroe.",
                f"After two losses in a row you win {dt.fmt_pct(tilt_wr)} ({len(after_losses)} matches) vs {dt.fmt_pct(baseline)} overall. Consider a break or a hero swap.",
            )
        else:
            tilt["text"] = tr(
                f"Tras dos derrotas seguidas ganas el {dt.fmt_pct(tilt_wr)} ({len(after_losses)} partidas). No se ve un bajón claro.",
                f"After two losses in a row you win {dt.fmt_pct(tilt_wr)} ({len(after_losses)} matches). No clear drop.",
            )
    return {
        "hasData": bool(timed),
        "sessions": len(sessions),
        "lastGames": len(last),
        "lastWins": sum(1 for r in last if r.get("won") in (1, True)),
        "lastWinRate": last_wr if last_wr is not None else -1.0,
        "lastWinRateText": dt.fmt_pct(last_wr),
        "lastResults": [
            1 if r.get("won") in (1, True) else (0 if r.get("won") in (0, False) else -1)
            for r in last[-12:]
        ],
        "bestSessionWins": best_wins,
        "bestSessionGames": len(best_session),
        "tilt": tilt,
    }


def mode_breakdown(rows: list[dict]) -> list[dict]:
    """Rendimiento por modo: Clasificatoria, Estándar, Pelea callejera y otros."""
    labels = (
        ("ranked", tr("Clasificatoria", "Ranked")),
        ("normal", tr("Estándar", "Standard")),
        ("brawl", tr("Pelea callejera", "Street Brawl")),
        ("other", tr("Otro modo", "Other mode")),
