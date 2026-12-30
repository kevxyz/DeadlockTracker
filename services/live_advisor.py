"""Asesor de objetos para la partida en curso (solo datos publicos).

Usa las estadisticas historicas de deadlock-api.com:
- ``/v1/analytics/item-stats`` da winrate y momento de compra por objeto.
- Con ``enemy_hero_ids`` devuelve que objetos rinden mejor contra ese equipo.
- ``/v1/assets/items`` da nombre, coste, ranura y nivel de cada objeto.

Los datos son asociaciones historicas de los ultimos 7 dias; no garantizan
resultados ni sustituyen al criterio del jugador.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import deadlock_tracker as dt
from services import gallery
from services.i18n import tr
from services.paths import cache_dir

log = logging.getLogger("deadlock.advisor")

STATS_WINDOW_DAYS = 7
MIN_GENERAL_MATCHES = 100
MIN_BUILD_MATCHES = 150
MIN_COUNTER_MATCHES = 100
COUNTER_MIN_GAIN = 0.01  # 1 punto porcentual
BUILD_PER_SLOT = 2
MAX_BUILD = 6
MAX_COUNTERS = 5
CATALOG_TTL_S = 7 * 86400
STATS_TTL_S = 3600
SLOT_ORDER = ("weapon", "vitality", "spirit")
STATS_PATH = "/v1/analytics/item-stats"
CATALOG_PATH = "/v1/assets/items"
CATALOG_FILE = "overlay_items.json"

_ADVICE_CACHE: dict[tuple, tuple[float, dict]] = {}


def clear_cache() -> None:
    """Olvida las recomendaciones en memoria (los tests y 'Actualizar' lo usan)."""
    _ADVICE_CACHE.clear()


def _catalog_file():
    return cache_dir() / CATALOG_FILE


def _read_catalog_file() -> tuple[float, list[dict]]:
    try:
        data = json.loads(_catalog_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0.0, []
    if not isinstance(data, dict):
        return 0.0, []
    items = data.get("items")
    if not isinstance(items, list):
        return 0.0, []
    try:
        fetched_at = float(data.get("fetched_at") or 0.0)
    except (TypeError, ValueError):
        fetched_at = 0.0
    clean: list[dict] = []
    for entry in items:
        if not isinstance(entry, dict):
            continue
        try:
            item_id = int(entry.get("id"))
            cost = int(entry.get("cost"))
            tier = int(entry.get("tier") or 0)
        except (TypeError, ValueError):
            continue
        name = str(entry.get("name") or "").strip()
        slot = str(entry.get("slot") or "").strip().lower()
        if item_id <= 0 or cost <= 0 or not name or slot not in SLOT_ORDER:
            continue
        clean.append({"id": item_id, "name": name, "cost": cost, "tier": tier, "slot": slot})
    return fetched_at, clean


def _parse_catalog(raw: Any) -> list[dict]:
    items: list[dict] = []
    if not isinstance(raw, list):
        return items
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        if entry.get("type") != "upgrade":
            continue
        if entry.get("disabled"):
            continue
        if entry.get("shopable") is False:
            continue
        slot = str(entry.get("item_slot_type") or "").strip().lower()
        if slot not in SLOT_ORDER:
            continue
        name = str(entry.get("name") or "").strip()
        if not name or name.startswith("upgrade_"):
            continue
        try:
            item_id = int(entry.get("id"))
            cost = int(entry.get("cost") or 0)
            tier = int(entry.get("item_tier") or 0)
        except (TypeError, ValueError):
            continue
        if item_id <= 0 or cost <= 0:
            continue
        items.append({"id": item_id, "name": name, "cost": cost, "tier": tier, "slot": slot})
    items.sort(key=lambda i: i["name"].casefold())
    return items


def load_catalog(fetch: Any = None, now: float | None = None, force: bool = False) -> dict[int, dict]:
    """Catalogo de objetos comprables (cache local 7 dias; si falla usa el viejo)."""
    stamp = time.time() if now is None else float(now)
    old_stamp, old_items = _read_catalog_file()
    if not force and old_items and stamp - old_stamp < CATALOG_TTL_S:
        return {int(item["id"]): item for item in old_items}
    try:
        if fetch is None:
            raw = dt.http_get_json(
                CATALOG_PATH,
                {"only_shopable_items": "true", "language": "english"},
                retries=2,
                timeout=30,
            )
        else:
            raw = fetch(CATALOG_PATH, {"only_shopable_items": "true", "language": "english"})
        items = _parse_catalog(raw)
    except Exception as err:  # noqa: BLE001 - sin red quedan las recomendaciones vacias
        log.info("catalogo de objetos no disponible: %s", err)
        items = []
    if not items:
        return {int(item["id"]): item for item in old_items}
    try:
        path = _catalog_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"fetched_at": stamp, "items": items}, ensure_ascii=False),
            encoding="utf-8",
        )
    except OSError as err:
        log.info("no se pudo guardar el catalogo de objetos: %s", err)
    return {int(item["id"]): item for item in items}


def aggregate_stats(rows: Any, catalog: dict[int, dict] | None = None) -> dict[int, dict]:
    """Suma los buckets de item-stats por objeto: victorias, partidas y compra media."""
    out: dict[int, dict] = {}
    if not isinstance(rows, list):
        return out
    for row in rows:
        if not isinstance(row, dict):
            continue
        try:
            item_id = int(row.get("item_id"))
            matches = int(row.get("matches") or 0)
            wins = int(row.get("wins") or 0)
        except (TypeError, ValueError):
            continue
        if item_id <= 0 or matches <= 0:
            continue
        if catalog is not None and item_id not in catalog:
            continue
        wins = max(0, min(wins, matches))
        slot = out.setdefault(item_id, {"wins": 0, "matches": 0, "buy_weighted": 0.0})
        slot["wins"] += wins
        slot["matches"] += matches
        try:
            buy = float(row.get("avg_buy_time_s") or 0.0)
        except (TypeError, ValueError):
            buy = 0.0
        slot["buy_weighted"] += buy * matches
    for slot in out.values():
        slot["wr"] = slot["wins"] / slot["matches"] if slot["matches"] else 0.0
        slot["buy_time_s"] = slot["buy_weighted"] / slot["matches"] if slot["matches"] else 0.0
    return out


def _pool_baseline(stats: dict[int, dict]) -> float:
    wins = sum(int(st.get("wins") or 0) for st in stats.values())
    matches = sum(int(st.get("matches") or 0) for st in stats.values())
    return wins / matches if matches else 0.0


def _fmt_cost(cost: Any) -> str:
    return f"{int(cost):,}".replace(",", ".")


def _fmt_buy(seconds: Any) -> str:
    try:
        value = int(round(float(seconds or 0)))
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    minutes, secs = divmod(value, 60)
    return f"{minutes}:{secs:02d}"


def _base_row(item: dict, stats: dict) -> dict:
    wr = float(stats.get("wr") or 0.0)
    return {
        "itemId": int(item["id"]),
        "name": item["name"],
        "icon": gallery.item_icon(item["id"]),
        "cost": int(item["cost"]),
        "costText": _fmt_cost(item["cost"]),
        "slot": item["slot"],
        "tier": int(item["tier"]),
        "winRate": round(wr * 100.0, 1),
        "winRateText": f"{wr * 100.0:.1f}%",
        "matches": int(stats.get("matches") or 0),
        "buyTimeText": _fmt_buy(stats.get("buy_time_s")),
    }


def _pick_build(
    general: dict[int, dict],
    catalog: dict[int, dict],
    baseline: float,
    min_matches: int = MIN_BUILD_MATCHES,
) -> list[dict]:
    eligible = {
        iid: st
        for iid, st in general.items()
        if iid in catalog and st["matches"] >= min_matches
    }
    if not eligible:
        return []
    # suavizado bayesiano: la muestra chica no supera a la grande por suerte
    weight = 200.0
    for st in eligible.values():
        st["adj"] = (st["wins"] + weight * baseline) / (st["matches"] + weight)

    def ranked(ids: list[int]) -> list[int]:
        return sorted(
            ids,
            key=lambda iid: (-eligible[iid]["adj"], -eligible[iid]["matches"], catalog[iid]["name"].casefold()),
        )

    # una compra temprana (nivel 1-2) y una tardia (nivel 3-4) por ranura
    chosen: list[int] = []
    for slot in SLOT_ORDER:
        in_slot = [iid for iid in eligible if catalog[iid]["slot"] == slot]
        early = ranked([iid for iid in in_slot if int(catalog[iid]["tier"]) <= 2])
        late = ranked([iid for iid in in_slot if int(catalog[iid]["tier"]) >= 3])
        picks: list[int] = []
        if early:
            picks.append(early[0])
        if late:
            picks.append(late[0])
        # si falta una fase, completa con el mejor objeto libre de la ranura
        for iid in ranked(in_slot):
            if len(picks) >= BUILD_PER_SLOT:
                break
            if iid not in picks:
                picks.append(iid)
        chosen.extend(picks[:BUILD_PER_SLOT])
    chosen = chosen[:MAX_BUILD]
    chosen.sort(key=lambda iid: (eligible[iid]["buy_time_s"], catalog[iid]["cost"], catalog[iid]["name"]))
    return [_base_row(catalog[iid], eligible[iid]) for iid in chosen]


def _pick_counters(
    enemy: dict[int, dict],
    general: dict[int, dict],
    catalog: dict[int, dict],
) -> list[dict]:
    enemy_base = _pool_baseline(enemy)
    scored: list[tuple[float, float, int, dict, dict]] = []
    for iid, est in enemy.items():
        if iid not in catalog:
            continue
        gst = general.get(iid)
        if gst is None:
            continue
        if est["matches"] < MIN_COUNTER_MATCHES or gst["matches"] < MIN_COUNTER_MATCHES:
            continue
        gain = float(est["wr"]) - float(gst["wr"])
        if gain < COUNTER_MIN_GAIN:
            continue
        if float(est["wr"]) <= enemy_base:
            continue
        score = gain * (est["matches"] / (est["matches"] + 300.0))
        scored.append((score, gain, iid, est, gst))
    scored.sort(key=lambda row: (-row[0], -row[1], catalog[row[2]]["name"].casefold()))
    out: list[dict] = []
    for _score, gain, iid, est, gst in scored[:MAX_COUNTERS]:
        row = _base_row(catalog[iid], est)
        row["gain"] = round(gain * 100.0, 1)
        row["gainText"] = f"+{gain * 100.0:.1f} pts"
        row["generalWinRate"] = round(float(gst["wr"]) * 100.0, 1)
        row["generalWinRateText"] = f"{float(gst['wr']) * 100.0:.1f}%"
        row["reason"] = tr(
            "Rinde mejor contra este equipo",
            "Performs better against this team",
        )
        out.append(row)
    return out


def _fetch_stats(path: str, params: dict, fetch: Any) -> list:
    if fetch is None:
        data = dt.http_get_json(path, params, retries=2, timeout=30)
    else:
        data = fetch(path, params)
    return data if isinstance(data, list) else []


def recommend(
    hero_id: int,
    enemy_ids: Any = (),
    fetch: Any = None,
    now: float | None = None,
    force: bool = False,
) -> dict:
    """Recomendaciones para un heroe contra un equipo enemigo concreto.

    Devuelve {"core": [...], "counters": [...], "heroId", "enemyIds", ...}.
    Si la API falla, devuelve listas vacias y el texto en "error".
    """
    stamp = time.time() if now is None else float(now)
    try:
        hero = int(hero_id or 0)
    except (TypeError, ValueError):
        hero = 0
    enemies: list[int] = []
    for raw in enemy_ids or ():
        try:
            value = int(raw)
        except (TypeError, ValueError):
            continue
        if value > 0 and value != hero and value not in enemies:
            enemies.append(value)
    enemies.sort()
    base_result = {"heroId": hero, "enemyIds": list(enemies), "core": [], "counters": []}
    if hero <= 0:
        return {**base_result, "error": tr("Sin héroe detectado.", "No hero detected.")}

    key = (hero, tuple(enemies))
    cached = _ADVICE_CACHE.get(key)
    if not force and cached and stamp - cached[0] < STATS_TTL_S:
        return cached[1]

    catalog = load_catalog(fetch=fetch, now=stamp)
    if not catalog:
        return {**base_result, "error": tr(
            "No se pudo cargar el catálogo de objetos.", "Could not load the item catalog."
        )}

    cutoff = int(stamp) - STATS_WINDOW_DAYS * 86400
    params = {
        "hero_id": hero,
        "min_matches": 20,
        "bucket": "net_worth_by_5000",
        "min_unix_timestamp": cutoff,
    }
    try:
        general_rows = _fetch_stats(STATS_PATH, params, fetch)
    except Exception as err:  # noqa: BLE001 - la UI muestra que no hay datos
        log.info("estadisticas generales no disponibles: %s", err)
        return {**base_result, "error": tr(
            "No se pudieron cargar las estadísticas ahora mismo.",
            "Could not load stats right now.",
        )}
    general = aggregate_stats(general_rows, catalog)
    if not general:
        return {**base_result, "error": tr(
            "Todavía no hay estadísticas para este héroe.",
            "No stats for this hero yet.",
        )}

    enemy_stats: dict[int, dict] = {}
    if enemies:
        try:
            enemy_rows = _fetch_stats(
                STATS_PATH, {**params, "enemy_hero_ids": ",".join(str(e) for e in enemies)}, fetch
            )
            enemy_stats = aggregate_stats(enemy_rows, catalog)
        except Exception as err:  # noqa: BLE001 - queda la build general sin contras
            log.info("estadisticas contra el equipo no disponibles: %s", err)

    baseline = _pool_baseline(general)
    core = _pick_build(general, catalog, baseline)
    if not core:
        core = _pick_build(general, catalog, baseline, min_matches=50)
    counters = _pick_counters(enemy_stats, general, catalog)
    result = {
        "heroId": hero,
        "enemyIds": list(enemies),
        "core": core,
        "counters": counters,
        "windowDays": STATS_WINDOW_DAYS,
        "generalBaseline": round(baseline * 100.0, 1),
        "updatedAt": int(stamp),
    }
    _ADVICE_CACHE[key] = (stamp, result)
    return result
