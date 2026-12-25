"""Trabajo de red en hilos de fondo: sincronizacion, detalle de partida, perfil.

Cada tarea abre su propia conexion SQLite (el nucleo lo exige) y la cierra.
Las respuestas de detalle se guardan en cache de disco con TTL.
"""
from __future__ import annotations

import logging
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any

import deadlock_tracker as dt

from data import analytics, database, insights
from data.game import ROMAN, hero_visual, queue_label, team_key, team_title
from data.roster import decorate_roster, player_name, team_color
from services import cache, gallery
from services.i18n import language as current_language
from services.i18n import tr

log = logging.getLogger("deadlock.sync")

DETAIL_TTL = 6 * 3600
CATALOG_TTL = 24 * 3600
PROFILE_TTL = 3600
RANK_TTL = 1800
PROFILE_DB_TTL = 7 * 86400
_DAMAGE_FIELDS = (
    ("player_damage", "Daño a héroes", "Hero damage"),
    ("player_damage_taken", "Daño recibido", "Damage taken"),
    ("creep_damage", "Súbditos", "Creeps"),
    ("neutral_damage", "Neutrales", "Neutrals"),
    ("boss_damage", "Jefes", "Bosses"),
)
_EXTRA_FIELDS = (
    ("player_healing", "Curación", "Healing"),
    ("damage_mitigated", "Daño mitigado", "Damage mitigated"),
    ("ability_kills", "Bajas por habilidad", "Ability kills"),
    ("bullet_kills", "Bajas por bala", "Bullet kills"),
    ("headshot_kills", "Tiros a la cabeza", "Headshot kills"),
)
_SLOT_ORDER = ("weapon", "vitality", "spirit", "other")


def _dec_sep() -> str:
    return "," if current_language() == "es" else "."


def _compact(value: Any) -> str:
    if value is None:
        return "—"
    value = float(value)
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M".replace(".", _dec_sep())
    if abs(value) >= 1000:
        return f"{value / 1000:.1f}k".replace(".", _dec_sep())
    return f"{value:.0f}"


def _thousands(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.0f}".replace(",", ".")


def _clock(seconds: Any) -> str:
    try:
        total = int(seconds)
    except (TypeError, ValueError):
        return "—"
    return f"{total // 60}:{total % 60:02d}"


def _fetch_history(account_id: int, fetch, min_ts: int | None = None) -> list:
    params = {"min_unix_timestamp": int(min_ts)} if min_ts else None
    data = fetch(f"/v1/players/{int(account_id)}/match-history", params)
    if not isinstance(data, list):
        raise dt.ApiError("formato inesperado en match-history")
    return data


def _save_rank_history(conn, account_id: int, entries: list) -> None:
    """Guarda el badge de rango por partida (progreso de rango en Tendencias)."""
    database.ensure_rank_table(conn)
    rows = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        try:
            badge = int(entry.get("ranked_display_badge"))
            match_id = int(entry.get("match_id"))
        except (TypeError, ValueError):
            continue
        if badge <= 0 or match_id <= 0:
            continue
        delta = entry.get("ranked_delta")
        rows.append((
            int(account_id), match_id, entry.get("start_time"), badge,
            int(delta) if isinstance(delta, (int, float)) else None,
        ))
    if rows:
        with conn:
            conn.executemany(
                "INSERT INTO rank_history(account_id, match_id, start_time, badge, delta) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(account_id, match_id) DO UPDATE SET "
                "start_time=excluded.start_time, badge=excluded.badge, delta=excluded.delta",
                rows,
            )


