"""Dashboard web del tracker de Deadlock (Streamlit).

    pip install -r requirements.txt
    python -m streamlit run dashboard.py
    python demo.py                        # lo mismo, con datos inventados

Lee la misma base SQLite que deadlock_tracker.py (DEADLOCK_DB, por defecto deadlock.db).
"""
from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from math import ceil
from statistics import median

import altair as alt
import pandas as pd
import streamlit as st

import deadlock_tracker as dt
import diseno

MIN_TREND = 5  # partidas mínimas para dibujar una tendencia
TEXTS = {
    "es": {
        "player_label": "SteamID64 o account_id",
        "sync_now": "Sincronizar ahora",
        "period": "Período",
        "period_all": "Todo el historial",
        "period_7": "Últimos 7 días",
        "period_30": "Últimos 30 días",
        "period_90": "Últimos 90 días",
        "hero_filter": "Héroes",
        "all_heroes": "Todos",
        "hours_played": "Horas jugadas",
        "hours_note": "Horas estimadas de las partidas guardadas; no son el total de horas de Steam.",
        "language": "Idioma",
        "language_help": "Selecciona un idioma",
        "loading_history": "Bajando partidas...",
        "sync_success": "La API devolvió {total} partidas, {new} nuevas.",
        "enter_player": "Ingresar un SteamID64 o account_id arriba y sincronizar.",
        "invalid_player": "Jugador no reconocido. Usa account_id, SteamID64, [U:1:N] o una URL /profiles/ de Steam.",
        "no_matches": "No hay partidas guardadas del jugador {account_id} en ese período. Usa «Sincronizar ahora».",
        "matches": "Partidas",
        "win_rate": "Win rate",
        "kda": "KDA",
        "average": "prom.",
        "streak": "Racha actual",
        "last_ten": "Últimas 10 partidas, de la más nueva a la más vieja.",
        "duration_avg": "Duración prom.",
        "trend_tab": "Evolución",
        "activity_tab": "Actividad",
        "heroes_tab": "Héroes",
        "matches_tab": "Partidas",
        "players_tab": "Jugadores",
        "trend_not_enough": "Hacen falta al menos {minimum} partidas para ver tendencias.",
        "trend_window": "Ventana móvil (partidas)",
        "trend_wr": "Win rate móvil ({window} partidas)",
        "trend_kda": "KDA móvil ({window} partidas)",
        "trend_wr_chart": "Win rate (%)",
        "trend_kda_chart": "KDA",
        "trend_explainer": "Cada punto resume las últimas {window} partidas; la línea punteada marca el 50%. El KDA es (kills + assists) / deaths.",
        "trend_reading": "En esta ventana: {rate}% de victorias y KDA {kda}.",
        "no_results": "Ninguna partida tiene resultado (victoria/derrota) todavía.",
        "daily_results": "Resultados por día",
        "hourly_win_rate": "Win rate por hora del día",
        "daily_games": "Partidas",
        "result": "Resultado",
        "wins": "Victorias",
        "losses": "Derrotas",
        "hour_local": "Hora del día (local)",
        "hour": "Hora",
        "hour_explainer": "Cada barra muestra tu porcentaje de victorias; el número encima es la cantidad de partidas. Solo se destacan patrones con al menos 5 partidas por hora.",
        "active_day": "Día con más partidas: {date} ({games} partidas, {wins} victorias).",
        "best_hour": "Mejor hora con muestra suficiente: {hour}:00 ({rate}% en {games} partidas).",
        "no_reliable_hour": "Aún no hay 5 partidas en ninguna hora; evita sacar conclusiones por hora.",
        "min_hero_games": "Mínimo de partidas por héroe",
        "hero_min_not_met": "Ningún héroe llega a ese mínimo de partidas.",
        "hero_assets_error": "No se pudieron cargar las imágenes oficiales de héroes ({error}).",
        "choose_hero": "Elige un héroe para ver sus objetos más usados en las partidas recientes.",
        "select_hero": "Seleccionar {hero}",
        "selected_hero_aria": "{hero} seleccionado",
        "hero_games": "Partidas del héroe",
        "hero_wr": "Win rate del héroe",
        "hero_kda": "KDA del héroe",
        "hero_avg_kda": "K / D / A promedio",
        "hero_wl": "Victorias / derrotas",
        "top_hero": "Tu héroe principal",
        "selected_hero": "Héroe seleccionado",
        "hero_feature_stats": "{games} partidas · {rate}% de victorias",
        "common_items": "Objetos más frecuentes (Top 8) · {hero}",
        "items_loading": "Buscando los objetos más usados en las últimas 20 partidas de este héroe...",
        "items_error": "No se pudieron cargar los datos de objetos ({error}).",
        "no_item_data": "No hay datos de objetos para las últimas partidas guardadas de este héroe.",
        "no_items": "No se registraron objetos comprados en las partidas analizadas.",
        "wiki_error": "No se pudieron cargar los iconos actuales de Deadlock Wiki; se usan los de respaldo ({error}).",
        "items_sample": "Compras registradas en {analyzed} de {sample} partidas recientes.",
        "page_matches": "Página de partidas",
        "page_range": "Partidas {start}–{end}",
        "details_loading": "Cargando estadísticas de la página actual...",
        "details_error": "No se pudieron cargar los datos detallados del API ({error}). Se muestran los datos guardados.",
        "rank_explainer": "El API da puestos oficiales para el Top 3. Los demás son estimaciones, calculadas con daño, K+A, souls, last hits y curación; no son una clasificación oficial.",
        "result_win": "Victoria",
        "result_loss": "Derrota",
        "result_unknown": "Sin resultado",
        "queue_missing": "Modo no disponible",
        "date_missing": "Fecha no disponible",
        "duration_missing": "Duración no disponible",
        "stat_kda": "K / D / A",
        "stat_souls": "Souls",
        "stat_last_hits": "Last hits",
        "stat_damage": "Daño a héroes",
        "stat_placement": "Puesto",
        "placement_missing": "Sin dato",
        "mvp": "MVP oficial: {hero}",
        "svp": "SVP estimado: {heroes}",
        "damage_lead": "Mayor daño del equipo",
        "farm_above": "Last hits/min sobre la mediana del equipo",
        "farm_below": "Last hits/min bajo la mediana del equipo",
        "souls_above": "Souls sobre la mediana del equipo",
        "souls_below": "Souls bajo la mediana del equipo",
        "roster": "Desglose de jugadores",
        "roster_missing": "El API no devolvió el desglose de jugadores para esta partida.",
        "hidden_king": "Hidden King",
        "archmother": "Archmother",
        "team_won": "Ganó",
        "roster_loading": "Cargando nombres, avatares y héroes de la partida...",
        "coaching": "Coaching · qué revisar",
        "coaching_caveat": "Son señales estadísticas, no una evaluación definitiva. Las medianas no ajustan por rol ni héroe.",
        "coach_deaths": "Tuviste más muertes que la mediana del equipo. Revisa esas peleas: ¿entraste sin apoyo o sin una salida disponible?",
        "coach_farm": "Tus last hits/min quedaron bajo la mediana del equipo. Revisa oleadas perdidas y prepara una ruta de farmeo antes de rotar.",
        "coach_damage": "Tu daño a héroes quedó bajo la mediana del equipo. Busca ventanas seguras cuando el rival gaste habilidades importantes.",
        "coach_no_signals": "No hay una señal clara para sugerir un cambio en este partido.",
        "players_intro": "Haz clic en el nombre de un jugador para cargar su perfil completo y ver cómo juega.",
        "players_loading": "Cargando los equipos de tus partidas...",
        "players_profiles_loading": "Cargando nombres y avatares de Steam...",
        "players_fetch_error": "No se pudieron cargar los equipos ({error}).",
        "players_found": "Se encontraron plantillas en {covered} de {total} partidas.",
        "players_limit": "Se usan las {count} partidas guardadas más recientes.",
        "players_display_limit": "Se muestran hasta {count} jugadores más frecuentes por lado.",
        "teammates": "Con tu equipo",
        "opponents": "En contra",
        "no_encounters": "No hay jugadores identificables en las plantillas disponibles.",
        "rank_at_match": "Rango registrado al inicio de la partida",
        "rank_unknown": "Rango no disponible",
        "player_card": "Jugador {account_id}",
        "encounter_games": "partidas",
        "encounter_record": "Tu récord",
        "lane_title": "Fase de líneas · primeros 10 min",
        "lane_button": "Analizar fase de líneas",
        "lane_loading": "Cargando datos de evolución de la partida...",
        "lane_error": "No se pudieron cargar los datos de fase de líneas ({error}).",
        "lane_no_data": "La API no tiene datos de evolución suficientes para comparar los primeros 10 minutos.",
        "lane_explainer": "Compara la última muestra disponible hasta los 10:00 con la mediana de tu equipo. Es una referencia general, no está ajustada por rol o héroe; los creep kills son acumulados en cada muestra.",
        "lane_snapshot": "Última muestra: {time}.",
        "lane_assigned": "Línea asignada: {lane}",
        "lane_median": "Mediana del equipo: {value}",
        "lane_time": "Muestra a los {time}",
        "lane_net_worth": "Net worth",
        "lane_kda": "K + A",
        "lane_deaths": "Muertes",
        "lane_damage": "Daño a héroes",
        "lane_creep_kills": "Creeps eliminados",
        "lane_behind_economy": "Tu net worth estaba bajo la mediana del equipo. Revisa si las rotaciones o la presión rival retrasaron tu economía.",
        "lane_deaths_above": "Tenías más muertes que la mediana del equipo. Revisa si peleaste sin apoyo o sin una salida.",
        "lane_damage_below": "Tu daño a héroes estaba bajo la mediana del equipo. Busca intercambios seguros, considerando tu rol y héroe.",
        "lane_farm_below": "Tus creep kills estaban bajo la mediana del equipo en esta muestra. Revisa oleadas perdidas y rutas de farmeo.",
        "lane_no_signals": "No aparece una diferencia clara frente a la mediana del equipo en esta muestra.",
        "profile_unavailable": "Perfil privado o no disponible",
        "steam_profile": "Perfil de Steam",
        "unknown": "Desconocido",
        "api_error": "Error de la API",
        "database_error": "No se pudo abrir {path}: {error}",
    },
    "en": {
        "player_label": "SteamID64 or account ID",
        "sync_now": "Sync now",
        "period": "Period",
        "period_all": "All time",
        "period_7": "Last 7 days",
        "period_30": "Last 30 days",
        "period_90": "Last 90 days",
        "hero_filter": "Heroes",
        "all_heroes": "All",
        "hours_played": "Hours played",
        "hours_note": "Estimated from saved matches; this is not Steam's lifetime playtime.",
        "language": "Language",
        "language_help": "Choose a language",
        "loading_history": "Loading matches...",
        "sync_success": "The API returned {total} matches, {new} new.",
        "enter_player": "Enter a SteamID64 or account ID above, then sync.",
        "invalid_player": "Player not recognized. Use an account ID, SteamID64, [U:1:N], or a Steam /profiles/ URL.",
        "no_matches": "No saved matches for player {account_id} in this period. Select “Sync now”.",
        "matches": "Matches",
        "win_rate": "Win rate",
        "kda": "KDA",
        "average": "avg.",
        "streak": "Current streak",
        "last_ten": "Last 10 matches, newest first.",
        "duration_avg": "Avg. duration",
        "trend_tab": "Trends",
        "activity_tab": "Activity",
        "heroes_tab": "Heroes",
        "matches_tab": "Matches",
        "players_tab": "Players",
        "trend_not_enough": "At least {minimum} matches are needed to show trends.",
        "trend_window": "Rolling window (matches)",
        "trend_wr": "Rolling win rate ({window} matches)",
        "trend_kda": "Rolling KDA ({window} matches)",
        "trend_wr_chart": "Win rate (%)",
        "trend_kda_chart": "KDA",
        "trend_explainer": "Each point summarizes the last {window} matches; the dotted line marks 50%. KDA is (kills + assists) / deaths.",
        "trend_reading": "In this window: {rate}% wins and {kda} KDA.",
        "no_results": "No matches have a win/loss result yet.",
        "daily_results": "Results by day",
        "hourly_win_rate": "Win rate by hour",
        "daily_games": "Matches",
        "result": "Result",
        "wins": "Wins",
        "losses": "Losses",
        "hour_local": "Local hour of day",
        "hour": "Hour",
        "hour_explainer": "Each bar shows your win rate; the number above it is the match count. Only hours with at least 5 matches are highlighted as meaningful.",
        "active_day": "Most active day: {date} ({games} matches, {wins} wins).",
        "best_hour": "Best-supported hour: {hour}:00 ({rate}% across {games} matches).",
        "no_reliable_hour": "No hour has 5 matches yet; avoid drawing conclusions by hour.",
        "min_hero_games": "Minimum matches per hero",
        "hero_min_not_met": "No hero meets that match minimum.",
        "hero_assets_error": "Could not load official hero art ({error}).",
        "choose_hero": "Choose a hero to see the most-used items from recent matches.",
        "select_hero": "Select {hero}",
        "selected_hero_aria": "{hero} selected",
        "hero_games": "Hero matches",
        "hero_wr": "Hero win rate",
        "hero_kda": "Hero KDA",
        "hero_avg_kda": "Avg. K / D / A",
        "hero_wl": "Wins / losses",
        "top_hero": "Your main hero",
        "selected_hero": "Selected hero",
        "hero_feature_stats": "{games} matches · {rate}% win rate",
        "common_items": "Most-used items (Top 8) · {hero}",
        "items_loading": "Loading items from this hero’s last 20 matches...",
        "items_error": "Could not load item data ({error}).",
        "no_item_data": "No item data is available for this hero’s saved recent matches.",
        "no_items": "No purchased items were recorded in the analyzed matches.",
        "wiki_error": "Could not load current Deadlock Wiki icons; showing fallbacks ({error}).",
        "items_sample": "Purchases recorded in {analyzed} of {sample} recent matches.",
        "page_matches": "Match page",
        "page_range": "Matches {start}–{end}",
        "details_loading": "Loading stats for this page...",
        "details_error": "Could not load detailed API data ({error}). Showing saved match data.",
        "rank_explainer": "The API supplies official placements for the top three. The rest are estimates based on damage, K+A, souls, last hits, and healing—not official rankings.",
        "result_win": "Win",
        "result_loss": "Loss",
        "result_unknown": "No result",
        "queue_missing": "Mode unavailable",
        "date_missing": "Date unavailable",
        "duration_missing": "Duration unavailable",
        "stat_kda": "K / D / A",
        "stat_souls": "Souls",
        "stat_last_hits": "Last hits",
        "stat_damage": "Hero damage",
        "stat_placement": "Placement",
        "placement_missing": "No data",
        "mvp": "Official MVP: {hero}",
        "svp": "Estimated SVP: {heroes}",
        "damage_lead": "Most hero damage on team",
        "farm_above": "Last hits/min above team median",
        "farm_below": "Last hits/min below team median",
        "souls_above": "Souls above team median",
        "souls_below": "Souls below team median",
        "roster": "Player breakdown",
        "roster_missing": "The API did not return player details for this match.",
        "hidden_king": "The Hidden King",
        "archmother": "The Archmother",
        "team_won": "Won",
        "roster_loading": "Loading match player names, avatars, and hero art...",
        "coaching": "Coaching · what to review",
        "coaching_caveat": "These are statistical signals, not definitive evaluations. Team medians are not adjusted for role or hero.",
        "coach_deaths": "Your deaths were above the team median. Review those fights: did you engage without backup or an escape available?",
        "coach_farm": "Your last hits/min were below the team median. Review missed waves and plan a farming route before rotating.",
        "coach_damage": "Your hero damage was below the team median. Look for safe windows after opponents spend key abilities.",
        "coach_no_signals": "There is no clear statistical signal for a change in this match.",
        "players_intro": "Click a player's name to load their full profile and see how they play.",
        "players_loading": "Loading your match rosters...",
        "players_profiles_loading": "Loading Steam names and avatars...",
        "players_fetch_error": "Could not load match rosters ({error}).",
        "players_found": "Rosters were found in {covered} of {total} matches.",
        "players_limit": "Using the {count} most recent saved matches.",
        "players_display_limit": "Showing up to the {count} most frequently encountered players per side.",
        "teammates": "On your team",
        "opponents": "Opponents",
        "no_encounters": "No identifiable players were found in the available rosters.",
        "rank_at_match": "Rank recorded at match start",
        "rank_unknown": "Rank unavailable",
        "player_card": "Player {account_id}",
        "encounter_games": "matches",
        "encounter_record": "Your record",
        "lane_title": "Laning phase · first 10 min",
        "lane_button": "Analyze laning phase",
        "lane_loading": "Loading match progression data...",
        "lane_error": "Could not load laning-phase data ({error}).",
        "lane_no_data": "The API has no progression data to compare the first 10 minutes.",
        "lane_explainer": "Compares the latest available sample up to 10:00 with your team's median. This is a broad comparison, not adjusted for role or hero; creep kills are cumulative at each sample.",
        "lane_snapshot": "Latest sample: {time}.",
        "lane_assigned": "Assigned lane: {lane}",
        "lane_median": "Team median: {value}",
        "lane_time": "Snapshot at {time}",
        "lane_net_worth": "Net worth",
        "lane_kda": "K + A",
        "lane_deaths": "Deaths",
        "lane_damage": "Hero damage",
        "lane_creep_kills": "Creep kills",
        "lane_behind_economy": "Your net worth was below the team median. Review whether rotations or enemy pressure delayed your economy.",
        "lane_deaths_above": "Your deaths were above the team median. Review whether you fought without backup or an escape.",
        "lane_damage_below": "Your hero damage was below the team median. Look for safe trades, considering your role and hero.",
        "lane_farm_below": "Your creep kills were below the team median at this sample. Review missed waves and farming routes.",
        "lane_no_signals": "This sample shows no clear difference from the team median.",
        "profile_unavailable": "Profile private or unavailable",
        "steam_profile": "Steam profile",
        "unknown": "Unknown",
        "api_error": "API error",
        "database_error": "Could not open {path}: {error}",
    },
}


