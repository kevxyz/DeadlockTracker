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

from data import analytics, database
from data.game import ROMAN, hero_visual, queue_label, team_key, team_title
from data.roster import decorate_roster, player_name, team_color
from services import cache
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
            slots[info["slot"]].append({
                "itemId": item_id,
                "name": info["name"],
                "cost": info["cost"],
                "costText": _thousands(info["cost"]),
                "timeText": _clock(p.get("game_time_s")),
                "time": int(p.get("game_time_s") or 0),
                "icon": "",
                "remoteIcon": info.get("image_url") or "",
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