def sync_player_now(db_path: str, player: int) -> dict:
    """Sincroniza el historial: incremental desde la ultima partida guardada."""
    conn = dt.connect(db_path)
    try:
        account_id = int(dt.resolve_player_account_id(player))
        fetch = dt.default_fetch()
        row = conn.execute(
            "SELECT MAX(start_time) FROM matches WHERE account_id = ?", (account_id,)
        ).fetchone()
        latest = int(row[0]) if row and row[0] else 0
        # incremental: una hora de solape para completar partidas en curso o recien cerradas
        min_ts = max(0, latest - 3600) if latest else None
        data = _fetch_history(account_id, fetch, min_ts)
        rows = [
            dt.parse_entry(account_id, e)
            for e in data
            if isinstance(e, dict) and e.get("match_id") is not None
        ]
        new_ids = dt.save_matches(conn, rows)
        _save_rank_history(conn, account_id, data)
        try:
            names, _ = dt.fetch_hero_catalog(fetch)
            dt.save_heroes(conn, names)
        except dt.ApiError as err:
            log.info("no se actualizaron los heroes: %s", err)
        dt.set_default_player(conn, account_id)
        total = dt.count_matches(conn, account_id)
        return {
            "account_id": account_id, "api": int(len(rows)), "new": len(new_ids),
            "total": int(total), "incremental": bool(min_ts),
        }
    finally:
        conn.close()


def change_player(db_path: str, text: str) -> int:
    """Valida el jugador (ID, SteamID64, [U:1:N], URL) y lo guarda como activo."""
    account_id = int(dt.resolve_player_account_id(text.strip()))
    conn = dt.connect(db_path)
    try:
        dt.set_default_player(conn, account_id)
    finally:
        conn.close()
    return account_id