def tx(language: str, key: str, **values) -> str:
    return TEXTS[language][key].format(**values)


# ------------------------------------------------------------- datos (puros)
def hero_label(hero_id, names: dict) -> str:
    return "?" if pd.isna(hero_id) else names.get(int(hero_id), f"Hero {int(hero_id)}")


def to_frame(rows: list, names: dict, tz=None) -> pd.DataFrame:
    """Partidas -> DataFrame de la más vieja a la más nueva, con hora local (sin zona)."""
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["hero"] = df["hero_id"].map(lambda h: hero_label(h, names))
    df["when"] = (
        pd.to_datetime(df["start_time"], unit="s", utc=True)
        .dt.tz_convert(tz or datetime.now().astimezone().tzinfo)
        .dt.tz_localize(None)
    )
    for col in ("kills", "deaths", "assists"):
        df[col] = df[col].fillna(0)
    return df.sort_values(["when", "match_id"]).reset_index(drop=True)


def trend(df: pd.DataFrame, window: int) -> pd.DataFrame:
    """Win rate (%) y KDA móviles sobre las últimas `window` partidas."""
    m = min(window, MIN_TREND)

    def roll(s):
        return s.rolling(window, min_periods=m)

    return pd.DataFrame(
        {
            "n": range(1, len(df) + 1),
            "when": df["when"],
            "hero": df["hero"],
            "wr": roll(df["won"].astype(float)).mean() * 100,
            "kda": roll(df["kills"] + df["assists"]).sum() / roll(df["deaths"]).sum().clip(lower=1),
        }
    )


