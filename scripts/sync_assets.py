"""Descarga los assets oficiales de Deadlock desde api.deadlock-api.com/v1/assets/.

    python scripts/sync_assets.py                 # descarga todo lo que usa la app
    python scripts/sync_assets.py --force         # vuelve a bajar lo que ya existe
    python scripts/sync_assets.py --only sounds   # solo una categoria
    python scripts/sync_assets.py --report        # solo muestra el reporte

Guarda todo en `assets/api/`, `assets/sounds/` y las fuentes en `assets/fonts/`.
Usa cache local (JSON de la API y archivos ya descargados) y escribe un reporte con
encontrados, descargados, usados y fallidos en `assets/api/report.json`.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from services.assets_api import (  # noqa: E402
    ASSET_URL_HOSTS,
    WIKI_URL_HOSTS,
    api_url,
    hero_slug,
    trusted_asset_url,
)

API_DIR = ROOT / "assets" / "api"
SOUND_DIR = ROOT / "assets" / "sounds"
FONT_DIR = ROOT / "assets" / "fonts"
REPORT_PATH = API_DIR / "report.json"
CACHE_TTL = 24 * 3600


def cache_dir() -> Path:
    try:
        from services.paths import cache_dir as app_cache_dir
        base = app_cache_dir() / "assets-api"
    except Exception:  # noqa: BLE001
        import os
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "DeadlockTracker" / "cache" / "assets-api"
    base.mkdir(parents=True, exist_ok=True)
    return base


def api_json(name: str, route: str, params: dict | None = None, force: bool = False) -> object:
    """JSON de la API con cache en disco (24 h)."""
    path = cache_dir() / f"{name}.json"
    if path.is_file() and not force and time.time() - path.stat().st_mtime < CACHE_TTL:
        return json.loads(path.read_text(encoding="utf-8"))
    url = api_url(route)
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url, headers={"Accept": "application/json", "User-Agent": "deadlock-tracker/2.0"}
    )
    with urllib.request.urlopen(request, timeout=45) as response:
        data = json.load(response)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def fetch_bytes(url: str, timeout: int = 45) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "deadlock-tracker/2.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def safe_name(url: str, default_ext: str = ".bin") -> str:
    name = Path(urllib.parse.urlparse(url).path).name
    if not name:
        name = "file" + default_ext
    return name


def wiki_logo(name: str) -> str:
    return f"https://cdn.deadlock.wiki/{name}"


# Sonidos curados para la interfaz (claves -> archivo dentro de /v1/assets/sounds).
SOUND_KEYS: dict[str, str] = {
    "hover": "ui/ui_menu_hover",
    "hover_card": "ui/ui_herocard_hover",
    "click": "ui/ui_menu_activate",
    "click_press": "ui/ui_title_press",
    "back": "ui/ui_menu_back_minor",
    "page": "ui/ui_shop_panel_page_01",
    "swoop": "ui/ui_menu_open_swoop_01",
    "swoop_theme": "ui/ui_menu_open_swoop_02",
    "whoosh": "ui/ui_ranked_whoosh_generic_01",
    "loading": "ui/ui_title_motion",
    "spin": "ui/ui_item_draft_spin_01",
    "victory": "music/music_stinger_game_over_win",
    "defeat": "music/music_stinger_game_over_lose",
    "hero_select": "ui/hero_select",
    "hero_select_play": "ui/hero_select_play",
    "hero_enter": "ui/ui_heroselection_enter",
    "rank_up": "ui/ui_ranked_rankup_01",
    "rank_down": "ui/ui_ranked_rank_down_poof_01",
    "notify": "ui/ui_achievement_toast_seasonal",
    "match_start": "ui/match_start_01",
    "match_end": "ui/match_end_01",
}

FONT_FILES = (
    "radiance-regular.otf",
    "radiance-semibold.otf",
    "radiance-bold.otf",
    "radiance-regularitalic.otf",
    "radiance-semibolditalic.otf",
    "radiance-bolditalic.otf",
    "radiancem-regular.otf",
    "radiancem-semibold.otf",
    "radiancem-bold.otf",
)

PATRON_ART = {
    "hidden_king": "https://assets-bucket.deadlock-api.com/assets-api-res/images/npcs/patron_hiddenking.webp",
    "archmother": "https://assets-bucket.deadlock-api.com/assets-api-res/images/npcs/patron_archmother.webp",
}

PATRON_LOGOS = {
    "hidden_king_name.png": wiki_logo("Hidden_King_name.png"),
    "archmother_name.png": wiki_logo("Archmother_name.png"),
}


def sound_leaves(node, prefix: str = ""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from sound_leaves(value, f"{prefix}/{key}" if prefix else str(key))
    elif isinstance(node, str):
        yield prefix, node


def plan_heroes(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    data = api_json("heroes", "heroes", {"only_active": "false"}, force=force)
    tasks: list[tuple[str, Path]] = []
    index = []
    hero_dir = API_DIR / "heroes"
    for hero in data if isinstance(data, list) else []:
        if not isinstance(hero, dict):
            continue
        slug = hero_slug(hero)
        images = hero.get("images") if isinstance(hero.get("images"), dict) else {}
        files = {}
        mapping = {
            "card": "icon_hero_card_webp",
            "small": "icon_image_small_webp",
            "minimap": "minimap_image_webp",
            "top": "top_bar_vertical_image_webp",
            "critical": "hero_card_critical_webp",
            "gloat": "hero_card_gloat_webp",
            "background": "background_image_webp",
        }
        for local_key, api_key in mapping.items():
            url = trusted_asset_url(images.get(api_key))
            if not url:
                continue
            ext = Path(urllib.parse.urlparse(url).path).suffix or ".webp"
            target = hero_dir / f"{slug}_{local_key}{ext}"
            tasks.append((url, target))
            files[local_key] = str(target.relative_to(ROOT)).replace("\\", "/")
        name_url = trusted_asset_url(images.get("name_image"))
        if name_url:
            target = hero_dir / f"{slug}_name{Path(urllib.parse.urlparse(name_url).path).suffix or '.png'}"
            tasks.append((name_url, target))
            files["name"] = str(target.relative_to(ROOT)).replace("\\", "/")
        index.append({
            "id": hero.get("id"),
            "name": hero.get("name"),
            "class_name": hero.get("class_name"),
            "slug": slug,
            "color": (hero.get("colors") or {}).get("style_hex") if isinstance(hero.get("colors"), dict) else None,
            "files": files,
        })
    return len(data) if isinstance(data, list) else 0, tasks, {"heroes": index}


def plan_items(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    data = api_json("items", "items", {"language": "english"}, force=force)
    tasks: list[tuple[str, Path]] = []
    index = {}
    item_dir = API_DIR / "items"
    for item in data if isinstance(data, list) else []:
        if not isinstance(item, dict) or item.get("id") is None:
            continue
        url = trusted_asset_url(item.get("image_webp")) or trusted_asset_url(item.get("image"))
        if not url:
            continue
        ext = Path(urllib.parse.urlparse(url).path).suffix or ".webp"
        target = item_dir / f"{item['id']}{ext}"
        tasks.append((url, target))
        index[str(item["id"])] = {
            "name": item.get("name"),
            "type": item.get("type"),
            "class_name": item.get("class_name"),
            "file": str(target.relative_to(ROOT)).replace("\\", "/"),
        }
    return len(data) if isinstance(data, list) else 0, tasks, {"items": index}


def plan_ranks(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    data = api_json("ranks", "ranks", force=force)
    tasks: list[tuple[str, Path]] = []
    index = []
    rank_dir = API_DIR / "ranks"
    for rank in data if isinstance(data, list) else []:
        if not isinstance(rank, dict):
            continue
        tier = int(rank.get("tier") or 0)
        images = rank.get("images") if isinstance(rank.get("images"), dict) else {}
        files = {}
        for size, key in (("large", "large_webp"), ("small", "small_webp")):
            url = trusted_asset_url(images.get(key))
            if not url:
                continue
            target = rank_dir / f"rank{tier:02d}_{size}.webp"
            tasks.append((url, target))
            files[size] = str(target.relative_to(ROOT)).replace("\\", "/")
        index.append({"tier": tier, "name": rank.get("name"), "color": rank.get("color"), "files": files})
    return len(data) if isinstance(data, list) else 0, tasks, {"ranks": index}


def plan_assets(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    tasks: list[tuple[str, Path]] = []
    for name, url in PATRON_ART.items():
        if trusted_asset_url(url):
            tasks.append((url, API_DIR / "patrons" / f"{name}.webp"))
    for name, url in PATRON_LOGOS.items():
        if trusted_asset_url(url, WIKI_URL_HOSTS):
            tasks.append((url, API_DIR / "patrons" / name))
    gm = api_json("map", "map", force=force)
    if isinstance(gm, dict):
        for key, url in (gm.get("images") or {}).items():
            if isinstance(url, str) and trusted_asset_url(url):
                tasks.append((url, API_DIR / "map" / safe_name(url)))
    json.dump({"patrons": list(PATRON_ART), "logos": list(PATRON_LOGOS)}, open(API_DIR / "patrons.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return len(tasks), tasks, {}


def plan_fonts(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    data = api_json("fonts", "fonts", force=force)
    tasks: list[tuple[str, Path]] = []
    for name in FONT_FILES:
        url = data.get(name) if isinstance(data, dict) else None
        if trusted_asset_url(url):
            tasks.append((url, FONT_DIR / name))
    return len(FONT_FILES), tasks, {}


def plan_sounds(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    data = api_json("sounds", "sounds", force=force)
    leaves = {}
    for path, url in sound_leaves(data):
        leaves[path] = url
    tasks: list[tuple[str, Path]] = []
    index: dict[str, dict] = {}
    for key, needle in SOUND_KEYS.items():
        url = None
        for path, candidate in leaves.items():
            if path == needle or path.endswith("/" + needle):
                url = candidate
                break
        if not trusted_asset_url(url):
            index[key] = {"file": None, "error": "no encontrado en sounds"}
            continue
        target = SOUND_DIR / f"{key}.mp3"
        tasks.append((url, target))
        index[key] = {"file": str(target.relative_to(ROOT)).replace("\\", "/"), "source": needle}
    return len(SOUND_KEYS), tasks, {"sounds": index}


def plan_colors(force: bool) -> tuple[int, list[tuple[str, Path]], dict]:
    data = api_json("colors", "colors", force=force)
    API_DIR.mkdir(parents=True, exist_ok=True)
    (API_DIR / "colors.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(data) if isinstance(data, dict) else 0, [], {}


PLANNERS = {
    "heroes": plan_heroes,
    "items": plan_items,
    "ranks": plan_ranks,
    "map": plan_assets,
    "fonts": plan_fonts,
    "sounds": plan_sounds,
    "colors": plan_colors,
}


def download_one(url: str, target: Path, force: bool) -> str:
    if target.is_file() and target.stat().st_size > 0 and not force:
        return "cached"
    target.parent.mkdir(parents=True, exist_ok=True)
    data = fetch_bytes(url)
    if not data:
        raise ValueError("respuesta vacia")
    tmp = target.with_suffix(target.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(target)
    return "downloaded"


def scan_used() -> list[str]:
    """Rutas locales de assets mencionadas en la UI y el codigo."""
    used: set[str] = set()
    pattern = re.compile(r"(?:assets/)?(?:api|sounds)/[A-Za-z0-9_./-]+|[a-z_]+\.mp3")
    roots = [ROOT / "ui", ROOT / "viewmodels", ROOT / "services", ROOT / "data"]
    for base in roots:
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.suffix.lower() not in {".qml", ".py", ".js"}:
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            for match in pattern.findall(text):
                if not match.startswith(("assets/", "api/", "sounds/")):
                    continue
                if not match.startswith("assets/"):
                    match = "assets/" + match
                if (ROOT / match).exists() or (ROOT / match).parent.exists():
                    used.add(match)
    return sorted(used)


def main() -> int:
    parser = argparse.ArgumentParser(description="Descarga los assets oficiales de Deadlock.")
    parser.add_argument("--force", action="store_true", help="ignora la cache y vuelve a descargar")
    parser.add_argument("--only", default="", help="categorias separadas por coma: heroes,items,ranks,map,fonts,sounds,colors")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--report", action="store_true", help="solo muestra el reporte actual")
    args = parser.parse_args()

    if args.report and REPORT_PATH.is_file():
        print(REPORT_PATH.read_text(encoding="utf-8"))
        return 0

    selected = [c.strip() for c in args.only.split(",") if c.strip()] or list(PLANNERS)
    report_path = REPORT_PATH
    report: dict = {"generated": time.strftime("%Y-%m-%d %H:%M:%S"), "categories": {}}
    if report_path.is_file():
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass

    total_dl = total_cached = total_failed = 0
    for category in selected:
        planner = PLANNERS.get(category)
        if planner is None:
            print(f"[{category}] categoria desconocida, se omite")
            continue
        API_DIR.mkdir(parents=True, exist_ok=True)
        try:
            found, tasks, indexes = planner(args.force)
        except Exception as err:  # noqa: BLE001
            print(f"[{category}] ERROR al consultar la API: {err}")
            report["categories"][category] = {
                "found": 0, "downloaded": 0, "cached": 0, "failed": [{"url": "-", "error": str(err)}],
            }
            continue
        for name, payload in indexes.items():
            path = API_DIR / f"{name}_index.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        downloaded = cached = 0
        failed: list[dict] = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(2, args.workers)) as pool:
            futures = {pool.submit(download_one, url, target, args.force): (url, target) for url, target in tasks}
            for future in concurrent.futures.as_completed(futures):
                url, target = futures[future]
                try:
                    state = future.result()
                except Exception as err:  # noqa: BLE001
                    failed.append({"url": url, "target": str(target.relative_to(ROOT)).replace("\\", "/"), "error": str(err)})
                    continue
                if state == "downloaded":
                    downloaded += 1
                else:
                    cached += 1
        if category == "sounds":
            path = API_DIR / "sounds_index.json"
            path.write_text(json.dumps(indexes.get("sounds", {}), ensure_ascii=False, indent=1), encoding="utf-8")
        total_dl += downloaded
        total_cached += cached
        total_failed += len(failed)
        prev = report.get("categories", {}).get(category, {})
        report.setdefault("categories", {})[category] = {
            "found": found,
            "planned": len(tasks),
            "downloaded": downloaded,
            "cached": cached,
            "failed": failed,
        }
        print(f"[{category}] encontrados={found} archivos={len(tasks)} descargados={downloaded} en cache={cached} fallidos={len(failed)}")

    used = scan_used()
    report["used"] = used
    report["totals"] = {"downloaded": total_dl, "cached": total_cached, "failed": total_failed}
    report["generated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"TOTAL descargados={total_dl} en_cache={total_cached} fallidos={total_failed} usados={len(used)}")
    return 0 if total_failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
