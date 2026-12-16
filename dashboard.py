"""Dashboard web del tracker de Deadlock (Streamlit).

    pip install -r requirements.txt
    python -m streamlit run dashboard.py
    python demo.py                        # con datos inventados

Lee la misma base SQLite que deadlock_tracker.py (DEADLOCK_DB, por defecto deadlock.db).
Para perfiles por lotes pon STEAM_API_KEY en Streamlit Secrets o como variable de entorno;
no guardes la clave en el repo.
"""
from __future__ import annotations

import hashlib
import hmac
import importlib
import inspect
import os
import secrets
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from math import ceil
from statistics import median
from urllib.parse import urlencode, urlsplit, urlunsplit

import altair as alt
import extra_streamlit_components as stx
import pandas as pd
import streamlit as st

import deadlock_tracker as dt
import diseno  # paleta y piezas HTML del dashboard

if (
    getattr(dt, "ITEM_IMAGE_SOURCE_VERSION", 0) < 2
    or getattr(dt, "STEAM_PROFILE_API_VERSION", 0) < 1
):
    dt = importlib.reload(dt)

MIN_TREND = 5  # partidas mínimas para dibujar una tendencia
TEXTS = {
    "es": {
        "player_label": "SteamID64, account_id o nombre de Steam",
        "player_browser_title": "Busca un jugador",
        "player_browser_hint": "Usa un account_id, SteamID64 o un nombre de Steam, por ejemplo kev1. También puedes pegar una URL /id/.",
        "steam_sign_in": "Iniciar sesión con Steam",
        "steam_login_preparing": "Preparando el inicio de sesión con Steam...",
        "steam_sign_out": "Cerrar sesión",
        "steam_signed_in": "Sesión de Steam conectada",
        "steam_login_setup": "Configura STEAM_LOGIN_SECRET en Streamlit Secrets para habilitar el inicio de sesión. Puedes seguir buscando jugadores manualmente.",
        "steam_login_error": "No se pudo completar el inicio de sesión con Steam: {error}",
        "steam_login_success": "Sesión de Steam iniciada.",
        "matches_filters": "Filtros de partidas",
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
        "enter_player": "Ingresar un SteamID64, account_id o nombre de Steam arriba y sincronizar.",
        "invalid_player": "Jugador no reconocido. Usa account_id, SteamID64, [U:1:N], un nombre vanity de Steam o una URL de perfil.",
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
        "rank_tab": "Rango",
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
        "hero_wiki_error": "No se pudo cargar el arte complementario de Deadlock Wiki ({error}).",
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
        "no_item_timing": "La API no entregó tiempos de compra para estas partidas; no se pueden separar los objetos por fase.",
        "no_phase_items": "No se registraron compras en esta fase.",
        "item_phase_early": "Early game · 0–10 min",
        "item_phase_mid": "Mid game · 10–20 min",
        "item_phase_late": "Late game · 20+ min",
        "items_phase_sample": "Tus compras con tiempo registrado aparecen en {analyzed} de {sample} partidas recientes de este héroe.",
        "wiki_error": "No se pudieron cargar los iconos actuales de Deadlock Wiki; se usan los de respaldo ({error}).",
        "wiki_403_fallback": "Deadlock Wiki bloqueó estas imágenes desde este hosting (403); se muestran los recursos de respaldo.",
        "page_matches": "Página de partidas",
        "page_range": "Partidas {start}–{end}",
        "details_loading": "Cargando estadísticas de la página actual...",
        "details_error": "No se pudieron cargar los datos detallados del API ({error}). Se muestran los datos guardados.",
        "rank_explainer": "El API da puestos oficiales para el Top 3. Los demás son estimaciones, calculadas con daño, K+A, souls, last hits y curación; no son una clasificación oficial.",
        "match_art_renderer_outdated": "El renderizador de partidas está desactualizado; se mostrarán encabezados sin arte. Reinicia la app desde Streamlit Cloud.",
        "result_win": "Victoria",
        "result_loss": "Derrota",
        "result_unknown": "Sin resultado",
        "match_expand": "Ver detalles de {hero}",
        "match_collapse": "Ocultar detalles de {hero}",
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
        "steam_api_error": "No se pudo consultar Steam Web API ({error}); se intentó el perfil público de respaldo.",
        "steam_profiles_unavailable": "{count} perfiles no están disponibles o son privados; se muestra su ID.",
        "players_fetch_error": "No se pudieron cargar los equipos ({error}).",
        "players_found": "Se encontraron plantillas en {covered} de {total} partidas.",
        "players_limit": "Se usan las {count} partidas guardadas más recientes.",
        "players_display_limit": "Se muestran hasta {count} jugadores más frecuentes por lado.",
        "teammates": "Con tu equipo",
        "opponents": "En contra",
        "no_encounters": "No hay jugadores identificables en las plantillas disponibles.",
        "rank_at_match": "Rango registrado al inicio de la partida",
        "rank_unknown": "Rango no disponible",
        "rank_fetch_error": "No se pudo cargar el rango más reciente ({error}).",
        "rank_anterior": "Anterior",
        "rank_actual": "Actual",
        "rank_siguiente": "Siguiente",
        "rank_sin_datos": "Aún no se ha registrado un rango para este jugador.",
        "rank_partida": "Desde la partida",
        "player_card": "Jugador {account_id}",
        "encounter_games": "partidas",
        "encounter_record": "Tu récord",
        "lane_title": "Fase de líneas · primeros 10 min",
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
        "player_label": "SteamID64, account ID, or Steam vanity name",
        "player_browser_title": "Find a player",
        "player_browser_hint": "Enter an account ID, SteamID64, or Steam vanity name such as kev1. You can also paste a /id/ profile URL.",
        "steam_sign_in": "Sign in with Steam",
        "steam_login_preparing": "Preparing Steam sign-in...",
        "steam_sign_out": "Sign out",
        "steam_signed_in": "Steam session connected",
        "steam_login_setup": "Set STEAM_LOGIN_SECRET in Streamlit Secrets to enable sign-in. Manual player search remains available.",
        "steam_login_error": "Could not complete Steam sign-in: {error}",
        "steam_login_success": "Signed in to Steam.",
        "matches_filters": "Match filters",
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
        "enter_player": "Enter a SteamID64, account ID, or Steam vanity name above, then sync.",
        "invalid_player": "Player not recognized. Use an account ID, SteamID64, [U:1:N], a Steam vanity name, or a profile URL.",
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
        "rank_tab": "Rank",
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
        "hero_wiki_error": "Could not load additional Deadlock Wiki artwork ({error}).",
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
        "no_item_timing": "The API did not provide purchase times for these matches, so items cannot be split by phase.",
        "no_phase_items": "No purchases were recorded in this phase.",
        "item_phase_early": "Early game · 0–10 min",
        "item_phase_mid": "Mid game · 10–20 min",
        "item_phase_late": "Late game · 20+ min",
        "items_phase_sample": "Your timed purchases appear in {analyzed} of this hero’s {sample} recent matches.",
        "wiki_error": "Could not load current Deadlock Wiki icons; showing fallbacks ({error}).",
        "wiki_403_fallback": "Deadlock Wiki blocked these image requests from this hosting (403); fallback artwork is shown.",
        "page_matches": "Match page",
        "page_range": "Matches {start}–{end}",
        "details_loading": "Loading stats for this page...",
        "details_error": "Could not load detailed API data ({error}). Showing saved match data.",
        "rank_explainer": "The API supplies official placements for the top three. The rest are estimates based on damage, K+A, souls, last hits, and healing—not official rankings.",
        "match_art_renderer_outdated": "The match-card renderer is out of date; headers will appear without hero art. Restart the app from Streamlit Cloud.",
        "result_win": "Win",
        "result_loss": "Loss",
        "result_unknown": "No result",
        "match_expand": "Show {hero} match details",
        "match_collapse": "Hide {hero} match details",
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
        "steam_api_error": "Steam Web API could not be reached ({error}); the public profile fallback was tried.",
        "steam_profiles_unavailable": "{count} profiles are unavailable or private; their IDs are shown.",
        "players_fetch_error": "Could not load match rosters ({error}).",
        "players_found": "Rosters were found in {covered} of {total} matches.",
        "players_limit": "Using the {count} most recent saved matches.",
        "players_display_limit": "Showing up to the {count} most frequently encountered players per side.",
        "teammates": "On your team",
        "opponents": "Opponents",
        "no_encounters": "No identifiable players were found in the available rosters.",
        "rank_at_match": "Rank recorded at match start",
        "rank_unknown": "Rank unavailable",
        "rank_fetch_error": "Could not load the latest rank ({error}).",
        "rank_anterior": "Previous",
        "rank_actual": "Current",
        "rank_siguiente": "Next",
        "rank_sin_datos": "No rank has been recorded for this player yet.",
        "rank_partida": "From match",
        "player_card": "Player {account_id}",
        "encounter_games": "matches",
        "encounter_record": "Your record",
        "lane_title": "Laning phase · first 10 min",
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
        except (TypeError, ValueError, OverflowError):
            continue
        hero_matches = samples.setdefault(hero_id, [])
        if match_id in seen or len(hero_matches) >= limit:
            continue
        hero_matches.append(match_id)
        seen.add(match_id)
    return samples


def _item_purchase_phase(game_time_s) -> str | None:
    if isinstance(game_time_s, bool):
        return None
    try:
        seconds = int(game_time_s)
    except (TypeError, ValueError):
        return None
    if seconds < 0:
        return None
    if seconds < 10 * 60:
        return "early"
    if seconds < 20 * 60:
        return "mid"
    return "late"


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
    phase_names = ("early", "mid", "late")
    phase_counts = {
        hero_id: {phase: {} for phase in phase_names}
        for hero_id in samples
    }
    phase_data_games = {hero_id: 0 for hero_id in samples}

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
        seen_phase_items = {phase: {} for phase in phase_names}
        has_purchase_times = False
        for item in items:
            phase = (
                _item_purchase_phase(item.get("game_time_s"))
                if isinstance(item, dict)
                else None
            )
            if phase is not None:
                has_purchase_times = True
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
            if phase is not None:
                seen_phase_items[phase].setdefault(
                    name.casefold(),
                    {"name": name, "image_url": image_url},
                )
        if has_purchase_times:
            phase_data_games[hero_id] += 1
        for key, item in seen_items.items():
            entry = counts[hero_id].setdefault(
                key, {"name": item["name"], "image_url": item["image_url"], "games": 0}
            )
            entry["games"] += 1
        for phase in phase_names:
            for key, item in seen_phase_items[phase].items():
                entry = phase_counts[hero_id][phase].setdefault(
                    key,
                    {"name": item["name"], "image_url": item["image_url"], "games": 0},
                )
                entry["games"] += 1

    return {
        hero_id: {
            "sample_games": len(ids),
            "analyzed_games": analyzed[hero_id],
            "phase_data_games": phase_data_games[hero_id],
            "items": sorted(
                counts[hero_id].values(),
                key=lambda item: (-item["games"], item["name"].casefold()),
            ),
            "phases": {
                phase: sorted(
                    phase_counts[hero_id][phase].values(),
                    key=lambda item: (-item["games"], item["name"].casefold()),
                )
                for phase in phase_names
            },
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
    if not image:
        image = visuals.get("wiki_portrait_url")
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


def _player_display_name(player: dict) -> str | None:
    return next(
        (
            value.strip()
            for key in ("personaname", "persona_name", "player_name", "name")
            if isinstance((value := player.get(key)), str) and value.strip()
        ),
        None,
    )


def _player_avatar_url(player: dict) -> str | None:
    return next(
        (
            value.strip()
            for key in ("avatar_url", "avatarfull", "avatar_full", "avatar", "avatarmedium", "avatar_medium")
            if isinstance((value := player.get(key)), str) and value.strip()
        ),
        None,
    )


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


def _rank_badge_url(player: dict) -> str | None:
    for key in (
        "rank_badge_url",
        "rank_image_url",
        "badge_image_url",
        "rank_icon_url",
    ):
        value = player.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    value = next(
        (
            player.get(key)
            for key in ("player_rank_initial_display_rank", "starting_rank")
            if isinstance(player.get(key), (int, float, str))
        ),
        None,
    )
    number = _number(value)
    if number is None or not number.is_integer():
        return None
    display_rank = int(number)
    if display_rank == 0:
        tier, subrank = 0, None
    elif display_rank < 10:
        return None
    else:
        tier, subrank = divmod(display_rank, 10)
    if tier == 0:
        return "https://assets-bucket.deadlock-api.com/assets-api-res/images/ranks/rank00_lg.webp"
    if 1 <= tier <= 11 and subrank is not None and 1 <= subrank <= 6:
        return f"https://api.deadlock-api.com/v1/assets/ranks/{tier}/{subrank}/image?format=webp"
    return None


def _rank_percentile(player: dict) -> float | None:
    for key in (
        "rank_percentile",
        "rank_percentile_percent",
        "top_percent",
        "top_percentile",
        "percentile",
    ):
        value = _number(player.get(key))
        if value is not None and 0 <= value <= 100:
            return float(value)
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
                    "name": _player_display_name(player),
                    "avatar_url": _player_avatar_url(player),
                    "rank": None,
                    "rank_badge_url": None,
                    "rank_percentile": None,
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
                encounter["rank_badge_url"] = _rank_badge_url(player) or encounter["rank_badge_url"]
                rank_percentile = _rank_percentile(player)
                if rank_percentile is not None:
                    encounter["rank_percentile"] = rank_percentile
                encounter["last_hero_id"] = player.get("hero_id")
                encounter["name"] = _player_display_name(player) or encounter["name"]
                encounter["avatar_url"] = _player_avatar_url(player) or encounter["avatar_url"]

    grouped = {"teammates": [], "opponents": []}
    for (kind, _), encounter in encounters.items():
        grouped[kind].append(encounter)
    for entries in grouped.values():
        entries.sort(key=lambda item: (-item["games"], (item["name"] or "").casefold(), item["account_id"]))
    return grouped, covered


def _rank_badge_url_from_rank(display_rank: int) -> str | None:
    """Badge URL para un número de rango (display_rank) dado directamente."""
    if display_rank == 0:
        return "https://assets-bucket.deadlock-api.com/assets-api-res/images/ranks/rank00_lg.webp"
    if display_rank < 10:
        return None
    tier, subrank = divmod(display_rank, 10)
    if 1 <= tier <= 11 and 1 <= subrank <= 6:
        return f"https://api.deadlock-api.com/v1/assets/ranks/{tier}/{subrank}/image?format=webp"
    return None


def _rank_neighbor_rank(display_rank: int, direction: int) -> int | None:
    """Dado un display_rank y una dirección (-1 anterior, +1 siguiente),
    devuelve el display_rank del rango vecino válido saltando subranks inválidos.
    Devuelve None si no existe vecino en esa dirección."""
    if direction == -1:
        if display_rank <= 0:
            return None
        if display_rank == 1:
            return 0  # Obscurus
        if display_rank < 10:
            return None  # rangos 2-9 no existen
        tier, subrank = divmod(display_rank, 10)
        if subrank > 1:
            return display_rank - 1
        # subrank == 1: saltar al último subrank del tier anterior
        if tier == 1:
            return 0  # Obscurus
        return (tier - 1) * 10 + 6
    else:  # direction == 1
        if display_rank >= 116:
            return None
        if display_rank == 0:
            return 11  # Initiate I
        if display_rank < 10:
            return None  # rangos 1-9 no existen
        tier, subrank = divmod(display_rank, 10)
        if subrank < 6:
            return display_rank + 1
        # subrank == 6: saltar al primer subrank del tier siguiente
        if tier >= 11:
            return None  # Eternus VI es el último
        return (tier + 1) * 10 + 1


def _rank_neighbors(display_rank: int | None) -> dict:
    """Dado un display_rank, devuelve info de anterior / actual / siguiente."""
    if display_rank is None:
        return {"anterior": None, "actual": None, "siguiente": None}

    actual_label = _rank_label(display_rank)
    actual_badge = _rank_badge_url_from_rank(display_rank)

    anterior = None
    ar = _rank_neighbor_rank(display_rank, -1)
    if ar is not None:
        anterior = {
            "label": _rank_label(ar),
            "badge_url": _rank_badge_url_from_rank(ar),
        }

    siguiente = None
    sr = _rank_neighbor_rank(display_rank, 1)
    if sr is not None:
        siguiente = {
            "label": _rank_label(sr),
            "badge_url": _rank_badge_url_from_rank(sr),
        }

    return {
        "anterior": anterior,
        "actual": {"label": actual_label, "badge_url": actual_badge},
        "siguiente": siguiente,
    }


def latest_player_rank(rows: list, matches: list, account_id: int) -> dict | None:
    """Return the newest recorded rank for this player in the supplied match rosters."""
    matches_by_id = {
        int(match_id): match
        for match in matches
        if isinstance(match, dict)
        and (match_id := _number(match.get("match_id"))) is not None
    }
    for row in rows:
        match_id = _number(row.get("match_id"))
        match = matches_by_id.get(int(match_id)) if match_id is not None else None
        if match is None:
            continue
        players = match.get("players")
        if not isinstance(players, list):
            continue
        player = next(
            (
                item for item in players
                if isinstance(item, dict) and _player_account_id(item) == account_id
            ),
            None,
        )
        if player is None:
            continue
        rank = _player_rank(player)
        if rank:
            value = next(
                (
                    player.get(key)
                    for key in ("player_rank_initial_display_rank", "starting_rank", "rank")
                    if isinstance(player.get(key), (int, float, str))
                ),
                None,
            )
            number = _number(value)
            display_rank = int(number) if number is not None and number.is_integer() else None
            return {
                "rank": rank,
                "rank_badge_url": _rank_badge_url(player),
                "rank_percentile": _rank_percentile(player),
                "match_id": int(match_id),
                "display_rank": display_rank,
            }
    return None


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
    error_key = f"lane-error-{match_id}"
    no_data_key = f"lane-no-data-{match_id}"
    st.subheader(tx(language, "lane_title"))
    if st.session_state.get(no_data_key):
        st.info(tx(language, "lane_no_data"))
        return
    saved_error = st.session_state.get(error_key)
    if saved_error:
        st.warning(saved_error)
        return
    try:
        with st.spinner(tx(language, "lane_loading")):
            results = _cached_match_progression(match_id)
    except (dt.ApiError, dt.SteamProfileError, ValueError) as err:
        if _is_api_not_found(err):
            st.session_state[no_data_key] = True
            st.info(tx(language, "lane_no_data"))
            return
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
    if (
        medians["net_worth"] is not None
        and values["net_worth"] is not None
        and values["net_worth"] < medians["net_worth"]
    ):
        signals.append(tx(language, "lane_behind_economy"))
    if (
        medians["deaths"] is not None
        and values["deaths"] is not None
        and values["deaths"] > medians["deaths"]
    ):
        signals.append(tx(language, "lane_deaths_above"))
    if (
        medians["damage"] is not None
        and values["damage"] is not None
        and values["damage"] < medians["damage"]
    ):
        signals.append(tx(language, "lane_damage_below"))
    if (
        medians["creep_kills"] is not None
        and values["creep_kills"] is not None
        and values["creep_kills"] < medians["creep_kills"]
    ):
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
    if (
        len(deaths) >= 3
        and subject.get("deaths_value") is not None
        and subject["deaths_value"] > median(deaths)
    ):
        suggestions.append(tx(language, "coach_deaths"))

    duration = _number(duration_s)
    if duration is not None and duration > 0:
        farm_rates = [
            p["last_hits_value"] / (duration / 60)
            for p in team
            if p.get("last_hits_value") is not None
        ]
        own_last_hits = subject.get("last_hits_value")
        if (
            len(farm_rates) >= 3
            and own_last_hits is not None
            and own_last_hits / (duration / 60) < median(farm_rates)
        ):
            suggestions.append(tx(language, "coach_farm"))

    damage = [p["damage_value"] for p in team if p.get("damage_value") is not None]
    if (
        len(damage) >= 3
        and subject.get("damage_value") is not None
        and subject["damage_value"] < median(damage)
    ):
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


def show(chart, alt: str) -> None:
    st.altair_chart(chart, width="stretch", alt=alt)


# ------------------------------------------------------------------------- UI
@st.cache_data(ttl=3600, show_spinner=False)
def _steam_profile(account_id: int) -> dict:
    return dt.fetch_steam_profile(account_id)


def _steam_api_key() -> str | None:
    key = os.environ.get("STEAM_API_KEY")
    if not key:
        try:
            key = st.secrets.get("STEAM_API_KEY")
        except FileNotFoundError:
            return None
    return key.strip() if isinstance(key, str) and key.strip() else None


@st.cache_data(ttl=3600, show_spinner=False)
def _cached_steam_api_profiles(account_ids: tuple[int, ...]) -> dict[int, dict] | None:
    api_key = _steam_api_key()
    if not api_key:
        return None
    return dt.fetch_steam_profiles(account_ids, api_key)


def _load_steam_profile(account_id: int) -> tuple[dict | None, bool]:
    try:
        return _steam_profile(account_id), False
    except dt.SteamProfileError:
        return None, True


@st.cache_data(ttl=60, show_spinner=False)
def _cached_steam_profiles(
    account_ids: tuple[int, ...],
) -> tuple[dict[int, tuple[dict | None, bool]], str | None]:
    if not account_ids:
        return {}, None

    api_error = None
    try:
        api_profiles = _cached_steam_api_profiles(account_ids) or {}
    except dt.SteamProfileError as err:
        api_profiles = {}
        api_error = str(err)

    missing_ids = tuple(account_id for account_id in account_ids if account_id not in api_profiles)
    with ThreadPoolExecutor(max_workers=8) as executor:
        fallback_profiles = list(executor.map(_load_steam_profile, missing_ids))

    profiles = {
        account_id: (api_profiles[account_id], False)
        for account_id in account_ids
        if account_id in api_profiles
    }
    profiles.update(dict(zip(missing_ids, fallback_profiles)))
    return profiles, api_error


@st.cache_data(ttl=86400, show_spinner=False)
def _cached_hero_visuals_with_states() -> tuple[dict, str | None]:
    try:
        return dt.fetch_hero_visuals(dt.default_fetch()), None
    except dt.ApiError as err:
        return {}, str(err)


@st.cache_data(ttl=21600, show_spinner=False)
def _cached_match_metadata(account_id: int, match_ids: tuple[int, ...]) -> list:
    return dt.fetch_match_metadata(account_id, list(match_ids), dt.default_fetch())


@st.cache_data(ttl=21600, show_spinner=False)
def _cached_match_details(match_ids: tuple[int, ...]) -> list:
    return dt.fetch_match_details(list(match_ids), dt.default_fetch())


@st.cache_data(ttl=21600, show_spinner=False)
def _cached_player_rosters(match_ids: tuple[int, ...]) -> list:
    return dt.fetch_match_details(
        list(match_ids),
        dt.default_fetch(),
        include_player_kda=False,
        include_player_final_stats=False,
    )


@st.cache_data(ttl=21600, show_spinner=False)
def _cached_match_progression(match_id: int) -> list:
    return dt.fetch_match_details(
        [match_id],
        dt.default_fetch(),
        include_player_stats=True,
        include_player_final_stats=False,
    )


@st.cache_data(ttl=86400, show_spinner=False)
def _cached_shop_item_catalog() -> dict:
    return dt.fetch_item_catalog(dt.default_fetch())


@st.cache_data(ttl=86400, show_spinner=False)
def _cached_wiki_item_icons(item_names: tuple[str, ...]) -> dict:
    return dt.fetch_wiki_item_icons(list(item_names))


@st.cache_data(ttl=86400, show_spinner=False)
def _cached_wiki_hero_images(hero_names: tuple[str, ...]) -> dict:
    return dt.fetch_wiki_hero_images(list(hero_names))


def _common_items(rows: list, account_id: int, selected_hero_id: int) -> dict[int, dict]:
    hero_rows = [
        row for row in rows
        if _number(row.get("hero_id")) == selected_hero_id
    ]
    samples = recent_hero_match_samples(hero_rows)
    match_ids = list(dict.fromkeys(match_id for ids in samples.values() for match_id in ids))
    if not match_ids:
        return {}
    metadata = []
    for start in range(0, len(match_ids), 1000):
        batch = tuple(match_ids[start : start + 1000])
        metadata.extend(_cached_match_metadata(account_id, batch))
    return common_items_by_hero(hero_rows, metadata, _cached_shop_item_catalog(), account_id)


def _playing_since_label(rows: list, language: str) -> str | None:
    timestamps = [
        int(start_time)
        for row in rows
        if (start_time := _number(row.get("start_time"))) is not None and start_time > 0
    ]
    if not timestamps:
        return None
    first_match = datetime.fromtimestamp(min(timestamps))
    months = (
        ("January", "February", "March", "April", "May", "June", "July", "August",
         "September", "October", "November", "December")
        if language == "en"
        else ("enero", "febrero", "marzo", "abril", "mayo", "junio",
              "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre")
    )
    month = months[first_match.month - 1]
    return f"{month} {first_match.year}" if language == "en" else f"{month} de {first_match.year}"


def _encabezado(
    title_slot,
    featured_slot,
    playing_since: str | None,
    account_id: int,
    profile: dict | None,
    profile_unavailable: bool,
    rows: list,
    names: dict,
    language: str,
    hours_played: float | None,
    rank_rows: list | None = None,
) -> None:
    """Fill the reserved title and featured-hero slots."""
    top = hero_frame(rows, names)
    title_slot.markdown(
        diseno.titulo_html(
            playing_since,
            account_id,
            profile,
            profile_unavailable,
            language,
            hours_played,
        ),
        unsafe_allow_html=True,
    )
    if not top.empty:
        mas = top.iloc[0]
        hero_visuals, _ = _cached_hero_visuals_with_states()
        hero_id = next((hid for hid, name in names.items() if name == mas["hero"]), None)
        featured_visuals = hero_visuals.get(hero_id, {})
        rank_state_key = f"player-rank-{account_id}"
        rank_info = st.session_state.get(rank_state_key) or {}
        rows_with_rank = (rank_rows if rank_rows is not None else rows)[:20]
        if rows_with_rank:
            latest_match_id = _number(rows_with_rank[0].get("match_id"))
            fetch_state_key = (
                f"player-rank-fetch-{account_id}-{int(latest_match_id)}"
                if latest_match_id is not None
                else None
            )
            if (
                latest_match_id is not None
                and rank_info.get("match_id") != int(latest_match_id)
                and not st.session_state.get(fetch_state_key)
            ):
                st.session_state[fetch_state_key] = True
                try:
                    roster = _cached_player_rosters(
                        tuple(
                            int(row["match_id"])
                            for row in rows_with_rank
                            if row.get("match_id") is not None
                        )
                    )
                    rank_info = latest_player_rank(
                        rows_with_rank,
                        roster,
                        account_id,
                    ) or {}
                    if rank_info:
                        st.session_state[rank_state_key] = rank_info
                except (dt.ApiError, ValueError) as err:
                    st.caption(tx(
                        language,
                        "rank_fetch_error",
                        error=_localized_error(err, language),
                    ))
        featured_slot.markdown(
            diseno.destacado_html(
                mas["hero"],
                int(mas["games"]),
                mas["wr"],
                featured_visuals.get("portrait_url"),
                featured_visuals.get("name_image_url"),
                language,
                rank=rank_info.get("rank"),
                rank_badge_url=rank_info.get("rank_badge_url"),
                rank_percentile=rank_info.get("rank_percentile"),
            ),
            unsafe_allow_html=True,
        )


def _render_hero_selector(
    hf: pd.DataFrame,
    visuals_by_name: dict,
    names: dict,
    language: str = "es",
) -> str:
    def select_hero(hero_id: int | None) -> None:
        st.session_state["selected_hero_id"] = hero_id

    hero_names = hf["hero"].tolist()
    hero_ids = {name: hero_id for hero_id, name in names.items()}
    selected_id = st.session_state.get("selected_hero_id")
    if selected_id not in {hero_ids.get(name) for name in hero_names}:
        selected_id = hero_ids.get(hero_names[0])

    st.caption(tx(language, "choose_hero"))
    for start in range(0, len(hero_names), 4):
        batch = hero_names[start : start + 4]
        columns = st.columns(4, gap="medium")
        for column, hero_name in zip(columns, batch):
            hero = hf.loc[hf["hero"] == hero_name].iloc[0]
            hero_id = hero_ids.get(hero_name)
            is_selected = hero_id == selected_id
            visuals = visuals_by_name.get(hero_name, {})
            portrait_url, prefer_remote = hero_portrait(visuals, hero["wr"])
            rate = _number(hero["wr"])
            art_state = None
            if prefer_remote and rate is not None:
                art_state = "killstreak" if rate > 55 else "low-health"
            with column.container(key=f"hero-card-image-{hero_id}"):
                st.markdown(
                    diseno.selector_heroe_arte_html(
                        hero_name,
                        portrait_url,
                        prefer_remote,
                        art_state,
                        selected=is_selected,
                    ),
                    unsafe_allow_html=True,
                )
                st.button(
                    tx(language, "selected_hero_aria" if is_selected else "select_hero", hero=hero_name),
                    key=f"hero-select-{hero_id}",
                    width="stretch",
                    on_click=select_hero,
                    args=(hero_id,),
                )
            column.markdown(
                diseno.selector_heroe_html(
                    hero_name,
                    hero["wr"],
                    visuals.get("name_image_url"),
                    language,
                ),
                unsafe_allow_html=True,
            )
    return names.get(selected_id, hero_names[0])


def _placement_label(player: dict | None, language: str = "es") -> str | None:
    if player is None or player.get("placement") is None:
        return None
    placement = player["placement"]
    if language == "en":
        if 10 <= placement % 100 <= 20:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(placement % 10, "th")
        rank = f"{placement}{suffix}"
    else:
        rank = f"{placement}.º"
    return "MVP" if placement == 1 else rank


def _match_header_art_supported() -> bool:
    return "hero_image_url" in inspect.signature(diseno.match_header_html).parameters


def _match_header_html(
    result: str,
    hero_name: str,
    queue: str,
    started_at: str,
    duration: str,
    placement: str | None,
    hero_image_url: str | None,
    expanded: bool = False,
    hero_name_image_url: str | None = None,
) -> str:
    renderer = diseno.match_header_html
    args = (result, hero_name, queue, started_at, duration, placement)
    parameters = inspect.signature(renderer).parameters
    kwargs = {}
    if "hero_image_url" in parameters:
        kwargs["hero_image_url"] = hero_image_url
    if "expanded" in parameters:
        kwargs["expanded"] = expanded
    if "hero_name_image_url" in parameters:
        kwargs["hero_name_image_url"] = hero_name_image_url
    return renderer(*args, **kwargs)


def _toggle_match_card(match_id: int) -> None:
    key = f"match-open-{match_id}"
    is_open = bool(st.session_state.get(key, False))
    st.session_state[key] = not is_open
    if is_open:
        st.session_state.pop(f"match-detail-error-{match_id}", None)


def _render_match_card(
    row: dict,
    match: dict,
    account_id: int,
    names: dict,
    language: str = "es",
    hero_image_url: str | None = None,
    hero_name_image_url: str | None = None,
) -> None:
    match_id = int(row["match_id"])
    expanded_key = f"match-open-{match_id}"
    expanded = bool(st.session_state.get(expanded_key, False))
    match = match if isinstance(match, dict) else {}
    if expanded and not match:
        error_key = f"match-detail-error-{match_id}"
        saved_error = st.session_state.get(error_key)
        if saved_error:
            st.warning(saved_error)
        else:
            try:
                with st.spinner(tx(language, "details_loading")):
                    details = _cached_match_details((match_id,))
                match = next(
                    (
                        item for item in details
                        if isinstance(item, dict) and _number(item.get("match_id")) == match_id
                    ),
                    {},
                )
            except (dt.ApiError, ValueError) as err:
                saved_error = tx(
                    language,
                    "details_error",
                    error=_localized_error(err, language),
                )
                st.session_state[error_key] = saved_error
                st.warning(saved_error)
    players = match.get("players") if isinstance(match.get("players"), list) else []
    analysis = match_player_analysis(players, account_id)
    subject = next((player for player in analysis if player.get("is_subject")), None)
    fallback = {
        "kills_value": _number(row.get("kills")),
        "deaths_value": _number(row.get("deaths")),
        "assists_value": _number(row.get("assists")),
        "net_worth_value": _number(row.get("net_worth")),
        "last_hits_value": _number(row.get("last_hits")),
        "damage_value": None,
        "team_number": _team_number(row.get("player_team")),
    }
    stats = subject or fallback
    winner = _team_number(match.get("winning_team"))
    won = row.get("won")
    if won is None and subject is not None and winner is not None:
        won = int(subject.get("team_number") == winner)
    result = tx(
        language,
        "result_win" if won == 1 else "result_loss" if won == 0 else "result_unknown",
    )
    queue = match_queue_label(match, language)
    started = _number(row.get("start_time"))
    started_at = (
        datetime.fromtimestamp(started).strftime("%Y-%m-%d %H:%M")
        if started is not None
        else tx(language, "date_missing")
    )
    duration = _number(match.get("duration_s")) or _number(row.get("duration_s"))
    duration_label = dt.fmt_dur(duration) if duration is not None else tx(language, "duration_missing")
    header_placement = _placement_label(subject, language)
    header_html = _match_header_html(
        result,
        hero_label(row.get("hero_id"), names),
        queue,
        started_at,
        duration_label,
        header_placement,
        hero_image_url,
        expanded,
        hero_name_image_url,
    )

    card_state = "open" if expanded else "closed"
    with st.container(border=True, key=f"match-card-{card_state}-{match_id}"):
        with st.container(key=f"match-summary-{match_id}"):
            st.markdown(header_html, unsafe_allow_html=True)
            toggle_label = tx(
                language,
                "match_collapse" if expanded else "match_expand",
                hero=hero_label(row.get("hero_id"), names),
            )
            with st.container(key=f"match-toggle-position-{match_id}"):
                st.button(
                    toggle_label,
                    key=f"match-toggle-{match_id}",
                    on_click=_toggle_match_card,
                    args=(match_id,),
                )
        if not expanded:
            return

        kda = "/".join(str(int(stats.get(key) or 0)) for key in ("kills_value", "deaths_value", "assists_value"))
        net_worth = stats.get("net_worth_value")
        last_hits = stats.get("last_hits_value")
        damage = stats.get("damage_value")
        st.markdown(
            diseno.match_stats_html(
                [
                    (tx(language, "stat_kda"), kda),
                    (tx(language, "stat_souls"), "-" if net_worth is None else f"{int(net_worth):,}"),
                    (tx(language, "stat_last_hits"), "-" if last_hits is None else str(int(last_hits))),
                    (tx(language, "stat_damage"), "-" if damage is None else f"{int(damage):,}"),
                    (tx(language, "stat_placement"), header_placement or tx(language, "placement_missing")),
                ]
            ),
            unsafe_allow_html=True,
        )

        insights = match_player_insights(analysis, subject, duration, language) if subject is not None else []
        mvp = next(
            (player for player in analysis if player.get("official_rank") == 1),
            None,
        )
        awards = {}
        if mvp is not None:
            mvp_hero = hero_label(mvp.get("hero_id"), names)
            insights.insert(0, tx(language, "mvp", hero=mvp_hero))
            mvp_account_id = _player_account_id(mvp)
            if mvp_account_id is not None:
                awards[mvp_account_id] = "MVP"
        if winner is not None:
            losing_team = [
                player for player in analysis
                if player.get("team_number") != winner and player.get("placement") is not None
            ]
            best_loser_rank = min((player["placement"] for player in losing_team), default=None)
            svps = [
                player for player in losing_team
                if player["placement"] == best_loser_rank
            ]
            if svps:
                svp_names = ", ".join(
                    hero_label(player.get("hero_id"), names)
                    for player in svps
                )
                insights.append(tx(language, "svp", heroes=svp_names))
                for svp in svps:
                    svp_account_id = _player_account_id(svp)
                    if svp_account_id is not None and svp_account_id not in awards:
                        awards[svp_account_id] = "SVP"
        st.markdown(diseno.match_insights_html(insights), unsafe_allow_html=True)

        st.subheader(tx(language, "coaching"))
        st.caption(tx(language, "coaching_caveat"))
        for suggestion in coaching_signals(analysis, subject, duration, language):
            st.markdown(f"- {suggestion}")

        st.subheader(tx(language, "roster"))
        if not analysis:
            st.info(tx(language, "roster_missing"))
        else:
            account_ids = {
                player_account_id
                for player in analysis
                if (player_account_id := _player_account_id(player)) is not None
                and player_account_id > 0
            }
            with st.spinner(tx(language, "roster_loading")):
                profiles, profile_error = (
                    _cached_steam_profiles(tuple(sorted(account_ids)))
                    if account_ids
                    else ({}, None)
                )
                hero_visuals, visuals_error = _cached_hero_visuals_with_states()
            if profile_error:
                st.warning(tx(language, "steam_api_error", error=profile_error))
            unavailable_profiles = sum(
                profile_result[1]
                for profile_result in profiles.values()
            )
            if unavailable_profiles:
                st.caption(tx(
                    language,
                    "steam_profiles_unavailable",
                    count=unavailable_profiles,
                ))
            if visuals_error:
                st.warning(tx(language, "hero_assets_error", error=visuals_error))

            roster_container = st.container(key=f"match-roster-{match_id}")
            sides = roster_container.columns(2)
            for team_number, side in enumerate(sides):
                team_players = [
                    player for player in analysis if player.get("team_number") == team_number
                ]
                team_players.sort(
                    key=lambda player: (
                        player.get("placement") is None,
                        player.get("placement") or 99,
                    )
                )
                title = tx(
                    language,
                    "hidden_king" if team_number == 0 else "archmother",
                )
                winner_label = (
                    tx(language, "team_won") if winner == team_number else None
                )
                side.markdown(
                    diseno.match_team_html(
                        title,
                        [],
                        winner_label,
                        team_key="hidden-king" if team_number == 0 else "archmother",
                    ),
                    unsafe_allow_html=True,
                )
                for player_index, player in enumerate(team_players):
                    player_account_id = _player_account_id(player)
                    profile_result = (
                        profiles.get(player_account_id)
                        if player_account_id is not None and player_account_id > 0
                        else None
                    )
                    steam_profile = profile_result[0] if profile_result else None
                    profile = {
                        "name": (steam_profile or {}).get("name")
                        or _player_display_name(player),
                        "avatar_url": (steam_profile or {}).get("avatar_url")
                        or _player_avatar_url(player),
                    }
                    if not profile["name"] and not profile["avatar_url"]:
                        profile = None
                    hero_id = _number(player.get("hero_id"))
                    hero_visual = (
                        hero_visuals.get(int(hero_id), {})
                        if hero_id is not None
                        else {}
                    )
                    player_name = (profile or {}).get("name") or (
                        f"Player {player_account_id}" if language == "en"
                        else f"Jugador {player_account_id}"
                    )
                    row_key_id = (
                        player_account_id
                        if player_account_id is not None
                        else f"unknown-{player_index}"
                    )
                    with side.container(
                        key=f"match-player-row-{match_id}-{row_key_id}"
                    ):
                        st.markdown(
                            diseno.match_player_row_html(
                                player,
                                hero_label(player.get("hero_id"), names),
                                language,
                                profile=profile,
                                hero_image_url=hero_visual.get("portrait_url"),
                                player_rank=_player_rank(player),
                                rank_badge_url=_rank_badge_url(player),
                                award=(
                                    awards.get(player_account_id)
                                    if player_account_id is not None
                                    else None
                                ),
                            ),
                            unsafe_allow_html=True,
                        )
                        if player_account_id is not None and player_account_id > 0:
                            st.button(
                                player_name,
                                key=f"match-player-switch-{match_id}-{player_account_id}",
                                on_click=_select_player_profile,
                                args=(player_account_id, language),
                            )
        _render_laning_section(row, match, account_id, language)


def _localized_error(error: Exception, language: str) -> str:
    message = str(error)
    if language != "en":
        return message
    if isinstance(error, dt.SteamProfileError):
        return message
    if isinstance(error, ValueError):
        return tx(language, "invalid_player")
    if message.startswith("403"):
        return "403: Steam privacy settings may hide this player's match data."
    if message.startswith("404"):
        return "404: The API could not find this player or match."
    if message.startswith("429"):
        return "429: Too many requests. Wait a moment, then try again."
    if message.startswith(("500", "502", "503", "504")):
        return f"{message.split(':', 1)[0]}: The API is temporarily unavailable."
    return f"{tx(language, 'api_error')}: {message}"


def _is_api_not_found(error: Exception) -> bool:
    return (
        getattr(error.__cause__, "code", None) == 404
        or str(error).startswith("404:")
    )


def _show_wiki_fallback_notice(language: str, message_key: str, error: dt.ApiError) -> None:
    if getattr(error.__cause__, "code", None) == 403:
        st.caption(tx(language, "wiki_403_fallback"))
    else:
        st.warning(tx(language, message_key, error=_localized_error(error, language)))


def _select_player_profile(account_id: int, language: str) -> None:
    # Initialize navigation history if not present
    if "player_history" not in st.session_state:
        st.session_state.player_history = []

    # Save current view before switching (if we're already on a player profile)
    current_player = st.session_state.get("player")
    if current_player is not None and current_player != str(account_id):
        st.session_state.player_history.append(current_player)

    st.session_state["player"] = str(account_id)
    st.session_state["auto-sync-player"] = True
    st.session_state["period-days"] = 0
    st.session_state["hero-filter"] = []
    st.session_state["match-page"] = 0
    st.session_state["dashboard-tabs"] = tx(language, "trend_tab")


STEAM_LOGIN_COOKIE = "deadlock_tracker_steam"
STEAM_LOGIN_STATE_COOKIE = "deadlock_tracker_steam_state"
STEAM_LOGIN_MAX_AGE = 30 * 24 * 60 * 60
STEAM_LOGIN_STATE_MAX_AGE = 10 * 60


def _secret_value(name: str) -> str:
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        return str(st.secrets.get(name, "")).strip()
    except (FileNotFoundError, KeyError):
        return ""


def _steam_login_secret() -> str:
    secret = _secret_value("STEAM_LOGIN_SECRET")
    return secret if len(secret) >= 32 else ""


def _steam_login_cookie_value(account_id: int, secret: str, now: int | None = None) -> str:
    expires = (now if now is not None else int(datetime.now(tz=timezone.utc).timestamp()))
    expires += STEAM_LOGIN_MAX_AGE
    payload = f"{account_id}:{expires}"
    signature = hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{payload}:{signature}"


def _account_id_from_steam_cookie(value: str | None, secret: str, now: int | None = None) -> int | None:
    if not value:
        return None
    try:
        raw_account_id, raw_expires, signature = value.split(":")
        account_id = dt.to_account_id(raw_account_id)
        expires = int(raw_expires)
    except (ValueError, TypeError):
        return None
    payload = f"{raw_account_id}:{raw_expires}"
    expected = hmac.new(secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256).hexdigest()
    current_time = now if now is not None else int(datetime.now(tz=timezone.utc).timestamp())
    if expires <= current_time or not hmac.compare_digest(signature, expected):
        return None
    return account_id


def _steam_openid_base_url() -> str:
    configured_url = _secret_value("STEAM_OPENID_RETURN_URL")
    context = getattr(st, "context", None)
    current_url = getattr(context, "url", None)
    raw_url = configured_url or current_url or "https://deadlocktracker.streamlit.app/"
    parsed = urlsplit(str(raw_url))
    if not configured_url and parsed.hostname not in (
        "deadlocktracker.streamlit.app",
        "localhost",
        "127.0.0.1",
    ):
        parsed = urlsplit("https://deadlocktracker.streamlit.app/")
    local_http = parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1")
    if not parsed.netloc or (parsed.scheme != "https" and not local_http):
        raise ValueError("Steam OpenID return URL must use HTTPS (HTTP is allowed for localhost)")
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", "", ""))


def _steam_login_account(cookie_manager, language: str) -> int | None:
    secret = _steam_login_secret()
    if not secret:
        return None

    params = dict(st.query_params)
    if "openid.mode" in params:
        cookies = cookie_manager.cookie_manager(
            method="getAll",
            key="steam-login-callback-cookie-readiness",
            default=None,
        )
        if cookies is None:
            st.session_state["steam-login-callback-pending"] = True
            return None
    else:
        cookies = cookie_manager.get_all() or {}
    account_id = _account_id_from_steam_cookie(
        cookies.get(STEAM_LOGIN_COOKIE),
        secret,
    )
    if "openid.mode" not in params:
        return account_id

    try:
        state = cookies.get(STEAM_LOGIN_STATE_COOKIE)
        if not state or not hmac.compare_digest(str(params.get("steam_state", "")), state):
            raise dt.SteamProfileError("Steam sign-in state did not match the pending request")
        base_url = _steam_openid_base_url()
        expected_return_to = f"{base_url}?{urlencode({'steam_state': state})}"
        account_id = dt.verify_steam_openid_response(params, expected_return_to)
        cookie_manager.set(
            STEAM_LOGIN_COOKIE,
            _steam_login_cookie_value(account_id, secret),
            key="steam-login-cookie-set",
            expires_at=datetime.now(tz=timezone.utc) + timedelta(seconds=STEAM_LOGIN_MAX_AGE),
            secure=base_url.startswith("https://"),
            same_site="lax",
        )
        st.session_state["player"] = str(account_id)
        st.session_state["steam-login-account"] = account_id
        st.session_state["steam-login-message"] = tx(language, "steam_login_success")
    except (dt.SteamProfileError, ValueError) as error:
        st.session_state["steam-login-message"] = tx(
            language,
            "steam_login_error",
            error=_localized_error(error, language),
        )
        st.session_state["steam-login-error"] = True
    finally:
        st.session_state.pop("steam-login-state", None)
        if STEAM_LOGIN_STATE_COOKIE in cookie_manager.cookies:
            cookie_manager.delete(
                STEAM_LOGIN_STATE_COOKIE,
                key="steam-login-state-cookie-delete",
            )
        st.query_params.clear()
    st.rerun()
    return account_id


def _steam_login_url(cookie_manager) -> str | None:
    state = cookie_manager.cookies.get(STEAM_LOGIN_STATE_COOKIE)
    if not state:
        state = secrets.token_urlsafe(24)
        cookie_manager.set(
            STEAM_LOGIN_STATE_COOKIE,
            state,
            key="steam-login-state-cookie-set",
            expires_at=datetime.now(tz=timezone.utc) + timedelta(seconds=STEAM_LOGIN_STATE_MAX_AGE),
            secure=_steam_openid_base_url().startswith("https://"),
            same_site="lax",
        )
        return None
    base_url = _steam_openid_base_url()
    parsed = urlsplit(base_url)
    realm = urlunsplit((parsed.scheme, parsed.netloc, "/", "", ""))
    return dt.steam_openid_login_url(
        f"{base_url}?{urlencode({'steam_state': state})}",
        realm,
    )


def render(conn) -> None:
    auto_sync_player = bool(st.session_state.pop("auto-sync-player", False))
    lugar_titulo = st.container()
    language = "en" if st.session_state.get("language-choice", "EN") == "EN" else "es"
    with lugar_titulo:
        izquierda, derecha = st.columns([3, 2], vertical_alignment="top")
        title_column, language_column = izquierda.columns([2.4, 1], vertical_alignment="top")
        title_slot = title_column.empty()
        with title_column.container(key="brand-title"):
            st.image(
                str(diseno.TITULO),
                width="stretch",
                alt="Deadlock Tracker",
            )
        language_choice = language_column.radio(
            tx(language, "language"),
            ["EN", "ES"],
            key="language-choice",
            help=tx(language, "language_help"),
            label_visibility="collapsed",
            horizontal=True,
        )
        language = "en" if language_choice == "EN" else "es"
        featured_slot = derecha.empty()
    cookie_manager = None
    login_secret = _steam_login_secret()
    signed_in_account = None
    login_callback_pending = False
    if login_secret:
        cookie_manager = stx.CookieManager(key="steam-login-cookie-manager")
        signed_in_account = _steam_login_account(cookie_manager, language)
        login_callback_pending = bool(
            st.session_state.pop("steam-login-callback-pending", False)
        )
        if signed_in_account is not None and not st.session_state.get("player"):
            st.session_state["player"] = str(signed_in_account)

    with st.container(border=True, key="player-browser"):
        st.markdown(
            f'<div class="player-browser-heading"><strong>{tx(language, "player_browser_title")}</strong>'
            f'<span>{tx(language, "player_browser_hint")}</span></div>',
            unsafe_allow_html=True,
        )
        if login_secret and cookie_manager is not None:
            login_col, signout_col = st.columns([1, 1], vertical_alignment="center")
            if signed_in_account is None:
                if login_callback_pending:
                    login_col.button(
                        tx(language, "steam_login_preparing"),
                        key="steam-login-callback-pending",
                        disabled=True,
                        width="stretch",
                    )
                else:
                    try:
                        login_url = _steam_login_url(cookie_manager)
                        if login_url:
                            login_col.link_button(
                                tx(language, "steam_sign_in"),
                                login_url,
                                type="secondary",
                                width="stretch",
                            )
                        else:
                            login_col.button(
                                tx(language, "steam_login_preparing"),
                                key="steam-login-preparing",
                                disabled=True,
                                width="stretch",
                            )
                    except ValueError as error:
                        login_col.warning(_localized_error(error, language))
            else:
                login_col.caption(tx(language, "steam_signed_in"))
                if signout_col.button(tx(language, "steam_sign_out"), key="steam-sign-out"):
                    cookie_manager.delete(STEAM_LOGIN_COOKIE, key="steam-login-cookie-delete")
                    st.session_state.pop("steam-login-account", None)
                    st.session_state["player"] = ""
                    st.rerun()
        else:
            login_col, setup_col = st.columns([1, 2], vertical_alignment="center")
            login_col.button(
                tx(language, "steam_sign_in"),
                key="steam-login-unconfigured",
                disabled=True,
                help=tx(language, "steam_login_setup"),
                width="stretch",
            )
            setup_col.caption(tx(language, "steam_login_setup"))
        login_message = st.session_state.pop("steam-login-message", None)
        if login_message:
            if st.session_state.pop("steam-login-error", False):
                st.error(login_message)
            else:
                st.success(login_message)
        c_jugador, c_sincronizar = st.columns([3.5, 1.1], vertical_alignment="bottom")
        player = c_jugador.text_input(
            tx(language, "player_label"),
            key="player",
            placeholder="kev1 or https://steamcommunity.com/id/kev1",
        )
        sincronizar = c_sincronizar.button(
            tx(language, "sync_now"),
            type="primary",
            disabled=not player.strip(),
            width="stretch",
            key="sync-player",
        )
    avisos = st.container()  # resultado de la sincronización, justo debajo de la barra
    if sincronizar or auto_sync_player:
        try:
            with st.spinner(tx(language, "loading_history")):
                _, n_api, new_ids = dt.sync_player(conn, player, dt.default_fetch())
            avisos.success(tx(language, "sync_success", total=n_api, new=len(new_ids)))
        except (dt.ApiError, ValueError) as err:
            avisos.error(_localized_error(err, language))

    if not player.strip():
        title_slot.markdown(diseno.titulo_html(language=language), unsafe_allow_html=True)
        return
    try:
        account_id = dt.resolve_player_account_id(player)
    except ValueError:
        title_slot.markdown(diseno.titulo_html(language=language), unsafe_allow_html=True)
        st.error(tx(language, "invalid_player"))
        return
    except dt.SteamProfileError as error:
        title_slot.markdown(diseno.titulo_html(language=language), unsafe_allow_html=True)
        st.error(_localized_error(error, language))
        return

    try:
        profile, profile_unavailable = _steam_profile(account_id), False
    except dt.SteamProfileError:
        profile, profile_unavailable = None, True
    names = dt.hero_names(conn)
    all_rows = dt.load_matches(conn, account_id)
    tracked_duration = sum(_number(row.get("duration_s")) or 0 for row in all_rows)
    hours_played = tracked_duration / 3600 if tracked_duration else None
    playing_since = _playing_since_label(all_rows, language)
    rows = all_rows
    if not rows:
        title_slot.markdown(
            diseno.titulo_html(
                playing_since,
                account_id,
                profile,
                profile_unavailable,
                language,
                hours_played,
            ),
            unsafe_allow_html=True,
        )
        st.info(tx(language, "no_matches", account_id=account_id))
        return
    df = to_frame(rows, names)
    _encabezado(
        title_slot,
        featured_slot,
        playing_since,
        account_id,
        profile,
        profile_unavailable,
        rows,
        names,
        language,
        hours_played,
        all_rows,
    )

    s = dt.summarize(rows)
    kind, n = s["streak"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric(tx(language, "matches"), s["matches"], border=True)
    c2.metric(
        tx(language, "win_rate"),
        dt.fmt_pct(s["win_rate"]),
        f"{s['wins']}W-{s['losses']}L",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )
    c3.metric(
        tx(language, "kda"),
        dt.fmt(s["kda"], ".2f"),
        f"{dt.fmt(s['avg_kills'], '.1f')}/{dt.fmt(s['avg_deaths'], '.1f')}/{dt.fmt(s['avg_assists'], '.1f')} {tx(language, 'average')}",
        delta_color="off",
        delta_arrow="off",
        border=True,
    )
    streak_state = "win" if kind == "W" else "loss" if kind == "L" else "neutral"
    with c4.container(key=f"streak-metric-{streak_state}"):
        st.metric(
            tx(language, "streak"),
            f"{n}{kind}" if kind else "-",
            delta=None,
            help=tx(language, "last_ten"),
            border=True,
        )
        st.markdown(
            diseno.match_form_html(s["form"], language),
            unsafe_allow_html=True,
        )
    c5.metric(
        tx(language, "duration_avg"),
        dt.fmt_dur(s["avg_duration_s"]),
        border=True,
    )

    tab_names = [
        tx(language, "trend_tab"),
        tx(language, "activity_tab"),
        tx(language, "heroes_tab"),
        tx(language, "matches_tab"),
        tx(language, "players_tab"),
    ]
    tab_trend, tab_activity, tab_heroes, tab_matches, tab_players, tab_rank = st.tabs(
        tab_names + [tx(language, "rank_tab")],
        key="dashboard-tabs",
        on_change="rerun",
    )

    if tab_trend.open:
        with tab_trend:
            if len(df) < MIN_TREND:
                st.info(tx(language, "trend_not_enough", minimum=MIN_TREND))
            else:
                window = st.slider(
                    tx(language, "trend_window"),
                    5,
                    50,
                    20,
                    key="trend-window",
                )
                tr = trend(df, window)
                st.caption(tx(language, "trend_explainer", window=window))
                st.subheader(tx(language, "trend_wr", window=window))
                valid_wr = tr.dropna(subset=["wr"])
                if not valid_wr.empty:
                    show(
                        line_chart(
                            tr,
                            "wr",
                            tx(language, "trend_wr_chart"),
                            ".1f",
                            rule=50,
                            language=language,
                        ),
                        tx(language, "trend_explainer", window=window),
                    )
                    latest = valid_wr.iloc[-1]
                    st.info(tx(
                        language,
                        "trend_reading",
                        rate=f"{latest['wr']:.1f}",
                        kda="-" if pd.isna(latest["kda"]) else f"{latest['kda']:.2f}",
                    ))
                else:
                    st.info(tx(language, "no_results"))
                st.subheader(tx(language, "trend_kda", window=window))
                show(
                    line_chart(
                        tr,
                        "kda",
                        tx(language, "trend_kda_chart"),
                        ".2f",
                        language=language,
                    ),
                    tx(language, "trend_explainer", window=window),
                )

    if tab_activity.open:
        with tab_activity:
            daily = daily_results(df)
            if daily.empty:
                st.info(tx(language, "no_results"))
            else:
                st.subheader(tx(language, "daily_results"))
                most_active = daily.assign(games=daily["Victorias"] + daily["Derrotas"]).sort_values(
                    ["games", "day"],
                    ascending=[False, False],
                ).iloc[0]
                show(
                    daily_chart(daily, language),
                    tx(
                        language,
                        "active_day",
                        date=most_active["day"].strftime("%Y-%m-%d"),
                        games=int(most_active["games"]),
                        wins=int(most_active["Victorias"]),
                    ),
                )
                st.info(tx(
                    language,
                    "active_day",
                    date=most_active["day"].strftime("%Y-%m-%d"),
                    games=int(most_active["games"]),
                    wins=int(most_active["Victorias"]),
                ))
                st.subheader(tx(language, "hourly_win_rate"))
                hourly = hourly_winrate(df)
                show(
                    hourly_chart(hourly, language),
                    tx(language, "hour_explainer"),
                )
                st.caption(tx(language, "hour_explainer"))
                reliable_hours = hourly[hourly["games"] >= 5]
                if reliable_hours.empty:
                    st.caption(tx(language, "no_reliable_hour"))
                else:
                    best_hour = reliable_hours.sort_values(
                        ["wr", "games"],
                        ascending=[False, False],
                    ).iloc[0]
                    st.caption(tx(
                        language,
                        "best_hour",
                        hour=int(best_hour["hour"]),
                        rate=f"{best_hour['wr']:.1f}",
                        games=int(best_hour["games"]),
                    ))

    if tab_heroes.open:
        with tab_heroes:
            min_games = st.slider(
                tx(language, "min_hero_games"),
                1,
                20,
                1,
                key="min-hero-games",
            )
            hf = hero_frame(rows, names, min_games)
            if hf.empty:
                st.info(tx(language, "hero_min_not_met"))
            else:
                hero_visuals, asset_error = _cached_hero_visuals_with_states()
                if asset_error:
                    st.warning(tx(language, "hero_assets_error", error=_localized_error(dt.ApiError(asset_error), language)))
                visuals_by_name = {
                    names.get(hero_id): {
                        **visuals,
                        "wiki_portrait_url": None,
                    }
                    for hero_id, visuals in hero_visuals.items()
                    if names.get(hero_id)
                }
                for hero_name in hf["hero"]:
                    visuals_by_name.setdefault(hero_name, {"wiki_portrait_url": None})
                try:
                    wiki_hero_images = _cached_wiki_hero_images(
                        tuple(hf["hero"].tolist())
                    )
                except dt.ApiError as err:
                    _show_wiki_fallback_notice(language, "hero_wiki_error", err)
                    wiki_hero_images = {}
                for hero_name, image_url in wiki_hero_images.items():
                    if hero_name in visuals_by_name:
                        visuals_by_name[hero_name]["wiki_portrait_url"] = image_url
                selected_id = st.session_state.get("selected_hero_id")
                selected_hero = next(
                    (
                        name
                        for name in hf["hero"]
                        if names.get(selected_id) == name
                    ),
                    hf.iloc[0]["hero"],
                )
                selected = hf.loc[hf["hero"] == selected_hero].iloc[0]
                hero_id = next((hid for hid, name in names.items() if name == selected_hero), None)
                selected_visuals = visuals_by_name.get(selected_hero, {})
                portrait_url, prefer_remote = hero_portrait(selected_visuals, selected["wr"])
                rate = _number(selected["wr"])
                art_state = "killstreak" if prefer_remote and rate is not None and rate > 55 else None
                top_hero = selected_hero == hf.iloc[0]["hero"]
                feature_stats = tx(
                    language,
                    "hero_feature_stats",
                    games=int(selected["games"]),
                    rate="-" if rate is None else f"{rate:.1f}",
                )
                with st.container(border=True, key=f"hero-build-panel-{hero_id}"):
                    art_column, details_column = st.columns([.78, 1.22], gap="medium")
                    with art_column:
                        st.markdown(
                            diseno.hero_spotlight_art_html(
                                selected_hero,
                                portrait_url,
                                art_state,
                                prefer_remote=(
                                    portrait_url == selected_visuals.get("wiki_portrait_url")
                                ),
                            ),
                            unsafe_allow_html=True,
                        )
                    with details_column:
                        st.markdown(
                            diseno.hero_spotlight_heading_html(
                                selected_hero,
                                tx(language, "top_hero" if top_hero else "selected_hero"),
                                feature_stats,
                                selected_visuals.get("name_image_url"),
                            ),
                            unsafe_allow_html=True,
                        )
                        summary_cols = st.columns(2)
                        summary_cols[0].metric(tx(language, "hero_games"), int(selected["games"]))
                        summary_cols[1].metric(
                            tx(language, "hero_wr"),
                            "-" if pd.isna(selected["wr"]) else f'{selected["wr"]:.1f}%',
                        )
                        summary_cols[0].metric(
                            tx(language, "hero_kda"),
                            "-" if pd.isna(selected["kda"]) else f'{selected["kda"]:.2f}',
                        )
                        summary_cols[1].metric(
                            tx(language, "hero_wl"),
                            f'{int(selected["wins"])} / {int(selected["losses"])}',
                        )
                        average_kda = " / ".join(
                            "-" if pd.isna(selected[key]) else f'{selected[key]:.1f}'
                            for key in ("k", "d", "a")
                        )
                        st.markdown(
                            f"**{tx(language, 'hero_avg_kda')}:** {average_kda}"
                        )
                        st.subheader(tx(language, "common_items", hero=selected_hero))
                        try:
                            with st.spinner(tx(language, "items_loading")):
                                builds = _common_items(rows, account_id, hero_id)
                        except (dt.ApiError, ValueError) as err:
                            st.warning(tx(language, "items_error", error=_localized_error(err, language)))
                            builds = {}
                        build = builds.get(hero_id)
                        if build is None or build["analyzed_games"] == 0:
                            st.info(tx(language, "no_item_data"))
                        elif build["phase_data_games"] == 0:
                            st.info(tx(language, "no_item_timing"))
                        else:
                            phase_order = ("early", "mid", "late")
                            items_by_phase = {
                                phase: build["phases"][phase][:8]
                                for phase in phase_order
                            }
                            item_names = tuple(dict.fromkeys(
                                item["name"]
                                for phase in phase_order
                                for item in items_by_phase[phase]
                            ))
                            try:
                                wiki_icons = (
                                    _cached_wiki_item_icons(item_names)
                                    if item_names
                                    else {}
                                )
                            except dt.ApiError as err:
                                _show_wiki_fallback_notice(language, "wiki_error", err)
                                wiki_icons = {}
                            st.caption(tx(
                                language,
                                "items_phase_sample",
                                analyzed=build["phase_data_games"],
                                sample=build["sample_games"],
                            ))
                            phase_tabs = st.tabs([
                                tx(language, f"item_phase_{phase}")
                                for phase in phase_order
                            ])
                            for phase, phase_tab in zip(phase_order, phase_tabs):
                                with phase_tab:
                                    visible_items = items_by_phase[phase]
                                    if not visible_items:
                                        st.info(tx(language, "no_phase_items"))
                                        continue
                                    for item in visible_items:
                                        if item["name"] in wiki_icons:
                                            item["image_url"] = wiki_icons[item["name"]]
                                    st.markdown(
                                        diseno.objetos_comunes_html(
                                            visible_items,
                                            language,
                                        ),
                                        unsafe_allow_html=True,
                                    )
                _render_hero_selector(hf, visuals_by_name, names, language)

    if tab_matches.open:
        with tab_matches:
            with st.container(border=True, key="matches-filters"):
                st.markdown(f"**{tx(language, 'matches_filters')}**")
                filter_period, filter_heroes = st.columns([1, 2], vertical_alignment="bottom")
                period_days = filter_period.selectbox(
                    tx(language, "period"),
                    [0, 7, 30, 90],
                    format_func=lambda days: tx(
                        language,
                        {0: "period_all", 7: "period_7", 30: "period_30", 90: "period_90"}[days],
                    ),
                    key="period-days",
                )
                match_rows = rows if period_days == 0 else dt.load_matches(conn, account_id, period_days)
                chosen_heroes = filter_heroes.multiselect(
                    tx(language, "hero_filter"),
                    sorted({hero_label(row["hero_id"], names) for row in rows}),
                    placeholder=tx(language, "all_heroes"),
                    key="hero-filter",
                )
                match_period_key = {
                    0: "period_all",
                    7: "period_7",
                    30: "period_30",
                    90: "period_90",
                }[period_days]
                st.caption(tx(language, match_period_key))
            if chosen_heroes:
                match_rows = [
                    row
                    for row in match_rows
                    if hero_label(row["hero_id"], names) in chosen_heroes
                ]
            if not match_rows:
                st.info(tx(language, "no_matches", account_id=account_id))
            page_size = 10
            page_count = ceil(len(match_rows) / page_size)
            page = 0
            if page_count > 1:
                if st.session_state.get("match-page", 0) >= page_count:
                    st.session_state["match-page"] = 0
                page = st.selectbox(
                    tx(language, "page_matches"),
                    range(page_count),
                    format_func=lambda value: tx(
                        language,
                        "page_range",
                        start=value * page_size + 1,
                        end=min((value + 1) * page_size, len(match_rows)),
                    ),
                    key="match-page",
                )
            start = page * page_size
            page_rows = match_rows[start : start + page_size]
            match_ids = tuple(
                int(row["match_id"])
                for row in page_rows
                if row.get("match_id") is not None
            )
            try:
                with st.spinner(tx(language, "details_loading")):
                    metadata = _cached_match_details(match_ids) if match_ids else []
            except (dt.ApiError, ValueError) as err:
                st.warning(tx(language, "details_error", error=_localized_error(err, language)))
                metadata = []
            metadata_by_id = {
                int(match["match_id"]): match
                for match in metadata
                if isinstance(match, dict) and match.get("match_id") is not None
            }
            hero_visuals, asset_error = _cached_hero_visuals_with_states()
            if asset_error:
                st.warning(tx(
                    language,
                    "hero_assets_error",
                    error=_localized_error(dt.ApiError(asset_error), language),
                ))
            missing_art_names = tuple(dict.fromkeys(
                hero_label(row.get("hero_id"), names)
                for row in page_rows
                if row.get("hero_id") is not None
                and not hero_visuals.get(int(row["hero_id"]), {}).get("portrait_url")
            ))
            try:
                wiki_hero_images = (
                    _cached_wiki_hero_images(missing_art_names)
                    if missing_art_names
                    else {}
                )
            except dt.ApiError as err:
                _show_wiki_fallback_notice(language, "hero_wiki_error", err)
                wiki_hero_images = {}
            st.caption(tx(language, "rank_explainer"))
            if not _match_header_art_supported():
                st.warning(tx(language, "match_art_renderer_outdated"))
            for row in page_rows:
                match_id = int(row["match_id"])
                hero_id = _number(row.get("hero_id"))
                hero_name = hero_label(row.get("hero_id"), names)
                hero_visual = (
                    hero_visuals.get(int(hero_id), {})
                    if hero_id is not None
                    else {}
                )
                _render_match_card(
                    row,
                    metadata_by_id.get(match_id, {}),
                    account_id,
                    names,
                    language,
                    hero_visual.get("portrait_url") or wiki_hero_images.get(hero_name),
                    hero_visual.get("name_image_url"),
                )

    if tab_players.open:
        with tab_players:
            # Back button if we have navigation history
            if st.session_state.get("player_history"):
                col_back, _ = st.columns([1, 10])
                with col_back:
                    if st.button("← Atrás", help="Ver perfil anterior"):
                        prev = st.session_state.player_history.pop()
                        st.session_state.player = prev
                        st.rerun()

            st.caption(tx(language, "players_intro"))
            roster_rows = rows[:100]
            roster_ids = tuple(
                int(row["match_id"])
                for row in roster_rows
                if row.get("match_id") is not None
            )
            if len(rows) > len(roster_rows):
                st.caption(tx(language, "players_limit", count=len(roster_rows)))
            try:
                with st.spinner(tx(language, "players_loading")):
                    rosters = _cached_player_rosters(roster_ids) if roster_ids else []
            except (dt.ApiError, ValueError) as err:
                st.warning(tx(
                    language,
                    "players_fetch_error",
                    error=_localized_error(err, language),
                ))
                rosters = []
            encounters, covered = aggregate_encounters(roster_rows, rosters, account_id)
            latest_rank = latest_player_rank(roster_rows, rosters, account_id)
            rank_state_key = f"player-rank-{account_id}"
            if latest_rank and st.session_state.get(rank_state_key) != latest_rank:
                st.session_state[rank_state_key] = latest_rank
                st.rerun()
            st.caption(tx(
                language,
                "players_found",
                covered=covered,
                total=len(roster_rows),
            ))
            display_limit = 12
            st.caption(tx(language, "players_display_limit", count=display_limit))
            visible_by_side = {
                key: encounters[key][:display_limit]
                for key in ("teammates", "opponents")
            }
            profile_ids = tuple(sorted({
                player["account_id"]
                for players in visible_by_side.values()
                for player in players
            }))
            with st.spinner(tx(language, "players_profiles_loading")):
                profiles, profile_error = _cached_steam_profiles(profile_ids)
            if profile_error:
                st.warning(tx(language, "steam_api_error", error=profile_error))
            unavailable_profiles = sum(
                profile_result[1]
                for profile_result in profiles.values()
            )
            if unavailable_profiles:
                st.caption(tx(
                    language,
                    "steam_profiles_unavailable",
                    count=unavailable_profiles,
                ))
            hero_visuals, hero_error = _cached_hero_visuals_with_states()
            if hero_error:
                st.warning(tx(
                    language,
                    "hero_assets_error",
                    error=_localized_error(dt.ApiError(hero_error), language),
                ))
            columns = st.columns(2)
            for column, key in zip(columns, ("teammates", "opponents")):
                with column.container(key=f"players-side-heading-{key}"):
                    st.subheader(tx(language, key))
                players = []
                for player in visible_by_side[key]:
                    profile, _ = profiles.get(player["account_id"], (None, True))
                    hero_id = player.get("last_hero_id")
                    visuals = hero_visuals.get(hero_id, {})
                    players.append({
                        **player,
                        "name": (profile or {}).get("name") or player.get("name"),
                        "avatar_url": (profile or {}).get("avatar_url") or player.get("avatar_url"),
                        "side": key,
                        "last_hero": (
                            hero_label(hero_id, names)
                            if hero_id is not None
                            else tx(language, "unknown")
                        ),
                        "last_hero_image_url": visuals.get("portrait_url"),
                    })
                if players:
                    for player in players[:display_limit]:
                        account_id = int(player["account_id"])
                        with column.container(
                            key=f"player-card-{key}-{account_id}"
                        ):
                            st.markdown(
                                diseno.player_encounter_html(player, language),
                                unsafe_allow_html=True,
                            )
                            player_name = player.get("name") or (
                                f"Player {account_id}" if language == "en"
                                else f"Jugador {account_id}"
                            )
                            st.button(
                                player_name,
                                key=f"player-switch-{key}-{account_id}",
                                on_click=_select_player_profile,
                                args=(account_id, language),
                            )
                else:
                    column.info(tx(language, "no_encounters"))

    if tab_rank.open:
        with tab_rank:
            roster_rows = rows[:100]
            roster_ids = tuple(
                int(row["match_id"])
                for row in roster_rows
                if row.get("match_id") is not None
            )
            try:
                with st.spinner(tx(language, "players_loading")):
                    rosters = _cached_player_rosters(roster_ids) if roster_ids else []
            except (dt.ApiError, ValueError) as err:
                st.warning(tx(
                    language,
                    "players_fetch_error",
                    error=_localized_error(err, language),
                ))
                rosters = []
            latest = latest_player_rank(roster_rows, rosters, account_id)
            if latest:
                display_rank = latest.get("display_rank")
                latest["neighbors"] = _rank_neighbors(display_rank)
                st.markdown(
                    diseno.rank_tab_html(latest, language),
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    diseno.rank_tab_html(None, language),
                    unsafe_allow_html=True,
                )


def main() -> None:
    st.set_page_config(
        page_title="Deadlock Tracker",
        page_icon=":material/analytics:",
        layout="wide",
    )
    st.html(f"<style>{diseno.CSS}</style>")
    db_path = os.environ.get("DEADLOCK_DB", "deadlock.db")  # no hay campo en pantalla: se elige con la variable
    try:
        conn = dt.connect(db_path)
    except sqlite3.Error as err:
        language = "en" if st.session_state.get("language-choice") == "EN" else "es"
        st.error(tx(language, "database_error", path=db_path, error=err))
        st.stop()
    try:
        render(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