def daily_results(df: pd.DataFrame) -> pd.DataFrame:
    """Victorias y derrotas por día local."""
    d = df[df["won"].notna()]
    g = d.groupby(d["when"].dt.normalize())["won"].agg(["sum", "count"])
    return pd.DataFrame(
        {
            "day": g.index,
            "Victorias": g["sum"].astype(int).to_numpy(),
            "Derrotas": (g["count"] - g["sum"]).astype(int).to_numpy(),
        }
    )


def hourly_winrate(df: pd.DataFrame) -> pd.DataFrame:
    """Win rate (%) y cantidad de partidas por hora local del día (24 filas)."""
    d = df[df["won"].notna()]
    g = d.groupby(d["when"].dt.hour)["won"].agg(wr="mean", games="count").reindex(range(24))
    g["wr"] = g["wr"] * 100
    g["games"] = g["games"].fillna(0).astype(int)
    g.index.name = "hour"
    return g.reset_index()


def hero_frame(rows: list, names: dict, min_games: int = 1) -> pd.DataFrame:
    """Un renglón por héroe, por partidas jugadas y luego win rate."""
    heroes = [h for h in dt.by_hero(rows, names) if h["matches"] >= min_games]
    cols = ["hero", "games", "wins", "losses", "wr", "kda", "k", "d", "a"]
    data = [
        {
            "hero": h["hero"], "games": h["matches"], "wins": h["wins"], "losses": h["losses"],
            "wr": None if h["win_rate"] is None else h["win_rate"] * 100,
            "kda": h["kda"], "k": h["avg_kills"], "d": h["avg_deaths"], "a": h["avg_assists"],
        }
        for h in heroes
    ]
    return (
        pd.DataFrame(data, columns=cols)
        .sort_values(["games", "wr"], ascending=[False, False], na_position="last")
        .reset_index(drop=True)
    )


