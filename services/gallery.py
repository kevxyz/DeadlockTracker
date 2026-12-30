"""Catalogos visuales de heroes e items desde los assets oficiales de la API.

Lee `assets/api/heroes_index.json` y `assets/api/items_index.json` (descargados con
`scripts/sync_assets.py`) y devuelve listas listas para QML con URLs locales `file://`.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path

from services.paths import ASSETS_DIR

log = logging.getLogger("deadlock.gallery")

API_DIR = ASSETS_DIR / "api"
DEFAULT_HERO_ACCENT = "#C9A15A"
_HERO_FILE_KEYS = {
    "card": "card",
    "small": "small",
    "minimap": "minimap",
    "top": "top",
    "critical": "critical",
    "gloat": "gloat",
    "background": "background",
    "name": "nameLogo",
}


def _read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        log.warning("no se pudo leer %s: %s", path, err)
        return None


def _asset_path(rel: object) -> Path | None:
    """Ruta local dentro de assets/ para una ruta relativa del indice de la API."""
    text = str(rel or "").strip()
    if not text:
        return None
    path = (ASSETS_DIR.parent / text.replace("\\", "/")).resolve()
    try:
        if path.is_file() and ASSETS_DIR.resolve() in path.parents:
            return path
    except OSError:
        return None
    return None


def _uri(rel: object) -> str:
    """Convierte una ruta relativa al proyecto ('assets/api/...') en URI local."""
    path = _asset_path(rel)
    return path.as_uri() if path is not None else ""


def _webp_size(path: Path) -> tuple[int, int]:
    """Tamano (ancho, alto) de un WebP leyendo la cabecera; (0, 0) si no se puede."""
    try:
        head = path.read_bytes()[:64]
    except OSError:
        return 0, 0
    if len(head) < 30 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return 0, 0
    chunk = head[12:16]
    if chunk == b"VP8X":
        return int.from_bytes(head[24:27], "little") + 1, int.from_bytes(head[27:30], "little") + 1
    if chunk == b"VP8 ":
        if head[23:26] != b"\x9d\x01\x2a":
            return 0, 0
        return (
            int.from_bytes(head[26:28], "little") & 0x3FFF,
            int.from_bytes(head[28:30], "little") & 0x3FFF,
        )
    if chunk == b"VP8L" and head[20] == 0x2F:
        bits = int.from_bytes(head[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return 0, 0


@lru_cache(maxsize=1)
def heroes() -> tuple[dict, ...]:
    """Todos los heroes oficiales con arte local (sin heroes de prueba)."""
    raw = _read_json(API_DIR / "heroes_index.json")
    if not isinstance(raw, list):
        return ()
    out: list[dict] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        slug = str(entry.get("slug") or "").strip().lower()
        class_name = str(entry.get("class_name") or "").strip().lower()
        if not name or not slug or slug.startswith("test") or "testhero" in class_name:
            continue
        files = entry.get("files") if isinstance(entry.get("files"), dict) else {}
        visual = {key: _uri(files.get(src)) for src, key in _HERO_FILE_KEYS.items()}
        # "card" solo si tiene tamano de tarjeta (>= 220x280); si no, se usa "small" (128 px)
        card_path = _asset_path(files.get("card"))
        if card_path is not None:
            width, height = _webp_size(card_path)
            if width < 220 or height < 280:
                visual["card"] = ""
        if not visual.get("card") and not visual.get("small"):
            continue
        color = str(entry.get("color") or "").strip() or DEFAULT_HERO_ACCENT
        out.append({
            "id": int(entry.get("id") or 0),
            "name": name,
            "slug": slug,
            "color": color,
            **visual,
        })
    out.sort(key=lambda h: h["name"].casefold())
    return tuple(out)


@lru_cache(maxsize=1)
def items() -> tuple[dict, ...]:
    """Objetos comprables (upgrades) con nombre real e icono local."""
    raw = _read_json(API_DIR / "items_index.json")
    if not isinstance(raw, dict):
        return ()
    out: list[dict] = []
    for item_id, entry in raw.items():
        if not isinstance(entry, dict) or entry.get("type") != "upgrade":
            continue
        name = str(entry.get("name") or "").strip()
        class_name = str(entry.get("class_name") or "").strip()
        # nombres internos sin traducir (upgrade_...) no van a la galeria
        if not name or name.startswith("upgrade_") or name == class_name:
            continue
        icon = _uri(entry.get("file"))
        if not icon:
            continue
        try:
            numeric_id = int(item_id)
        except (TypeError, ValueError):
            numeric_id = 0
        out.append({
            "id": numeric_id,
            "name": name,
            "slug": class_name,
            "icon": icon,
        })
    out.sort(key=lambda i: i["name"].casefold())
    return tuple(out)


@lru_cache(maxsize=1)
def _items_by_id() -> dict[int, str]:
    raw = _read_json(API_DIR / "items_index.json")
    if not isinstance(raw, dict):
        return {}
    out: dict[int, str] = {}
    for item_id, entry in raw.items():
        if not isinstance(entry, dict):
            continue
        icon = _uri(entry.get("file"))
        if not icon:
            continue
        try:
            out[int(item_id)] = icon
        except (TypeError, ValueError):
            continue
    return out


@lru_cache(maxsize=1)
def _items_by_name() -> dict[str, str]:
    raw = _read_json(API_DIR / "items_index.json")
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for entry in raw.values():
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip().casefold()
        icon = _uri(entry.get("file"))
        if name and icon:
            out.setdefault(name, icon)
    return out


def item_icon(item_id: object) -> str:
    """URI local del icono de un objeto por su id (vacio si no esta)."""
    try:
        return _items_by_id().get(int(item_id), "")
    except (TypeError, ValueError):
        return ""


def item_icon_by_name(name: object) -> str:
    """URI local del icono de un objeto por su nombre (vacio si no esta)."""
    return _items_by_name().get(str(name or "").strip().casefold(), "")


@lru_cache(maxsize=1)
def _api_heroes_by_name() -> dict[str, dict]:
    return {str(h["name"]).strip().casefold(): h for h in heroes()}


def hero_art(name: object) -> dict:
    """Arte oficial de un heroe por nombre: card, small, gloat, critical, background, nameLogo."""
    entry = _api_heroes_by_name().get(str(name or "").strip().casefold())
    if not entry:
        return {}
    return {
        "card": entry.get("card") or entry.get("small") or "",
        "small": entry.get("small") or entry.get("card") or "",
        "gloat": entry.get("gloat") or "",
        "critical": entry.get("critical") or "",
        "background": entry.get("background") or "",
        "nameLogo": entry.get("nameLogo") or "",
        "color": entry.get("color") or DEFAULT_HERO_ACCENT,
    }


def stats() -> dict:
    """Resumen para diagnosticos y pruebas."""
    return {
        "heroes": len(heroes()),
        "items": len(items()),
        "itemsWithIcon": sum(1 for i in items() if i.get("icon")),
        "heroesWithCard": sum(1 for h in heroes() if h.get("card")),
    }