def _download_asset(filename: str, url: str | None, timeout: int = 6) -> str:
    """Descarga una imagen pequena a la cache local (reutiliza el archivo si existe)."""
    if not url:
        return ""
    from services.paths import cache_dir

    try:
        target = cache_dir() / filename
        if target.is_file() and target.stat().st_size > 0:
            return str(target)
        req = urllib.request.Request(url, headers={"User-Agent": "deadlock-tracker/0.2"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(1_000_001)
        if not raw or len(raw) > 1_000_000:
            return ""
        tmp = target.with_suffix(".tmp")
        tmp.write_bytes(raw)
        os.replace(tmp, target)
        return str(target)
    except Exception as err:  # noqa: BLE001
        log.info("imagen no disponible (%s): %s", filename, err)
        return ""


def _download_avatar(account_id: int, url: str | None) -> str:
    """Guarda el avatar de Steam en la cache local (reutiliza el archivo si ya existe)."""
    return _download_asset(f"avatar-{int(account_id)}.img", url)


def _file_uri(path: str) -> str:
    if not path:
        return ""
    try:
        return Path(str(path)).resolve().as_uri()
    except (OSError, ValueError):
        return ""


def _asset_uri(path: str, remote: str = "") -> str:
    return _file_uri(path) or remote or ""


def _parallel(jobs: list[tuple]) -> list:
    """Ejecuta (fn, args...) en paralelo (descargas pequenas); devuelve resultados en orden."""
    if not jobs:
        return []
    if len(jobs) == 1:
        fn, args = jobs[0][0], jobs[0][1:]
        try:
            return [fn(*args)]
        except Exception:  # noqa: BLE001
            return [None]
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = []
        for job in jobs:
            fn, args = job[0], job[1:]
            futures.append(pool.submit(fn, *args))
        results = []
        for future in futures:
            try:
                results.append(future.result())
            except Exception:  # noqa: BLE001
                results.append(None)
        return results


def load_profile(account_id: int) -> dict:
    """Nombre publico y avatar de Steam (cache 1 h). Si falla, devuelve {} sin romper."""
    key = f"profile-{account_id}"
    cached = cache.get(key, PROFILE_TTL)
    if isinstance(cached, dict) and "name" in cached and "avatar_url" in cached:
        avatar_path = _download_avatar(account_id, cached.get("avatar_url"))
        if avatar_path and cached.get("avatar_path") != avatar_path:
            cached = {**cached, "avatar_path": avatar_path}
            cache.put(key, cached)
        return cached
    try:
        profile = dt.fetch_steam_profile(account_id)
    except dt.SteamProfileError as err:
        log.info("perfil de Steam no disponible: %s", err)
        return {}
    avatar_url = str(profile.get("avatar_url") or "")
    data = {
        "name": str(profile.get("name") or "")[:64],
        "avatar_url": avatar_url,
        "avatar_path": _download_avatar(account_id, avatar_url),
    }
    cache.put(key, data)
    return data


def load_item_catalog() -> dict:
    """Catalogo de objetos (id -> nombre, tipo y coste) con cache de 24 h."""
    cached = cache.get("catalog-items-v2", CATALOG_TTL)
    if isinstance(cached, dict) and cached and any(v.get("image_url") for v in cached.values()):
        return cached
    fetch = dt.default_fetch()
    raw = fetch("/v1/assets/items", {"language": "english"})
    if not isinstance(raw, list):
        raise dt.ApiError("formato inesperado en assets/items")
    catalog: dict[str, dict] = {}
    for item in raw:
        if not isinstance(item, dict) or item.get("type") != "upgrade" or "id" not in item:
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name:
            continue
        try:
            item_id = int(item["id"])
        except (TypeError, ValueError):
            continue
        slot = item.get("item_slot_type")
        image_url = (
            dt._trusted_asset_url(item.get("shop_image_webp"))
            or dt._trusted_asset_url(item.get("image_webp"))
            or dt._trusted_asset_url(item.get("shop_image"))
            or dt._trusted_asset_url(item.get("image"))
            or ""
        )
        catalog[str(item_id)] = {
            "name": name,
            "slot": slot if slot in ("weapon", "vitality", "spirit") else "other",
            "cost": int(item.get("cost") or 0),
            "image_url": image_url,
        }
    if catalog:
        cache.put("catalog-items-v2", catalog)
    return catalog


def _team_no(value: Any) -> int:
    text = str(value or "").strip().lower().replace(" ", "")
    if text in ("team0", "0"):
        return 0
    if text in ("team1", "1"):
        return 1
    return 1


def _player_entry(players: list, account_id: int, hero_id: Any) -> dict:
    for p in players:
        if isinstance(p, dict) and p.get("account_id") == account_id:
            return p
    for p in players:
        if isinstance(p, dict) and p.get("hero_id") == hero_id:
            return p
    return {}


def _timeline(player: dict, max_points: int = 120) -> list[dict]:
    samples = player.get("stats") or player.get("player_stats") or []
    if isinstance(samples, dict):
        samples = list(samples.values())
    points = []
    for s in samples:
        if not isinstance(s, dict):
            continue
        t = s.get("time_stamp_s")
        if not isinstance(t, (int, float)) or t < 0:
            continue
        points.append({
            "t": int(t),
            "souls": s.get("net_worth") or 0,
            "dmg": s.get("player_damage") or 0,
        })
    points.sort(key=lambda p: p["t"])
    if len(points) > max_points:
        step = max(1, len(points) // max_points)
        reduced = points[::step]
        if reduced[-1] is not points[-1]:
            reduced.append(points[-1])
        points = reduced
    return points


def _build_items(meta_match: dict, account_id: int, catalog: dict) -> dict:
    slots: dict[str, list[dict]] = {slot: [] for slot in _SLOT_ORDER}
    players = meta_match.get("players") if isinstance(meta_match, dict) else None
    entry = _player_entry(players or [], account_id, None)
    seen: set[int] = set()
    purchases = entry.get("items") or []
    if isinstance(purchases, list):
        ordered = sorted(
            (p for p in purchases if isinstance(p, dict)),
            key=lambda p: p.get("game_time_s") or 0,
        )
        for p in ordered:
            try:
                item_id = int(p.get("item_id"))
            except (TypeError, ValueError):
                continue
            if item_id in seen:
                continue
            seen.add(item_id)
            info = catalog.get(str(item_id))
            if not info:
                continue
            local_icon = gallery.item_icon(item_id)
            slots[info["slot"]].append({
                "itemId": item_id,
                "name": info["name"],
                "cost": info["cost"],
                "costText": _thousands(info["cost"]),
                "timeText": _clock(p.get("game_time_s")),
                "time": int(p.get("game_time_s") or 0),
                "icon": local_icon,
                "remoteIcon": "" if local_icon else (info.get("image_url") or ""),
            })
    # iconos actualizados: cache local (descarga en paralelo la primera vez)
    jobs, refs = [], []
    for items in slots.values():
        for item in items:
            if item["remoteIcon"]:
                jobs.append((_download_asset, f"item-{item['itemId']}.img", item["remoteIcon"], 8))
                refs.append(item)
    for item, path in zip(refs, _parallel(jobs)):
        item["icon"] = _asset_uri(str(path or ""), item["remoteIcon"])
    totals = {slot: sum(i["cost"] for i in items) for slot, items in slots.items()}
    return {
        "slots": [{"key": slot, "items": slots[slot], "totalText": _thousands(totals[slot])} for slot in _SLOT_ORDER],
        "count": sum(len(v) for v in slots.values()),
    }


# ------------------------------------------------------- rango, perfiles, plantillas
def _rank_catalog() -> list[dict]:
    cached = cache.get("catalog-ranks", CATALOG_TTL)
    if isinstance(cached, list) and cached:
        return cached
    try:
        raw = dt.fetch_rank_catalog(dt.default_fetch())
    except dt.ApiError as err:
        log.warning("catalogo de rangos no disponible: %s", err)
        return []
    ranks = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        images = item.get("images") if isinstance(item.get("images"), dict) else {}
        ranks.append({
            "tier": int(item.get("tier") or 0),
            "name": str(item.get("name") or ""),
            "color": str(item.get("color") or "#888888"),
            "images": {str(k): dt._trusted_asset_url(v) for k, v in images.items() if dt._trusted_asset_url(v)},
        })
    if ranks:
        cache.put("catalog-ranks", ranks)
    return ranks


def _rank_seasons() -> list[dict]:
    cached = cache.get("catalog-seasons", CATALOG_TTL)
    if isinstance(cached, list) and cached:
        return cached
    try:
        raw = dt.fetch_ranked_seasons(dt.default_fetch())
    except dt.ApiError as err:
        log.warning("temporadas clasificatorias no disponibles: %s", err)
        return []
    seasons = [item for item in raw if isinstance(item, dict)]
    if seasons:
        cache.put("catalog-seasons", seasons)
    return seasons


def _sub_rank_xp(seasons: list[dict], interval: int) -> list[int]:
    for season in seasons:
        intervals = season.get("intervals") or []
        if any(isinstance(i, dict) and int(i.get("interval") or 0) == interval for i in intervals):
            info = season.get("rank_info") or []
            if info and isinstance(info[0], dict):
                xp = info[0].get("sub_rank_xp") or []
                if isinstance(xp, list) and xp:
                    return [int(v) for v in xp]
        for info in season.get("rank_info") or []:
            if isinstance(info, dict) and isinstance(info.get("sub_rank_xp"), list) and info["sub_rank_xp"]:
                return [int(v) for v in info["sub_rank_xp"]]
    return [1000] * 6


def load_rank(account_id: int) -> dict:
    """Rango actual del jugador (emblema, nombre y progreso) con cache de 30 min."""
    key = f"rank-{int(account_id)}"
    cached = cache.get(key, RANK_TTL)
    if isinstance(cached, dict) and "badge" in cached:
        return cached
    try:
        data = dt.fetch_player_rank(account_id, dt.default_fetch())
    except dt.ApiError as err:
        log.info("rango no disponible: %s", err)
        return {}
    badge = int(data.get("badge") or 0)
    tier = int(data.get("rank") or 0)
    subrank = int(data.get("subrank") or 0)
    catalog = {int(r["tier"]): r for r in _rank_catalog()}
    entry = catalog.get(tier) or catalog.get(0) or {}
    tier_name = str(entry.get("name") or "")
    if badge <= 0 or tier <= 0:
        name = f"{tier_name or 'Obscurus'}"
    else:
        name = f"{tier_name} {ROMAN[subrank] if 0 < subrank < len(ROMAN) else subrank}".strip()
    last = data.get("last_match") if isinstance(data.get("last_match"), dict) else {}
    delta = last.get("player_rank_desired_progress_change")
    progress = {"current": 0, "max": 0, "ratio": 0.0, "text": ""}
    interval = int(last.get("rank_interval") or 0)
    final_flat = last.get("player_rank_final_flat_progress")
    if badge > 0 and isinstance(final_flat, (int, float)):
        xp = _sub_rank_xp(_rank_seasons(), interval)
        step = xp[min(max(subrank - 1, 0), len(xp) - 1)] or 1000
        current = int(final_flat) % step
        progress = {
            "current": current,
            "max": step,
            "ratio": round(min(1.0, current / step), 4),
            "text": f"{current:,} / {step:,}".replace(",", "." if current_language() == "es" else ","),
        }
    images = entry.get("images") or {}
    image_url = ""
    if subrank > 0:
        image_url = images.get(f"large_subrank{subrank}_webp") or images.get(f"large_subrank{subrank}") or ""
    image_url = image_url or images.get("large_webp") or images.get("large") or ""
    image_path = _download_asset(f"rank-{badge}.img", image_url, 8) if image_url else ""
    payload = {
        "badge": badge,
        "tier": tier,
        "subrank": subrank,
        "name": name,
        "tierName": tier_name or "Obscurus",
        "color": str(entry.get("color") or "#888888"),
        "image": _asset_uri(image_path, image_url),
        "hasRank": badge > 0,
        "progress": progress,
        "lastDelta": int(delta) if isinstance(delta, (int, float)) else None,
        "lastMatchId": int(last.get("match_id") or 0),
        "calibrationGames": int(last.get("player_rank_initial_calibration_games") or 0),
        "demotionGames": int(last.get("player_rank_initial_demotion_protection_games") or 0),
    }
    cache.put(key, payload)
    return payload


def search_player(query: str) -> list[dict]:
    """Busca un jugador para el asistente inicial: nombre de Steam o ID/URL directa."""
    text = str(query or "").strip()
    if not text:
        return []
    fetch = dt.default_fetch()
    out: list[dict] = []
    direct: int | None = None
    try:
        direct = int(dt.resolve_player_account_id(text))
    except Exception:  # noqa: BLE001 - no es un ID/URL, se busca por nombre
        direct = None
    if direct is None:
        try:
            for item in dt.search_steam_profiles(text, fetch, limit=8):
                out.append({
                    "accountId": int(item["account_id"]),
                    "name": item.get("name") or "",
                    "avatar": item.get("avatar") or "",
                    "direct": False,
                })
        except dt.ApiError as err:
            log.info("busqueda de jugador fallida: %s", err)
    if direct is not None and direct > 0:
        profile = load_profile(direct)
        entry = {
            "accountId": int(direct),
            "name": profile.get("name") or "",
            "avatar": _asset_uri(profile.get("avatar_path") or "", profile.get("avatar_url") or ""),
            "direct": True,
        }
        out = [entry] + [item for item in out if item["accountId"] != direct]
    return out


def _ensure_profiles(conn, account_ids: list[int], download: bool = True) -> dict[int, dict]:
    """Asegura nombre + avatar de Steam para las cuentas (tabla players + cache)."""
    ids = [int(a) for a in dict.fromkeys(account_ids) if int(a) > 0]
    if not ids:
        return {}
    import time as _time

    stored = database.player_profiles(conn, ids)
    now = int(_time.time())
    missing = [a for a in ids if a not in stored or now - int(stored[a].get("updated_at") or 0) > PROFILE_DB_TTL]
    if missing:
        try:
            fetched = dt.fetch_steam_profile_batch(missing, dt.default_fetch())
        except dt.ApiError as err:
            log.info("perfiles de Steam no disponibles: %s", err)
            fetched = []
        fresh: dict[int, dict] = {}
        for profile in fetched:
            account_id = profile.get("account_id")
            if not isinstance(account_id, int) or account_id <= 0:
                continue
            avatar = str(profile.get("avatarfull") or profile.get("avatarmedium") or profile.get("avatar") or "")
            if dt._validate_steam_avatar_url(avatar) is None:
                avatar = ""
            fresh[account_id] = {"name": str(profile.get("personaname") or "")[:64], "avatar_url": avatar}
        if fresh:
            database.save_player_profiles(conn, fresh)
            stored = database.player_profiles(conn, ids)
    if download:
        jobs = []
        for account_id in ids:
            url = str((stored.get(account_id) or {}).get("avatar_url") or "")
            if url:
                jobs.append((_download_avatar, account_id, url))
        _parallel(jobs)
    return stored


def load_match_players(db_path: str, match_ids: list[int], me: int | None = None) -> dict[int, list[dict]]:
    """Plantillas (12 jugadores con avatar y heroe) de las partidas pedidas.

    Usa la base local; descarga de la API solo lo que falta y guarda el resultado.
    Devuelve {match_id: [fichas]}. Nunca lanza: en fallo devuelve lo que haya.
    """
    ids = [int(m) for m in match_ids or [] if int(m) > 0]
    if not ids:
        return {}
    conn = database.connect(db_path)
    try:
        missing = database.matches_without_players(conn, ids)
        if missing:
            try:
                matches = dt.fetch_match_rosters(missing, dt.default_fetch())
            except dt.ApiError as err:
                log.info("plantillas no disponibles: %s", err)
                matches = []
            for match in matches:
                match_id = match.get("match_id")
                if match_id is None:
                    continue
                players = [p for p in (match.get("players") or []) if isinstance(p, dict)]
                database.save_match_players(conn, int(match_id), players)
        raw = database.match_players_rows(conn, ids)
        accounts = [p["account_id"] for rows in raw.values() for p in rows]
        profiles = _ensure_profiles(conn, accounts, download=True)
        heroes = database.heroes_map(conn)
        return {
            match_id: decorate_roster(rows, profiles, heroes, me)
            for match_id, rows in raw.items()
            if rows
        }
    except Exception as err:  # noqa: BLE001 - la UI sigue sin plantillas
        if "interpreter shutdown" not in str(err):
            log.warning("no se pudieron cargar jugadores: %s", err)
        return {}
    finally:
        conn.close()


def build_detail_payload(
    row: dict,
    detail: dict,
    meta_match: dict,
    catalog: dict,
    names: dict | None = None,
    profiles: dict[int, dict] | None = None,
) -> dict:
    """Combina la fila local, /matches/metadata (detalle + timeline) y el catalogo."""
    names = names or {}
    profiles = profiles or {}
    account_id = int(row["account_id"])
    players = detail.get("players") if isinstance(detail.get("players"), list) else []
    player = _player_entry(players, account_id, row.get("hero_id"))
    final = player.get("final_stats") if isinstance(player.get("final_stats"), dict) else {}
    name = row.get("hero_name") or "?"
    visual = hero_visual(name)
    ts = row.get("start_time")
    when = datetime.fromtimestamp(ts) if ts else None
    won = row.get("won")
    kills, deaths, assists = row.get("kills") or 0, row.get("deaths") or 0, row.get("assists") or 0
    duration_s = row.get("duration_s") or detail.get("duration_s") or 0
    spm = analytics.row_souls_per_min(row)

    timeline = _timeline(player)
    damage = []
    for field, label_es, label_en in _DAMAGE_FIELDS:
        value = final.get(field)
        damage.append({"label": tr(label_es, label_en), "value": float(value or 0), "text": _compact(value)})
    peak = max((d["value"] for d in damage), default=0) or 1
    for d in damage:
        d["ratio"] = round(d["value"] / peak, 4)

    extras = [{"label": tr(label_es, label_en), "text": _compact(final.get(field))} for field, label_es, label_en in _EXTRA_FIELDS]
    extras.append({"label": tr("Últimos golpes / negados", "Last hits / denies"), "text": f"{int(row.get('last_hits') or 0)} / {int(row.get('denies') or 0)}"})
    extras.append({"label": tr("Nivel", "Level"), "text": str(int(row.get("hero_level") or player.get("player_level") or 0))})

    team_players: dict[int, list[dict]] = {0: [], 1: []}
    team_kills = {0: 0, 1: 0}
    winning_raw = detail.get("winning_team")
    winning_no = _team_no(winning_raw) if winning_raw is not None else None
    for p in players:
        if not isinstance(p, dict):
            continue
        hero_id = p.get("hero_id")
        teams_name = names.get(hero_id) or (row.get("hero_name") if hero_id == row.get("hero_id") else None) or f"Hero {hero_id}"
        pv = hero_visual(teams_name)
        side = _team_no(p.get("team"))
        acc = p.get("account_id") if isinstance(p.get("account_id"), int) else 0
        profile = profiles.get(acc) or {}
        kills, deaths, assists = int(p.get("kills") or 0), int(p.get("deaths") or 0), int(p.get("assists") or 0)
        team_kills[side] += kills
        team_players[side].append({
            "accountId": int(acc),
            "playerName": player_name(profile, acc),
            "avatar": _asset_uri(str(profile.get("avatar_path") or ""), str(profile.get("avatar_url") or "")),
            "heroName": teams_name,
            "heroKey": pv["key"],
            "accent": pv["accent"],
            "art": pv["art"],
            "icon": pv["icon"],
            "kills": kills,
            "deaths": deaths,
            "assists": assists,
            "kdaText": f"{kills} / {deaths} / {assists}",
            "netWorth": int(p.get("net_worth") or 0),
            "soulsText": _compact(p.get("net_worth")),
            "isPlayer": acc == account_id,
            "won": (side == winning_no) if winning_no is not None else None,
        })
    for side in team_players:
        team_players[side].sort(key=lambda x: -x["netWorth"])
    teams_out = [
        {
            "num": side,
            "key": team_key(side),
            "title": team_title(side),
            "color": team_color(side),
            "kills": team_kills[side],
            "won": (side == winning_no) if winning_no is not None else None,
            "players": team_players[side],
        }
        for side in (0, 1)
    ]

    rating = insights.match_rating(row)
    return {
        "matchId": int(row["match_id"]),
        "rating": rating,
        "ratingScore": rating["score"],
        "ratingGrade": rating["grade"],
        "ratingLabel": rating["label"],
        "ratingBreakdown": rating["breakdown"],
        "heroId": int(row.get("hero_id")) if row.get("hero_id") is not None else -1,
        "heroName": name,
        "heroKey": visual["key"],
        "accent": visual["accent"],
        "art": visual["art"],
        "icon": visual["icon"],
        "gloat": visual["gloat"],
        "critical": visual["critical"],
        "dateText": when.strftime("%d/%m/%Y · %H:%M") if when else "—",
        "durationText": dt.fmt_dur(duration_s),
        "durationS": int(duration_s),
        "modeLabel": queue_label(row.get("game_mode"), row.get("match_mode")),
        "won": bool(won),
        "resultText": tr("Victoria", "Win") if won else (tr("Derrota", "Loss") if won is not None else tr("Sin resultado", "No result")),
        "kills": int(kills),
        "deaths": int(deaths),
        "assists": int(assists),
        "kdaText": dt.fmt(((kills) + (assists)) / max(deaths, 1), ".2f"),
        "netWorthText": _thousands(row.get("net_worth")),
        "soulsMinText": "—" if spm is None else f"{spm:,.0f}".replace(",", "."),
        "timeline": timeline,
        "timelineMaxSouls": max((p["souls"] for p in timeline), default=0),
        "timelineMaxTime": max((p["t"] for p in timeline), default=0),
        "hasTimeline": len(timeline) > 1,
        "damage": damage,
        "extras": extras,
        "build": _build_items(meta_match, account_id, catalog),
        "teams": teams_out,
        "amber": team_players[0],
        "sapphire": team_players[1],
        "amberKills": team_kills[0],
        "sapphireKills": team_kills[1],
        "teamTitles": [team_title(0), team_title(1)],
        "winningTeam": team_title(winning_no) if winning_no is not None else "",
        "winningTeamKey": team_key(winning_no) if winning_no is not None else "",
        "hasTeams": bool(players),
    }


def load_detail(db_path: str, account_id: int, match_id: int) -> dict:
    """Detalle de una partida: cache -> API (detalle con timeline + items)."""
    key = f"match-{int(match_id)}-{current_language()}-v3"
    cached = cache.get(key, DETAIL_TTL)
    if isinstance(cached, dict) and cached.get("matchId") == int(match_id):
        _store_detail_items(db_path, account_id, match_id, cached)
        return cached
    conn = database.connect(db_path)
    try:
        row = database.match_row(conn, account_id, match_id)
        names = dt.hero_names(conn)
    finally:
        conn.close()
    if row is None:
        raise ValueError("La partida no está en la base local.")
    fetch = dt.default_fetch()
    details = dt.fetch_match_details([int(match_id)], fetch, include_player_stats=True)
    if not details or not isinstance(details[0], dict):
        raise dt.ApiError("la API no devolvió el detalle de la partida")
    detail_match = details[0]
    meta_match: dict = {}
    catalog: dict = {}
    try:
        meta = dt.fetch_match_metadata(account_id, [int(match_id)], fetch)
        meta_match = meta[0] if meta and isinstance(meta[0], dict) else {}
        catalog = load_item_catalog()
    except dt.ApiError as err:
        log.warning("detalle sin objetos: %s", err)
    # perfiles (nombre + avatar) de los 12 jugadores de la partida
    detail_players = [p for p in (detail_match.get("players") or []) if isinstance(p, dict)]
    accounts = [p["account_id"] for p in detail_players if isinstance(p.get("account_id"), int)]
    profiles: dict[int, dict] = {}
    conn = database.connect(db_path)
    try:
        if accounts:
            stored = _ensure_profiles(conn, accounts, download=True)
            for acc in accounts:
                item = stored.get(acc) or {}
                avatar_path = str(_download_avatar(acc, item.get("avatar_url") or "") or "")
                profiles[acc] = {
                    "name": item.get("name") or "",
                    "avatar_url": item.get("avatar_url") or "",
                    "avatar_path": avatar_path,
                }
        else:
            names = names or dt.hero_names(conn)
    finally:
        conn.close()
    payload = build_detail_payload(row, detail_match, meta_match, catalog, names, profiles)
    cache.put(key, payload)
    _store_detail_items(db_path, account_id, match_id, payload)
    return payload


def _store_detail_items(db_path: str, account_id: int, match_id: int, payload: dict) -> None:
    """Guarda los objetos del build en match_items para las estadisticas por objeto."""
    build = payload.get("build") if isinstance(payload, dict) else None
    slots = build.get("slots") if isinstance(build, dict) else None
    if not isinstance(slots, list) or not slots:
        return
    items = []
    for slot in slots:
        if not isinstance(slot, dict):
            continue
        for item in slot.get("items") or []:
            if isinstance(item, dict):
                items.append({**item, "slot": slot.get("key") or ""})
    if not items:
        return
    try:
        conn = database.connect(db_path)
        try:
            database.save_match_items(conn, int(account_id), int(match_id), payload.get("won"), items)
        finally:
            conn.close()
    except Exception as err:  # noqa: BLE001 - las estadisticas no bloquean el detalle
        log.info("no se guardaron los objetos de la partida %s: %s", match_id, err)