def recent_hero_match_samples(rows: list, limit: int = 20) -> dict[int, list[int]]:
    """IDs de las partidas más recientes por héroe; `rows` ya está ordenado de nuevo a viejo."""
    samples = {}
    seen = set()
    for row in rows:
        hero_id, match_id = row.get("hero_id"), row.get("match_id")
        if hero_id is None or match_id is None:
            continue
        try:
            hero_id, match_id = int(hero_id), int(match_id)
        except (TypeError, ValueError):
            continue
        hero_matches = samples.setdefault(hero_id, [])
        if match_id in seen or len(hero_matches) >= limit:
            continue
        hero_matches.append(match_id)
        seen.add(match_id)
    return samples


def common_items_by_hero(
    rows: list,
    metadata: list,
    item_catalog: dict,
    account_id: int,
    limit: int = 20,
) -> dict[int, dict]:
    """Frecuencia por partida de los objetos del jugador en su muestra reciente por héroe."""
    samples = recent_hero_match_samples(rows, limit)
    match_heroes = {match_id: hero_id for hero_id, ids in samples.items() for match_id in ids}
    analyzed = {hero_id: 0 for hero_id in samples}
    counts = {hero_id: {} for hero_id in samples}

    def as_int(value):
        if isinstance(value, bool):
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    for match in metadata:
        if not isinstance(match, dict):
            continue
        match_id = as_int(match.get("match_id"))
        hero_id = match_heroes.get(match_id)
        players = match.get("players")
        if hero_id is None or not isinstance(players, list):
            continue
        player = next(
            (
                p for p in players
                if isinstance(p, dict) and as_int(p.get("account_id")) == account_id
            ),
            None,
        )
        if player is None:
            continue
        items = player.get("items")
        if isinstance(items, dict):
            items = list(items.values())
        if not isinstance(items, list):
            continue
        analyzed[hero_id] += 1
        seen_items = {}
        for item in items:
            if isinstance(item, dict):
                item_id = next(
                    (
                        item_id
                        for item_id in (
                            as_int(item.get("item_id")),
                            as_int(item.get("upgrade_id")),
                            as_int(item.get("id")),
                        )
                        if item_id is not None
                    ),
                    None,
                )
                item_name = item.get("name") or item.get("item_name")
            elif isinstance(item, str):
                item_id, item_name = None, item
            else:
                item_id, item_name = as_int(item), None
            catalog_item = item_catalog.get(item_id, {}) if item_id is not None else {}
            name = item_name if isinstance(item_name, str) and item_name else catalog_item.get("name")
            if not isinstance(name, str) or not name:
                continue
            image_url = catalog_item.get("image_url")
            seen_items.setdefault(name.casefold(), {"name": name, "image_url": image_url})
        for key, item in seen_items.items():
            entry = counts[hero_id].setdefault(
                key, {"name": item["name"], "image_url": item["image_url"], "games": 0}
            )
            entry["games"] += 1

    return {
        hero_id: {
            "sample_games": len(ids),
            "analyzed_games": analyzed[hero_id],
            "items": sorted(
                counts[hero_id].values(),
                key=lambda item: (-item["games"], item["name"].casefold()),
            ),
        }
        for hero_id, ids in samples.items()
    }


def hero_portrait(visuals: dict, win_rate) -> tuple[str | None, bool]:
    """Choose the state portrait at the requested strict win-rate thresholds."""
    try:
        rate = float(win_rate)
    except (TypeError, ValueError):
        rate = None
    if rate is not None and rate > 55:
        image = visuals.get("gloat_portrait_url")
        if image:
            return image, True
    elif rate is not None and rate < 35:
        image = visuals.get("critical_portrait_url")
        if image:
            return image, True
    image = visuals.get("portrait_url")
    return image, bool(image)


def match_queue_label(match: dict, language: str = "es") -> str:
    """Turn API mode names into labels while keeping unknown modes readable."""
    game_mode = str(match.get("game_mode") or "").strip()
    match_mode = str(match.get("match_mode") or "").strip()
    mode_key = game_mode.casefold().replace("_", "").replace(" ", "")
    match_key = match_mode.casefold().replace("_", "").replace(" ", "")
    if "streetbrawl" in mode_key:
        return "Street Brawl" if language == "en" else "Pelea callejera"
    if match_key == "ranked":
        return "Ranked" if language == "en" else "Clasificatoria"
    if mode_key in ("normal", "standard") and match_key in ("unranked", ""):
        return "Standard" if language == "en" else "Estándar"
    parts = [part for part in (match_mode, game_mode) if part]
    fallback = "Mode unavailable" if language == "en" else "Modo no disponible"
    return " · ".join(parts) if parts else fallback


def _number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if pd.notna(number) else None


def _team_number(value):
    if isinstance(value, str):
        text = value.strip().casefold()
        if text in ("team0", "team 0"):
            return 0
        if text in ("team1", "team 1"):
            return 1
    number = _number(value)
    return int(number) if number in (0, 1) else None


def _player_account_id(player: dict) -> int | None:
    value = player.get("account_id")
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        account_id = value
    elif isinstance(value, float) and value.is_integer():
        account_id = int(value)
    else:
        try:
            account_id = int(str(value).strip())
        except (TypeError, ValueError):
            return None
    return account_id if account_id >= 0 else None


_RANK_TIERS = {
    1: "Initiate",
    2: "Seeker",
    3: "Acolyte",
    4: "Sentinel",
    5: "Mystic",
    6: "Ritualist",
    7: "Emissary",
    8: "Oracle",
    9: "Phantom",
    10: "Ascendant",
    11: "Eternus",
}
_RANK_SUBRANKS = ("I", "II", "III", "IV", "V", "VI")


def _rank_label(value) -> str | None:
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        number = _number(value)
        if number is None:
            return value
    else:
        number = _number(value)
    if number is None or not number.is_integer():
        return None
    display_rank = int(number)
    if display_rank == 0:
        return "Obscurus"
    tier, subrank = divmod(display_rank, 10)
    if tier in _RANK_TIERS and 1 <= subrank <= len(_RANK_SUBRANKS):
        return f"{_RANK_TIERS[tier]} {_RANK_SUBRANKS[subrank - 1]}"
    return None


def _player_rank(player: dict) -> str | None:
    for key in ("player_rank_initial_display_rank", "starting_rank", "rank"):
        value = player.get(key)
        if isinstance(value, dict):
            value = next(
                (
                    value.get(name)
                    for name in ("name", "rank_name", "display_name", "label", "tier", "rank")
                    if value.get(name) is not None
                ),
                None,
            )
        rank = _rank_label(value)
        if rank:
            return rank
    return None


