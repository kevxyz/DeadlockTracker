"""Acceso unico a los assets oficiales de deadlock-api.com.

Todas las imagenes, fuentes y sonidos salen de `https://api.deadlock-api.com/v1/assets/`.
El dominio viejo `assets.deadlock-api.com` ya no existe: no se usa en ningun lado.
Las URLs que la API devuelve apuntan a `assets-bucket.deadlock-api.com`; solo se aceptan
esos hosts (y `cdn.deadlock.wiki` para logos que la API no tiene).
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

API_BASE = "https://api.deadlock-api.com"
ASSETS_BASE = API_BASE + "/v1/assets/"
ASSET_URL_HOSTS = ("deadlock-api.com", "assets-bucket.deadlock-api.com")
WIKI_URL_HOSTS = ("cdn.deadlock.wiki",)

# Rutas de /v1/assets/ verificadas contra la API (diciembre 2026).
# Las viejas /heros, /npcs y /music ya no existen (404).
ASSET_ROUTES = {
    "heroes": "heroes",
    "hero": "heroes/{id_or_name}",
    "items": "items",
    "item": "items/{id_or_class_name}",
    "items_by_type": "items/by-type/{type}",
    "items_by_hero": "items/by-hero-id/{id}",
    "ranks": "ranks",
    "rank": "ranks/{tier}",
    "rank_image": "ranks/{tier}/{subrank}/image",
    "ranked_seasons": "ranked-seasons",
    "colors": "colors",
    "fonts": "fonts",
    "sounds": "sounds",
    "map": "map",
    "icons": "icons",
    "images": "images",
    "npc_units": "npc-units",
    "misc_entities": "misc-entities",
    "models": "models",
    "accolades": "accolades",
    "generic_data": "generic-data",
    "steam_info": "steam-info",
    "build_tags": "build-tags",
    "client_versions": "client-versions",
}


def api_url(route: str) -> str:
    """URL completa de una ruta de assets (acepta nombre corto o ruta relativa)."""
    path = ASSET_ROUTES.get(route, route)
    return ASSETS_BASE + path.lstrip("/")


def rank_image_url(tier: int, subrank: int, fmt: str = "webp") -> str:
    return api_url("rank_image").format(tier=int(tier), subrank=int(subrank)) + f"?format={fmt}"


def trusted_asset_url(value, hosts: tuple[str, ...] = ASSET_URL_HOSTS) -> str | None:
    """Devuelve la URL solo si es https y del host permitido."""
    if not isinstance(value, str):
        return None
    parsed = urllib.parse.urlparse(value)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https":
        return None
    if not any(hostname == host or hostname.endswith("." + host) for host in hosts):
        return None
    return value


def fetch_asset_json(route: str, params: dict | None = None, timeout: int = 30) -> object:
    """Pide una ruta de /v1/assets/ y devuelve el JSON. Lanza ApiError si falla."""
    url = api_url(route)
    if params:
        url += "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": "deadlock-tracker/2.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
        raise RuntimeError(f"no se pudo cargar {url}: {err}") from err


def hero_slug(hero: dict) -> str:
    """Nombre corto del heroe a partir de su class_name (hero_inferno -> inferno)."""
    class_name = str(hero.get("class_name") or "").strip().lower()
    if class_name.startswith("hero_"):
        class_name = class_name[len("hero_"):]
    if class_name:
        return class_name.replace("_", "-")
    return "".join(ch if ch.isalnum() else "-" for ch in str(hero.get("name") or "hero").lower())
