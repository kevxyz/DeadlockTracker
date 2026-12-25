"""Funciones de carga que corren en hilos del pool (abren su propia conexion)."""
from __future__ import annotations

from typing import Any

from datetime import datetime

import deadlock_tracker as dt
from data import analytics, database, insights
from data.game import hero_visual, queue_label
from services.i18n import tr


def _read(db_path: str, account_id: int) -> tuple[list[dict], dict]:
    conn = database.connect(db_path)
    try:
        rows = database.all_rows(conn, account_id)
        names = database.heroes_map(conn)
    finally:
        conn.close()
    return rows, names


def load_dashboard(db_path: str, account_id: int, games_goal: int = 0, wins_goal: int = 0) -> dict | None:
    """Resumen listo para QML, o None si el jugador no tiene partidas."""
    rows, names = _read(db_path, account_id)
    if not rows:
        return None
    data = analytics.dashboard_data(rows, names)
    data["goals"] = analytics.weekly_goal_progress(rows, games_goal, wins_goal)
    data["report"] = analytics.weekly_report(rows, names)
    data["insights"] = analytics.coach_insights(rows, names)
    data["records"] = insights.personal_records(rows)
    data["form"] = insights.form_comparison(rows)
    data["session"] = insights.session_analysis(rows)
    return data


def load_heroes(db_path: str, account_id: int) -> dict:
    """Tabla completa de heroes jugados (el filtro se hace en el hilo de la UI)."""
    rows, names = _read(db_path, account_id)
    table = analytics.hero_table(rows, names)
    mastery = insights.mastery_map(rows)
    for hero in table:
        level = mastery.get(int(hero.get("heroId") or -1)) or insights.mastery_for(0, 0, 0, 0)
        hero["masteryLevel"] = level["level"]
        hero["masteryXp"] = level["xp"]
        hero["masteryText"] = level["levelText"]
        hero["masteryProgress"] = level["progress"]
        hero["masteryNextText"] = level["nextText"]
    return {
        "heroes": table,
        "matches": len(rows),
        "mastery": insights.hero_mastery(rows, names),
        "pool": insights.hero_pool(rows, names),
    }


def load_trends(db_path: str, account_id: int, window: int) -> dict | None:
    conn = database.connect(db_path)
    try:
        rows = database.all_rows(conn, account_id)
        rank_rows = database.rank_history_rows(conn, account_id)
        items = database.item_rows(conn, account_id)
        notes = database.match_notes_map(conn, account_id)
    finally:
        conn.close()
    if not rows:
        return None
    data = analytics.trends_data(rows, window)
    data["rank"] = analytics.rank_points(rank_rows)
    from services import gallery

    item_list = analytics.item_stats(items, limit=8)
    for item in item_list:
        item["icon"] = gallery.item_icon(item.get("itemId")) or gallery.item_icon_by_name(item.get("name"))
    data["items"] = item_list
    data["modes"] = insights.mode_breakdown(rows)
    data["hours"] = insights.best_play_hours(rows)
    data["tags"] = insights.tag_performance(rows, notes)
    return data