def aggregate_encounters(
    rows: list,
    matches: list,
    account_id: int,
) -> tuple[dict[str, list[dict]], int]:
    """Aggregate saved match outcomes with each identifiable teammate and opponent."""
    rows_by_id = {
        int(row["match_id"]): row
        for row in rows
        if row.get("match_id") is not None
    }
    encounters = {}
    covered = 0
    for match in matches:
        if not isinstance(match, dict):
            continue
        match_id = _number(match.get("match_id"))
        row = rows_by_id.get(int(match_id)) if match_id is not None else None
        players = match.get("players")
        if row is None or not isinstance(players, list):
            continue
        subject = next(
            (player for player in players
             if isinstance(player, dict) and _player_account_id(player) == account_id),
            None,
        )
        if subject is None:
            continue
        covered += 1
        subject_team = _team_number(row.get("player_team"))
        if subject_team is None:
            subject_team = _team_number(subject.get("team"))
        if subject_team is None:
            continue

        won = _number(row.get("won"))
        winner = _team_number(match.get("winning_team"))
        if won is None and winner is not None:
            won = float(subject_team == winner)
        started = _number(row.get("start_time")) or 0

        for player in players:
            if not isinstance(player, dict):
                continue
            other_id = _player_account_id(player)
            other_team = _team_number(player.get("team"))
            if other_id is None or other_id == account_id or other_team is None:
                continue
            kind = "teammates" if other_team == subject_team else "opponents"
            encounter = encounters.setdefault(
                (kind, other_id),
                {
                    "account_id": other_id,
                    "name": next(
                        (
                            player.get(name)
                            for name in ("personaname", "persona_name", "name")
                            if isinstance(player.get(name), str) and player.get(name).strip()
                        ),
                        None,
                    ),
                    "rank": None,
                    "games": 0,
                    "wins": 0,
                    "losses": 0,
                    "last_seen": 0,
                    "last_hero_id": None,
                },
            )
            encounter["games"] += 1
            if won == 1:
                encounter["wins"] += 1
            elif won == 0:
                encounter["losses"] += 1
            if started >= encounter["last_seen"]:
                encounter["last_seen"] = started
                encounter["rank"] = _player_rank(player) or encounter["rank"]
                encounter["last_hero_id"] = player.get("hero_id")
                encounter["name"] = encounter["name"] or next(
                    (
                        player.get(name)
                        for name in ("personaname", "persona_name", "name")
                        if isinstance(player.get(name), str) and player.get(name).strip()
                    ),
                    None,
                )

    grouped = {"teammates": [], "opponents": []}
    for (kind, _), encounter in encounters.items():
        grouped[kind].append(encounter)
    for entries in grouped.values():
        entries.sort(key=lambda item: (-item["games"], (item["name"] or "").casefold(), item["account_id"]))
    return grouped, covered


def _timeline_samples(player: dict, max_seconds: int) -> list[dict]:
    samples = player.get("stats") or player.get("player_stats")
    if isinstance(samples, dict):
        samples = list(samples.values())
    if not isinstance(samples, list):
        return []
    valid = []
    for sample in samples:
        if not isinstance(sample, dict):
            continue
        seconds = next(
            (
                _number(sample.get(key))
                for key in ("time_stamp_s", "time", "time_s", "game_time_s")
                if _number(sample.get(key)) is not None
            ),
            None,
        )
        if seconds is None or seconds < 0 or seconds > max_seconds:
            continue
        valid.append({**sample, "elapsed_s": seconds})
    return sorted(valid, key=lambda sample: sample["elapsed_s"])


def laning_analysis(players: list, account_id: int, max_seconds: int = 600) -> dict | None:
    """Compare the subject's last shared early-game sample with available teammates."""
    subject = next(
        (player for player in players
         if isinstance(player, dict) and _player_account_id(player) == account_id),
        None,
    )
    if subject is None:
        return None
    subject_team = _team_number(subject.get("team"))
    if subject_team is None:
        return None
    team = [
        player for player in players
        if isinstance(player, dict) and _team_number(player.get("team")) == subject_team
    ]
    samples_by_id = {
        _player_account_id(player): _timeline_samples(player, max_seconds)
        for player in team
        if _player_account_id(player) is not None
    }
    subject_id = _player_account_id(subject)
    subject_samples = samples_by_id.get(subject_id, [])
    if not subject_samples:
        return None
    populated = [samples for samples in samples_by_id.values() if samples]
    snapshot_time = min(samples[-1]["elapsed_s"] for samples in populated)
    snapshots = {
        player_id: next(
            sample for sample in reversed(samples)
            if sample["elapsed_s"] <= snapshot_time
        )
        for player_id, samples in samples_by_id.items()
        if any(sample["elapsed_s"] <= snapshot_time for sample in samples)
    }
    subject_snapshot = snapshots.get(subject_id)
    if subject_snapshot is None:
        return None

    def metric(sample: dict, keys: tuple[str, ...]) -> float | None:
        return next(
            (_number(sample.get(key)) for key in keys if _number(sample.get(key)) is not None),
            None,
        )

    values = {
        "net_worth": metric(subject_snapshot, ("net_worth",)),
        "kills": metric(subject_snapshot, ("kills",)),
        "assists": metric(subject_snapshot, ("assists",)),
        "deaths": metric(subject_snapshot, ("deaths",)),
        "damage": metric(subject_snapshot, ("player_damage", "hero_damage")),
        "creep_kills": metric(subject_snapshot, ("creep_kills",)),
    }
    if values["kills"] is not None and values["assists"] is not None:
        values["kills_assists"] = values["kills"] + values["assists"]
    else:
        values["kills_assists"] = None

    teammates = [
        sample for player_id, sample in snapshots.items()
        if player_id != subject_id
    ]
    medians = {}
    for key, fields in (
        ("net_worth", ("net_worth",)),
        ("deaths", ("deaths",)),
        ("damage", ("player_damage", "hero_damage")),
        ("creep_kills", ("creep_kills",)),
    ):
        team_values = [
            value for sample in teammates
            if (value := metric(sample, fields)) is not None
        ]
        medians[key] = median(team_values) if team_values else None
    return {
        "time": snapshot_time,
        "lane": subject.get("assigned_lane"),
        "values": values,
        "medians": medians,
        "teammate_samples": len(teammates),
    }


def _render_laning_section(row: dict, match: dict, account_id: int, language: str) -> None:
    match_id = int(row["match_id"])
    visible_key = f"lane-visible-{match_id}"
    error_key = f"lane-error-{match_id}"
    if st.button(tx(language, "lane_button"), key=f"lane-button-{match_id}"):
        st.session_state[visible_key] = True
        st.session_state.pop(error_key, None)
    if not st.session_state.get(visible_key):
        return
    saved_error = st.session_state.get(error_key)
    if saved_error:
        st.warning(saved_error)
        return
    try:
        with st.spinner(tx(language, "lane_loading")):
            results = _cached_match_progression(match_id)
    except (dt.ApiError, ValueError) as err:
        message = tx(language, "lane_error", error=_localized_error(err, language))
        st.session_state[error_key] = message
        st.warning(message)
        return
    progression = next(
        (
            item for item in results
            if isinstance(item, dict) and _number(item.get("match_id")) == match_id
        ),
        {},
    )
    players = progression.get("players")
    if not isinstance(players, list):
        players = match.get("players")
    analysis = laning_analysis(players if isinstance(players, list) else [], account_id)
    if analysis is None:
        st.info(tx(language, "lane_no_data"))
        return

    st.caption(tx(
        language,
        "lane_time",
        time=dt.fmt_dur(analysis["time"]),
    ))
    if analysis["lane"] is not None:
        st.caption(tx(language, "lane_assigned", lane=analysis["lane"]))
    st.caption(tx(language, "lane_explainer"))
    values, medians = analysis["values"], analysis["medians"]

    def show_value(value):
        return "-" if value is None else f"{int(value):,}"

    columns = st.columns(5)
    for column, key, label_key in zip(
        columns,
        ("net_worth", "kills_assists", "deaths", "damage", "creep_kills"),
        ("lane_net_worth", "lane_kda", "lane_deaths", "lane_damage", "lane_creep_kills"),
    ):
        median_value = medians.get(key)
        delta = (
            tx(language, "lane_median", value=show_value(median_value))
            if median_value is not None
            else None
        )
        column.metric(
            tx(language, label_key),
            show_value(values.get(key)),
            delta,
            delta_color="off",
            delta_arrow="off",
        )

    signals = []
    if medians["net_worth"] is not None and values["net_worth"] is not None:
        if values["net_worth"] < medians["net_worth"]:
            signals.append(tx(language, "lane_behind_economy"))
    if medians["deaths"] is not None and values["deaths"] is not None:
        if values["deaths"] > medians["deaths"]:
            signals.append(tx(language, "lane_deaths_above"))
    if medians["damage"] is not None and values["damage"] is not None:
        if values["damage"] < medians["damage"]:
            signals.append(tx(language, "lane_damage_below"))
    if medians["creep_kills"] is not None and values["creep_kills"] is not None:
        if values["creep_kills"] < medians["creep_kills"]:
            signals.append(tx(language, "lane_farm_below"))
    if signals:
        for signal in signals:
            st.markdown(f"- {signal}")
    else:
        st.info(tx(language, "lane_no_signals"))


def match_player_analysis(players: list, player_account_id: int) -> list[dict]:
    """Combine official top-three ranks with a transparent, stat-based estimate for others."""
    prepared = []
    for raw in players:
        if not isinstance(raw, dict):
            continue
        final_stats = raw.get("final_stats")
        final_stats = final_stats if isinstance(final_stats, dict) else {}
        kills = _number(raw.get("kills"))
        assists = _number(raw.get("assists"))
        rank = _number(raw.get("mvp_rank"))
        prepared.append(
            {
                **raw,
                "team_number": _team_number(raw.get("team")),
                "kills_value": kills,
                "deaths_value": _number(raw.get("deaths")),
                "assists_value": assists,
                "net_worth_value": _number(raw.get("net_worth", final_stats.get("net_worth"))),
                "last_hits_value": _number(raw.get("last_hits")),
                "damage_value": _number(final_stats.get("player_damage", raw.get("player_damage"))),
                "healing_value": _number(final_stats.get("player_healing", raw.get("player_healing"))),
                "official_rank": int(rank) if rank is not None and rank in (1, 2, 3) else None,
                "account_id_value": _player_account_id(raw),
                "estimated_score": 0.0,
                "score_weight": 0.0,
            }
        )

    metrics = (
        ("damage_value", 0.35),
        ("kills_value", 0.15),
        ("assists_value", 0.10),
        ("net_worth_value", 0.20),
        ("last_hits_value", 0.15),
        ("healing_value", 0.05),
    )
    for key, weight in metrics:
        available = [player[key] for player in prepared if player[key] is not None]
        if not available:
            continue
        for player in prepared:
            value = player[key]
            if value is None:
                continue
            lower = sum(other < value for other in available)
            ties = sum(other == value for other in available)
            percentile = 0.5 if len(available) == 1 else (lower + (ties - 1) / 2) / (len(available) - 1)
            player["estimated_score"] += weight * percentile
            player["score_weight"] += weight

    used_ranks = {player["official_rank"] for player in prepared if player["official_rank"] is not None}
    remaining_ranks = [rank for rank in range(1, len(prepared) + 1) if rank not in used_ranks]
    estimated = [
        player for player in prepared
        if player["official_rank"] is None and player["score_weight"] > 0
    ]
    def estimated_order(player):
        slot = _number(player.get("player_slot"))
        return -(player["estimated_score"] / player["score_weight"]), slot if slot is not None else 10**9

    estimated.sort(key=estimated_order)
    for player, rank in zip(estimated, remaining_ranks):
        player["placement"] = rank
        player["placement_source"] = "estimated"
    for player in prepared:
        if player["official_rank"] is not None:
            player["placement"] = player["official_rank"]
            player["placement_source"] = "official"
        player["is_subject"] = (
            player["account_id_value"] == int(player_account_id)
        )
    return prepared


def match_player_insights(
    players: list[dict],
    subject: dict,
    duration_s,
    language: str = "es",
) -> list[str]:
    """Describe only measurable comparisons to the player's own team."""
    team_number = subject.get("team_number")
    if team_number is None:
        return []
    team = [p for p in players if p.get("team_number") == team_number]
    insights = []
    damage = subject.get("damage_value")
    team_damage = [p["damage_value"] for p in team if p.get("damage_value") is not None]
    if damage is not None and damage > 0 and team_damage and damage >= max(team_damage):
        insights.append(tx(language, "damage_lead"))

    duration = _number(duration_s)
    if duration and duration > 0:
        rates = [
            p["last_hits_value"] / (duration / 60)
            for p in team
            if p.get("last_hits_value") is not None
        ]
        own_last_hits = subject.get("last_hits_value")
        if rates and own_last_hits is not None:
            own_rate = own_last_hits / (duration / 60)
            team_median = median(rates)
            if own_rate > team_median:
                insights.append(tx(language, "farm_above"))
            elif own_rate < team_median:
                insights.append(tx(language, "farm_below"))

    net_worth = subject.get("net_worth_value")
    team_souls = [p["net_worth_value"] for p in team if p.get("net_worth_value") is not None]
    if net_worth is not None and team_souls:
        team_median = median(team_souls)
        if net_worth > team_median:
            insights.append(tx(language, "souls_above"))
        elif net_worth < team_median:
            insights.append(tx(language, "souls_below"))
    return insights