def load_hero_detail(db_path: str, account_id: int, hero_id: int) -> dict:
    """Ficha de un heroe: resumen, racha y ultimas partidas con el."""
    rows, names = _read(db_path, account_id)
    hero_rows = [r for r in rows if int(r.get("hero_id") or -1) == int(hero_id)]
    if not hero_rows:
        return {}
    hero_rows.sort(key=lambda r: (r.get("start_time") or 0, r.get("match_id") or 0), reverse=True)
    name = names.get(int(hero_id)) or f"Hero {int(hero_id)}"
    visual = hero_visual(name)
    summary = dt.summarize(hero_rows)
    spm = analytics.souls_per_min(hero_rows)
    recent = []
    for r in hero_rows[:10]:
        ts = r.get("start_time")
        when = datetime.fromtimestamp(ts) if ts else None
        won = r.get("won")
        k, d, a = r.get("kills") or 0, r.get("deaths") or 0, r.get("assists") or 0
        recent.append({
            "matchId": int(r["match_id"]),
            "dateText": when.strftime("%d/%m/%Y") if when else "—",
            "timeText": when.strftime("%H:%M") if when else "",
            "won": 1 if won else (0 if won is not None else -1),
            "resultText": tr("V", "W") if won else (tr("D", "L") if won is not None else "?"),
            "heroName": name,
            "kills": int(k), "deaths": int(d), "assists": int(a),
            "kdaText": dt.fmt(((k or 0) + (a or 0)) / max(d or 0, 1), ".2f"),
            "soulsText": f"{float(r.get('net_worth') or 0):,.0f}".replace(",", "."),
            "durationText": dt.fmt_dur(r.get("duration_s")),
            "modeLabel": queue_label(r.get("game_mode"), r.get("match_mode")),
            "accent": visual["accent"],
        })
    kind, count = summary["streak"]
    mastery = insights.mastery_map(hero_rows).get(int(hero_id)) or insights.mastery_for(
        int(summary.get("matches") or 0), int(summary.get("wins") or 0), 0, 0
    )
    return {
        "heroId": int(hero_id),
        "masteryLevel": mastery["level"],
        "masteryXp": mastery["xp"],
        "masteryText": mastery["levelText"],
        "masteryProgress": mastery["progress"],
        "masteryNextText": mastery["nextText"],
        "name": name,
        "art": visual["art"],
        "icon": visual["icon"],
        "gloat": visual["gloat"],
        "critical": visual["critical"],
        "accent": visual["accent"],
        "games": int(summary["matches"]),
        "wins": int(summary["wins"]),
        "losses": int(summary["losses"]),
        "winRate": summary["win_rate"] if summary["win_rate"] is not None else -1,
        "winRateText": dt.fmt_pct(summary["win_rate"]),
        "kdaText": dt.fmt(summary["kda"], ".2f"),
        "avgKillsText": dt.fmt(summary["avg_kills"], ".1f"),
        "avgDeathsText": dt.fmt(summary["avg_deaths"], ".1f"),
        "avgAssistsText": dt.fmt(summary["avg_assists"], ".1f"),
        "soulsMinText": "—" if spm is None else f"{spm:,.0f}".replace(",", "."),
        "streakText": f"{count} {'V' if kind == 'W' else 'D'}" if kind else "—",
        "recent": recent,
    }


def load_history_options(db_path: str, account_id: int) -> dict:
    """Opciones de filtro: heroes, modos, etiquetas y filtros guardados."""
    conn = database.connect(db_path)
    try:
        heroes = database.hero_counts(conn, account_id)
        modes = database.available_modes(conn, account_id)
        total = database.count_matches(conn, account_id)
        tags = database.match_tags(conn, account_id)
        saved = database.list_saved_filters(conn, account_id)
    finally:
        conn.close()
    return {
        "heroes": [{"id": hid, "name": name, "games": n} for hid, name, n in heroes],
        "modes": [
            {"key": f"{g}:{m}", "label": queue_label(g, m), "games": n}
            for g, m, n in modes
        ],
        "tags": [{"value": tag, "name": tag, "games": n} for tag, n in tags],
        "saved": saved,
        "total": int(total),
    }


def load_match_note(db_path: str, account_id: int, match_id: int) -> dict:
    conn = database.connect(db_path)
    try:
        return database.get_match_note(conn, account_id, match_id)
    finally:
        conn.close()


def save_match_note(db_path: str, account_id: int, match_id: int, note: str, tags: Any) -> dict:
    conn = database.connect(db_path)
    try:
        return database.save_match_note(conn, account_id, match_id, note, tags)
    finally:
        conn.close()


def load_friends(db_path: str, account_id: int) -> dict:
    """Amigos seguidos con su comparativa en partidas compartidas guardadas."""
    from services import friends as friends_service
    from services import party as party_service

    conn = database.connect(db_path)
    try:
        rows = database.list_friends(conn, account_id)
        out = [friends_service.friend_summary(conn, account_id, f) for f in rows]
        party = party_service.party_stats(conn, account_id)
    finally:
        conn.close()
    return {"friends": out, "party": party}


def load_detail(db_path: str, account_id: int, match_id: int) -> dict:
    """Detalle de partida (cache de disco + API)."""
    from services import sync_service

    return sync_service.load_detail(db_path, account_id, match_id)


def load_profile(account_id: int) -> Any:
    from services import sync_service

    return sync_service.load_profile(account_id)


def load_backups() -> list[dict]:
    """Copias de seguridad locales de la base."""
    from services import backup_service

    return backup_service.list_backups()


def load_match_players(db_path: str, account_id: int, match_ids: list[int]) -> Any:
    """Plantillas (12 jugadores con avatar y heroe) de las partidas pedidas."""
    from services import sync_service

    return sync_service.load_match_players(db_path, match_ids, account_id)