def coaching_signals(
    players: list[dict],
    subject: dict | None,
    duration_s,
    language: str = "es",
) -> list[str]:
    """Offer cautious suggestions only when three or more teammate observations exist."""
    if subject is None or subject.get("team_number") is None:
        return [tx(language, "coach_no_signals")]
    team = [p for p in players if p.get("team_number") == subject["team_number"]]
    suggestions = []

    deaths = [p["deaths_value"] for p in team if p.get("deaths_value") is not None]
    if len(deaths) >= 3 and subject.get("deaths_value") is not None:
        if subject["deaths_value"] > median(deaths):
            suggestions.append(tx(language, "coach_deaths"))

    duration = _number(duration_s)
    if duration is not None and duration > 0:
        farm_rates = [
            p["last_hits_value"] / (duration / 60)
            for p in team
            if p.get("last_hits_value") is not None
        ]
        own_last_hits = subject.get("last_hits_value")
        if len(farm_rates) >= 3 and own_last_hits is not None:
            if own_last_hits / (duration / 60) < median(farm_rates):
                suggestions.append(tx(language, "coach_farm"))

    damage = [p["damage_value"] for p in team if p.get("damage_value") is not None]
    if len(damage) >= 3 and subject.get("damage_value") is not None:
        if subject["damage_value"] < median(damage):
            suggestions.append(tx(language, "coach_damage"))
    return suggestions or [tx(language, "coach_no_signals")]


# ------------------------------------------------------------------- gráficos
def _tema(grafico):
    """Ejes, leyenda y textos con los colores del tema, sin marco alrededor del gráfico."""
    return (
        grafico.configure_axis(
            labelColor=diseno.CREMA_SUAVE,
            titleColor=diseno.CREMA_SUAVE,
            labelFont=diseno.FUENTE_TEXTO,
            titleFont=diseno.FUENTE_TEXTO,
            gridColor=diseno.LINEA,
            domainColor=diseno.LINEA,
            tickColor=diseno.LINEA,
        )
        .configure_legend(
            labelColor=diseno.CREMA_SUAVE,
            titleColor=diseno.CREMA_SUAVE,
            labelFont=diseno.FUENTE_TEXTO,
            titleFont=diseno.FUENTE_TEXTO,
        )
        .configure_view(strokeWidth=0)
    )


def _rule(value, axis: str):
    """Línea de referencia punteada, por ejemplo el 50 % de win rate."""
    return (
        alt.Chart(pd.DataFrame({axis: [value]}))
        .mark_rule(color=diseno.CREMA_SUAVE, strokeDash=[4, 4], strokeWidth=1)
        .encode(**{axis: f"{axis}:Q"})
    )


def line_chart(
    data: pd.DataFrame,
    y: str,
    title: str,
    fmt: str,
    rule=None,
    language: str = "es",
):
    d = data.dropna(subset=[y])
    base = alt.Chart(d).encode(
        x=alt.X("n:Q", title="Match #" if language == "en" else "Partida #", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y(f"{y}:Q", title=title, scale=alt.Scale(zero=False)),
    )
    campos = [
        alt.Tooltip("n:Q", title="Match #" if language == "en" else "Partida #"),
        alt.Tooltip("when:T", title="Date" if language == "en" else "Fecha", format="%Y-%m-%d %H:%M"),
        alt.Tooltip("hero:N", title="Hero" if language == "en" else "Héroe"),
        alt.Tooltip(f"{y}:Q", title=title, format=fmt),
    ]
    # Al pasar el mouse: se marca la partida más cercana, con su guía y su detalle.
    cerca = alt.selection_point(name="cerca", nearest=True, on="mouseover", fields=["n"], empty=False)
    linea = base.mark_line(color=diseno.DATO, strokeWidth=2.5)
    captura = base.mark_point(opacity=0, size=400).encode(tooltip=campos).add_params(cerca)
    guia = (
        alt.Chart(d)
        .mark_rule(color=diseno.CREMA_SUAVE, strokeWidth=1)
        .encode(x="n:Q", opacity=alt.condition(cerca, alt.value(0.6), alt.value(0)))
    )
    punto = base.mark_point(filled=True, color=diseno.DATO, size=70, stroke=diseno.FONDO, strokeWidth=2).encode(
        opacity=alt.condition(cerca, alt.value(1), alt.value(0))
    )
    capas = [linea, captura, guia, punto]
    if rule is not None:
        capas.insert(0, _rule(rule, "y"))
    return _tema(alt.layer(*capas).properties(height=260))


def daily_chart(daily: pd.DataFrame, language: str = "es"):
    long = daily.melt("day", var_name="Resultado", value_name="Partidas")
    labels = {
        "Victorias": tx(language, "wins"),
        "Derrotas": tx(language, "losses"),
    }
    long["Resultado"] = long["Resultado"].map(labels)
    wins, losses = labels["Victorias"], labels["Derrotas"]
    grafico = (
        alt.Chart(long)
        .mark_bar(stroke=diseno.FONDO, strokeWidth=0.5, size=6, opacity=1)
        .encode(
            x=alt.X("day:T", timeUnit="yearmonthdate", title="Day" if language == "en" else "Día"),
            y=alt.Y("Partidas:Q", title=tx(language, "daily_games"), axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                "Resultado:N",
                title=tx(language, "result"),
                scale=alt.Scale(
                    domain=[wins, losses],
                    range=[diseno.RESULTADO_VICTORIA, diseno.RESULTADO_DERROTA],
                ),
                legend=alt.Legend(orient="top", title=tx(language, "result")),
            ),
            tooltip=[
                alt.Tooltip("day:T", title="Day" if language == "en" else "Día", format="%Y-%m-%d"),
                alt.Tooltip("Resultado:N", title=tx(language, "result")),
                alt.Tooltip("Partidas:Q", title=tx(language, "daily_games")),
            ],
        )
        .properties(height=260)
    )
    return _tema(grafico)


def hourly_chart(hourly: pd.DataFrame, language: str = "es"):
    chart_data = hourly.copy()
    chart_data["bar_color"] = [
        "neutral" if games < 5 or pd.isna(rate) else "win" if rate >= 50 else "loss"
        for games, rate in zip(chart_data["games"], chart_data["wr"])
    ]
    bars = (
        alt.Chart(chart_data)
        .mark_bar(stroke=diseno.FONDO, strokeWidth=1)
        .encode(
            x=alt.X("hour:O", title=tx(language, "hour_local"), axis=alt.Axis(labelAngle=0)),
            y=alt.Y("wr:Q", title=f"{tx(language, 'win_rate')} (%)", scale=alt.Scale(domain=[0, 100])),
            color=alt.Color(
                "bar_color:N",
                scale=alt.Scale(
                    domain=["win", "loss", "neutral"],
                    range=[diseno.ESTADO_BUENO, diseno.ESTADO_MALO, diseno.LINEA],
                ),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("hour:O", title=tx(language, "hour")),
                alt.Tooltip("games:Q", title=tx(language, "matches")),
                alt.Tooltip("wr:Q", title=f"{tx(language, 'win_rate')} (%)", format=".1f"),
            ],
        )
    )
    labels = (  # nº de partidas sobre cada barra (también marca las barras de 0%)
        alt.Chart(chart_data)
        .mark_text(dy=-7, fontSize=11, color=diseno.CREMA_SUAVE)
        .encode(x="hour:O", y="wr:Q", text="games:Q")
    )
    return _tema(alt.layer(bars, _rule(50, "y"), labels).properties(height=240))


def show(chart) -> None:
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:  # Streamlit viejo, sin `width`
        st.altair_chart(chart, use_container_width=True)


# ------------------------------------------------------------------------- UI
def _encabezado(lugar, detalle: str, rows: list, names: dict) -> None:
    """Título de la página (en `lugar`, un contenedor reservado arriba) y el héroe más jugado en grande."""
    top = hero_frame(rows, names)
    with lugar:
        izquierda, derecha = st.columns([3, 2], vertical_alignment="bottom")
        izquierda.markdown(diseno.titulo_html(detalle), unsafe_allow_html=True)
        if not top.empty:
            mas = top.iloc[0]
            derecha.markdown(
                diseno.destacado_html(mas["hero"], int(mas["games"]), mas["wr"]), unsafe_allow_html=True
            )


def render(conn) -> None:
    lugar_titulo = st.container()  # el título se completa al final, cuando ya se sabe la cuenta y el período
    default = dt.default_player(conn)
    with st.container(border=True):  # barra de controles, arriba de todo
        c_jugador, c_sincronizar, c_periodo, c_heroes = st.columns(
            [2.7, 1.25, 1.35, 2.3], vertical_alignment="bottom"
        )
        player = c_jugador.text_input(
            "SteamID64 o account_id", value="" if default is None else str(default), key="player"
        )
        sincronizar = c_sincronizar.button("Sincronizar ahora", type="primary", disabled=not player.strip())
        period = c_periodo.selectbox("Período", list(PERIODS))
    avisos = st.container()  # resultado de la sincronización, justo debajo de la barra
    if sincronizar:
        try:
            with st.spinner("Bajando partidas..."):
                _, n_api, new_ids = dt.sync_player(conn, player, dt.default_fetch())
            avisos.success(f"La API devolvió {n_api} partidas, {len(new_ids)} nuevas.")
        except (dt.ApiError, ValueError) as err:
            avisos.error(str(err))

    if not player.strip():
        with lugar_titulo:
            st.markdown(diseno.titulo_html(), unsafe_allow_html=True)
        st.info("Ingresar un SteamID64 o account_id arriba y sincronizar.")
        return
    try:
        account_id = dt.to_account_id(player)
    except ValueError as err:
        with lugar_titulo:
            st.markdown(diseno.titulo_html(), unsafe_allow_html=True)
        st.error(str(err))
        return

    detalle = f"Jugador {account_id}, {period.lower()}"
    names = dt.hero_names(conn)
    rows = dt.load_matches(conn, account_id, PERIODS[period])
    if not rows:
        with lugar_titulo:
            st.markdown(diseno.titulo_html(detalle), unsafe_allow_html=True)
        st.info(f"No hay partidas guardadas del jugador {account_id} en ese período. Usar «Sincronizar ahora».")
        return
    chosen = c_heroes.multiselect(
        "Héroes", sorted({hero_label(r["hero_id"], names) for r in rows}), placeholder="Todos"
    )
    if chosen:
        rows = [r for r in rows if hero_label(r["hero_id"], names) in chosen]
    df = to_frame(rows, names)
    _encabezado(lugar_titulo, detalle, rows, names)

    s = dt.summarize(rows)
    kind, n = s["streak"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Partidas", s["matches"])
    c2.metric("Win rate", dt.fmt_pct(s["win_rate"]), f"{s['wins']}W-{s['losses']}L", delta_color="off", delta_arrow="off")
    c3.metric(
        "KDA", dt.fmt(s["kda"], ".2f"),
        f"{dt.fmt(s['avg_kills'], '.1f')}/{dt.fmt(s['avg_deaths'], '.1f')}/{dt.fmt(s['avg_assists'], '.1f')} prom.",
        delta_color="off", delta_arrow="off",
    )
    c4.metric(
        "Racha actual", f"{n}{kind}" if kind else "-",
        " ".join(s["form"]) or None,
        delta_color="off", delta_arrow="off",
        help="Últimas 10 partidas, de la más nueva a la más vieja.",
    )
    c5.metric("Duración prom.", dt.fmt_dur(s["avg_duration_s"]))

    tab_trend, tab_activity, tab_heroes, tab_matches = st.tabs(["Evolución", "Actividad", "Héroes", "Partidas"])

    with tab_trend:
        if len(df) < MIN_TREND:
            st.info(f"Hacen falta al menos {MIN_TREND} partidas para ver tendencias.")
        else:
            window = st.slider("Ventana móvil (partidas)", 5, 50, 20)
            tr = trend(df, window)
            st.subheader(f"Win rate móvil ({window} partidas)")
            if tr["wr"].notna().any():
                show(line_chart(tr, "wr", "Win rate %", ".1f", rule=50))
                st.caption("Línea punteada = 50%.")
            else:
                st.info("Ninguna partida tiene resultado (victoria/derrota) todavía.")
            st.subheader(f"KDA móvil ({window} partidas)")
            show(line_chart(tr, "kda", "KDA", ".2f"))

    with tab_activity:
        daily = daily_results(df)
        if daily.empty:
            st.info("Ninguna partida tiene resultado (victoria/derrota) todavía.")
        else:
            st.subheader("Resultados por día")
            show(daily_chart(daily))
            st.subheader("Win rate por hora del día")
            show(hourly_chart(hourly_winrate(df)))
            st.caption("El número sobre cada barra es la cantidad de partidas de esa hora: con pocas, el porcentaje es poco confiable.")

    with tab_heroes:
        min_games = st.slider("Mínimo de partidas por héroe", 1, 20, 1)
        hf = hero_frame(rows, names, min_games)
        if hf.empty:
            st.info("Ningún héroe llega a ese mínimo de partidas.")
        else:
            tarjetas = [diseno.tarjeta_heroe_html(h.hero, h.games, h.wr, h.kda) for h in hf.itertuples()]
            st.markdown(diseno.tarjetas_heroes_html(tarjetas), unsafe_allow_html=True)
            st.dataframe(
                hf.rename(columns={"hero": "Héroe", "games": "Partidas", "wins": "W", "losses": "L",
                                   "wr": "Win %", "kda": "KDA", "k": "K", "d": "D", "a": "A"}),
                hide_index=True,
                column_config={
                    "Win %": st.column_config.ProgressColumn("Win %", min_value=0, max_value=100, format="%.1f"),
                    "KDA": st.column_config.NumberColumn("KDA", format="%.2f"),
                    "K": st.column_config.NumberColumn("K", format="%.1f"),
                    "D": st.column_config.NumberColumn("D", format="%.1f"),
                    "A": st.column_config.NumberColumn("A", format="%.1f"),
                },
            )

    with tab_matches:
        st.dataframe(matches_table(df), hide_index=True)


def main() -> None:
    st.set_page_config(page_title="Deadlock tracker", layout="wide")
    st.markdown(f"<style>{diseno.CSS}</style>", unsafe_allow_html=True)
    db_path = os.environ.get("DEADLOCK_DB", "deadlock.db")  # no hay campo en pantalla: se elige con la variable
    try:
        conn = dt.connect(db_path)
    except sqlite3.Error as err:
        st.error(f"No se pudo abrir {db_path}: {err}")
        st.stop()
    try:
        render(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
