#!/usr/bin/env python3
"""Deadlock match tracker.

Baja el historial de un jugador de la API comunitaria y lo guarda en SQLite.

    python deadlock_tracker.py sync <account_id | SteamID64 | [U:1:N] | URL de Steam>
    python deadlock_tracker.py stats  [--days 30]
    python deadlock_tracker.py heroes [--days 30] [--min-games 3]
    python deadlock_tracker.py recent [-n 15]
    python deadlock_tracker.py watch  [--interval 600]

Dashboard web: streamlit run dashboard.py

Variables: DEADLOCK_API_KEY, STEAM_API_KEY y DEADLOCK_DB. No guardes claves en el repo.
Para Steam OpenID pon STEAM_LOGIN_SECRET en variables de entorno o Secrets de Streamlit.

La API es comunitaria (no afiliada a Valve) y puede tardar o traer datos incompletos;
por eso cada sync se acumula en la base local.
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

# endpoint de la API de Deadlock (no es de Valve)
API_BASE = "https://api.deadlock-api.com"
STEAM64_OFFSET = 76561197960265728  # SteamID64 = account_id + offset
ITEM_IMAGE_SOURCE_VERSION = 2
STEAM_PROFILE_API_VERSION = 1
STEAM_OPENID_ENDPOINT = "https://steamcommunity.com/openid/login"
STEAM_OPENID_NAMESPACE = "http://specs.openid.net/auth/2.0"
STEAM_OPENID_IDENTIFIER = "http://specs.openid.net/auth/2.0/identifier_select"


# ------------------------------------------------------------------ Steam IDs
def to_account_id(value) -> int:
    """Acepta account_id, SteamID64, [U:1:N] o URL steamcommunity.com/profiles/<steamid64>."""
    text = str(value).strip()
    m = re.search(r"steamcommunity\.com/profiles/(\d+)", text)
    if m:
        text = m.group(1)
    m = re.fullmatch(r"\[U:1:(\d+)\]", text)
    if m:
        return int(m.group(1))
    if text.isdigit():
        n = int(text)
        return n - STEAM64_OFFSET if n >= STEAM64_OFFSET else n
    raise ValueError(
        f"Jugador no reconocido: {value!r}. Formatos válidos: account_id, SteamID64, "
        "[U:1:N] o URL steamcommunity.com/profiles/<steamid64>; para nombres vanity, "
        "usa resolve_player_account_id."
    )


# ------------------------------------------------------------------------ API
class ApiError(Exception):
    """Fallo al hablar con la API (red, HTTP o formato inesperado)."""


class SteamProfileError(Exception):
    """Fallo al obtener o interpretar el perfil público de Steam."""


def _steam_vanity_name(value) -> str | None:
    text = str(value).strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", text):
        return text
    if text.startswith("/"):
        text = f"https://steamcommunity.com{text}"
    elif re.match(r"^(?:www\.)?steamcommunity\.com/", text, re.IGNORECASE):
        text = f"https://{text}"
    parsed = urllib.parse.urlparse(text)
    if (
        parsed.scheme not in ("http", "https")
        or parsed.hostname not in ("steamcommunity.com", "www.steamcommunity.com")
        or parsed.username is not None
        or parsed.password is not None
    ):
        return None
    match = re.fullmatch(r"/id/([^/]+)/?", urllib.parse.unquote(parsed.path), re.IGNORECASE)
    if match is None:
        return None
    vanity_name = match.group(1)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", vanity_name):
        return None
    return vanity_name


def resolve_steam_vanity_id(value, timeout: int = 5) -> int:
    """Pasa una URL /id/<vanity> de Steam al account ID de Deadlock."""
    vanity_name = _steam_vanity_name(value)
    if vanity_name is None:
        raise ValueError("Expected a Steam community /id/<vanity> profile URL")
    url = (
        "https://steamcommunity.com/id/"
        f"{urllib.parse.quote(vanity_name, safe='')}/?xml=1"
    )
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/xml", "User-Agent": "deadlock-tracker/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read(1_000_001)
    except (urllib.error.URLError, TimeoutError) as err:
        raise SteamProfileError("Steam vanity profile could not be reached") from err
    if len(payload) > 1_000_000:
        raise SteamProfileError("Steam vanity profile response was unexpectedly large")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as err:
        raise SteamProfileError("Steam returned an invalid vanity profile response") from err
    steam_id64 = (root.findtext("steamID64") or "").strip()
    if not steam_id64.isdigit():
        raise SteamProfileError("Steam vanity profile could not be resolved")
    return to_account_id(steam_id64)


def resolve_player_account_id(value) -> int:
    """Lee un ID de cuenta/Steam o resuelve un nombre vanity o URL de perfil."""
    try:
        return to_account_id(value)
    except ValueError:
        if _steam_vanity_name(value) is None:
            raise
        return resolve_steam_vanity_id(value)


def steam_openid_login_url(return_to: str, realm: str) -> str:
    """Arma la URL de login de Steam OpenID 2.0 para el callback dado."""
    params = {
        "openid.ns": STEAM_OPENID_NAMESPACE,
        "openid.mode": "checkid_setup",
        "openid.return_to": return_to,
        "openid.realm": realm,
        "openid.identity": STEAM_OPENID_IDENTIFIER,
        "openid.claimed_id": STEAM_OPENID_IDENTIFIER,
    }
    return f"{STEAM_OPENID_ENDPOINT}?{urllib.parse.urlencode(params)}"


def verify_steam_openid_response(
    params: dict,
    expected_return_to: str,
    timeout: int = 8,
) -> int:
    """Verifica el callback de Steam OpenID con Steam antes de devolver el account ID."""
    if (
        not isinstance(params, dict)
        or params.get("openid.mode") != "id_res"
        or params.get("openid.ns") != STEAM_OPENID_NAMESPACE
        or params.get("openid.op_endpoint") != STEAM_OPENID_ENDPOINT
        or params.get("openid.return_to") != expected_return_to
    ):
        raise SteamProfileError("Steam sign-in response did not match the pending request")

    signed_fields = set(params.get("openid.signed", "").split(","))
    required_signed_fields = {
        "op_endpoint",
        "claimed_id",
        "identity",
        "return_to",
        "response_nonce",
        "assoc_handle",
    }
    if not required_signed_fields.issubset(signed_fields) or not params.get("openid.sig"):
        raise SteamProfileError("Steam sign-in response was incomplete")

    claimed_id = params.get("openid.claimed_id", "")
    identity = params.get("openid.identity", "")
    match = re.fullmatch(
        r"https://steamcommunity\.com/openid/id/(\d+)",
        claimed_id,
        re.IGNORECASE,
    )
    if match is None or identity != claimed_id:
        raise SteamProfileError("Steam sign-in returned an invalid identity")

    post_data = {
        key: value
        for key, value in params.items()
        if isinstance(key, str)
        and key.startswith("openid.")
        and isinstance(value, str)
    }
    post_data["openid.mode"] = "check_authentication"
    req = urllib.request.Request(
        STEAM_OPENID_ENDPOINT,
        data=urllib.parse.urlencode(post_data).encode("utf-8"),
        headers={
            "Accept": "text/plain",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "deadlock-tracker/0.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            response = resp.read(4096)
    except (urllib.error.URLError, TimeoutError) as err:
        raise SteamProfileError("Steam sign-in could not be verified") from err
    if b"is_valid:true" not in response:
        raise SteamProfileError("Steam rejected the sign-in response")
    return to_account_id(match.group(1))


_HTTP_HINTS = {
    403: "403: el jugador no comparte sus datos (opt-out) o la API rechazó el pedido",
    404: "404: jugador o recurso no encontrado",
    429: "429: demasiados pedidos, esperar y reintentar",
    503: "503: la API está ocupada, reintentar más tarde",
    504: "504: la consulta tardó demasiado",
}


def _retry_after(err: urllib.error.HTTPError, attempt: int) -> int:
    try:
        return min(int(err.headers.get("Retry-After", "")), 60)
    except (TypeError, ValueError):
        return 2**attempt


def http_get_json(path, params=None, api_key=None, retries=3, timeout=30):
    """GET JSON con reintentos para 429/503 (respeta Retry-After) y errores de red."""
    url = API_BASE + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    headers = {"Accept": "application/json", "User-Agent": "deadlock-tracker/0.1"}
    if api_key:
        headers["X-API-KEY"] = api_key
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as err:
            if err.code in (429, 503) and attempt < retries:
                time.sleep(_retry_after(err, attempt))
                continue
            raise ApiError(_HTTP_HINTS.get(err.code, f"HTTP {err.code}")) from err
        except (urllib.error.URLError, TimeoutError) as err:
            if attempt < retries:
                time.sleep(2**attempt)
                continue
            raise ApiError(f"error de red: {err}") from err
        except json.JSONDecodeError as err:
            raise ApiError("la respuesta no es JSON válido") from err


def default_fetch():
    """Cliente HTTP por defecto (usa DEADLOCK_API_KEY si está definida)."""
    return functools.partial(http_get_json, api_key=os.environ.get("DEADLOCK_API_KEY"))


def _validate_steam_avatar_url(avatar_url: str) -> str | None:
    if not avatar_url:
        return None
    parsed = urllib.parse.urlparse(avatar_url)
    hostname = (parsed.hostname or "").lower()
    trusted_host = any(
        hostname == domain or hostname.endswith("." + domain)
        for domain in ("steamstatic.com", "steamcommunity.com", "akamaihd.net")
    )
    if parsed.scheme != "https" or not trusted_host:
        raise SteamProfileError("Steam returned an untrusted avatar URL")
    return avatar_url


def fetch_steam_profile(account_id: int, timeout=3) -> dict:
    """Obtiene el nombre y el avatar del perfil público de Steam, si está disponible."""
    steam_id64 = account_id + STEAM64_OFFSET
    url = f"https://steamcommunity.com/profiles/{steam_id64}/?xml=1"
    req = urllib.request.Request(
        url,
        headers={"Accept": "application/xml", "User-Agent": "deadlock-tracker/0.1"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = resp.read(1_000_001)
    except (urllib.error.URLError, TimeoutError) as err:
        raise SteamProfileError("Steam profile could not be reached") from err
    if len(payload) > 1_000_000:
        raise SteamProfileError("Steam profile response was unexpectedly large")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as err:
        raise SteamProfileError("Steam returned an invalid profile response") from err

    name = (root.findtext("steamID") or "").strip()
    avatar_url = (root.findtext("avatarFull") or root.findtext("avatarMedium") or "").strip()
    if not name:
        raise SteamProfileError("Steam profile is private or unavailable")
    return {
        "name": name,
        "avatar_url": _validate_steam_avatar_url(avatar_url),
    }


def fetch_steam_profiles(
    account_ids: list[int] | tuple[int, ...],
    api_key: str,
    timeout: int = 8,
) -> dict[int, dict]:
    """Obtiene perfiles públicos en lotes de hasta 100 cuentas con Steam Web API."""
    api_key = api_key.strip()
    if not api_key:
        raise SteamProfileError("Steam Web API key is required")

    requested_ids = tuple(dict.fromkeys(account_ids))
    if not requested_ids:
        return {}
    if any(
        isinstance(account_id, bool)
        or not isinstance(account_id, int)
        or account_id < 0
        for account_id in requested_ids
    ):
        raise ValueError("account_ids must contain non-negative integers")

    profiles = {}
    for offset in range(0, len(requested_ids), 100):
        batch = requested_ids[offset:offset + 100]
        params = urllib.parse.urlencode({
            "key": api_key,
            "steamids": ",".join(
                str(account_id + STEAM64_OFFSET) for account_id in batch
            ),
        })
        req = urllib.request.Request(
            f"https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/?{params}",
            headers={"Accept": "application/json", "User-Agent": "deadlock-tracker/0.1"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = resp.read(1_000_001)
        except urllib.error.HTTPError as err:
            raise SteamProfileError(
                f"Steam Web API request failed (HTTP {err.code})"
            ) from None
        except (urllib.error.URLError, TimeoutError):
            raise SteamProfileError("Steam Web API could not be reached") from None
        if len(payload) > 1_000_000:
            raise SteamProfileError("Steam Web API response was unexpectedly large")
        try:
            data = json.loads(payload)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise SteamProfileError("Steam Web API returned invalid JSON") from None

        response = data.get("response") if isinstance(data, dict) else None
        players = response.get("players") if isinstance(response, dict) else None
        if not isinstance(players, list):
            raise SteamProfileError("Steam Web API returned an invalid profile response")

        batch_ids = set(batch)
        for player in players:
            if not isinstance(player, dict):
                continue
            steam_id = player.get("steamid")
            if not isinstance(steam_id, str) or not steam_id.isdigit():
                continue
            account_id = int(steam_id) - STEAM64_OFFSET
            name = player.get("personaname")
            if account_id not in batch_ids or not isinstance(name, str) or not name.strip():
                continue
            avatar = (
                player.get("avatarfull")
                or player.get("avatarmedium")
                or player.get("avatar")
                or ""
            )
            profiles[account_id] = {
                "name": name.strip(),
                "avatar_url": _validate_steam_avatar_url(avatar.strip())
                if isinstance(avatar, str)
                else None,
            }
    return profiles


def fetch_match_history(account_id: int, fetch) -> list:
    data = fetch(f"/v1/players/{account_id}/match-history")
    if not isinstance(data, list):
        raise ApiError("formato inesperado en match-history")
    return data


def _trusted_asset_url(value) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urllib.parse.urlparse(value)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (
        hostname == "deadlock-api.com" or hostname.endswith(".deadlock-api.com")
    ):
        return None
    return value


def _trusted_wiki_image_url(value) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "https" or parsed.hostname != "cdn.deadlock.wiki":
        return None
    return value


def _fetch_wiki_query(params: dict, resource: str) -> dict:
    request = urllib.request.Request(
        f"https://deadlock.wiki/api.php?{urllib.parse.urlencode(params)}",
        headers={"Accept": "application/json", "User-Agent": "deadlock-tracker/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            payload = json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as err:
        raise ApiError(f"no se pudieron cargar {resource}: {err}") from err
    if not isinstance(payload, dict) or not isinstance(payload.get("query"), dict):
        raise ApiError(f"formato inesperado en Deadlock Wiki ({resource})")
    return payload["query"]


def fetch_wiki_hero_images(hero_names: list[str]) -> dict[str, str]:
    """Resolve Deadlock Wiki page thumbnails for heroes without API artwork."""
    names = list(dict.fromkeys(
        name.strip()
        for name in hero_names
        if isinstance(name, str)
        and name.strip()
        and "|" not in name
        and not any(ord(char) < 32 for char in name)
    ))
    images = {}
    for start in range(0, len(names), 50):
        batch = names[start : start + 50]
        query = _fetch_wiki_query(
            {
                "action": "query",
                "titles": "|".join(batch),
                "prop": "pageimages",
                "pithumbsize": "640",
                "format": "json",
            },
            "el arte de héroes de Deadlock Wiki",
        )
        pages = query.get("pages", {})
        if not isinstance(pages, dict):
            raise ApiError("formato inesperado en Deadlock Wiki (pageimages)")
        requested = {name.casefold(): name for name in batch}
        for page in pages.values():
            if not isinstance(page, dict):
                continue
            title = " ".join(str(page.get("title", "")).replace("_", " ").split())
            hero_name = requested.get(title.casefold())
            thumbnail = page.get("thumbnail")
            image_url = _trusted_wiki_image_url(
                thumbnail.get("source") if isinstance(thumbnail, dict) else None
            )
            if hero_name and image_url:
                images[hero_name] = image_url
    return images


def fetch_hero_catalog(fetch) -> tuple[dict, dict]:
    data = fetch("/v1/assets/heroes", {"only_active": "false"})
    if not isinstance(data, list):
        raise ApiError("formato inesperado en assets/heroes")
    names, visuals = {}, {}
    for hero in data:
        if not isinstance(hero, dict) or "id" not in hero or not isinstance(hero.get("name"), str):
            continue
        try:
            hero_id = int(hero["id"])
        except (TypeError, ValueError):
            continue
        names[hero_id] = hero["name"]
        images = hero.get("images") if isinstance(hero.get("images"), dict) else {}
        visuals[hero_id] = {
            "portrait_url": _trusted_asset_url(images.get("icon_hero_card_webp")),
            "critical_portrait_url": _trusted_asset_url(images.get("hero_card_critical_webp")),
            "gloat_portrait_url": _trusted_asset_url(images.get("hero_card_gloat_webp")),
            "name_image_url": _trusted_asset_url(images.get("name_image")),
        }
    return names, visuals


def fetch_heroes(fetch) -> dict:
    return fetch_hero_catalog(fetch)[0]


def fetch_hero_visuals(fetch) -> dict:
    return fetch_hero_catalog(fetch)[1]


def fetch_match_metadata(account_id: int, match_ids: list, fetch) -> list:
    if not match_ids or len(match_ids) > 1000:
        raise ValueError("match_ids debe contener entre 1 y 1000 partidas")
    normalized = []
    for match_id in match_ids:
        if isinstance(match_id, bool):
            raise ValueError("match_ids debe contener solo enteros no negativos")
        try:
            match_id = int(match_id)
        except (TypeError, ValueError) as err:
            raise ValueError("match_ids debe contener solo enteros no negativos") from err
        if match_id < 0:
            raise ValueError("match_ids debe contener solo enteros no negativos")
        normalized.append(match_id)
    data = fetch(
        "/v1/matches/metadata",
        {
            "match_ids": ",".join(str(match_id) for match_id in normalized),
            "account_ids": str(int(account_id)),
            "only_filtered_players": "true",
            "include_player_items": "true",
            "limit": str(len(normalized)),
        },
    )
    if not isinstance(data, list):
        raise ApiError("formato inesperado en matches/metadata")
    return data


def fetch_match_details(
    match_ids: list,
    fetch,
    *,
    include_player_stats: bool = False,
    include_player_kda: bool = True,
    include_player_final_stats: bool = True,
) -> list:
    """Fetch detailed match data, optionally including the full player-stat timeline."""
    if not match_ids or len(match_ids) > 1000:
        raise ValueError("match_ids debe contener entre 1 y 1000 partidas")
    normalized = []
    for match_id in match_ids:
        if isinstance(match_id, bool):
            raise ValueError("match_ids debe contener solo enteros no negativos")
        try:
            match_id = int(match_id)
        except (TypeError, ValueError) as err:
            raise ValueError("match_ids debe contener solo enteros no negativos") from err
        if match_id < 0:
            raise ValueError("match_ids debe contener solo enteros no negativos")
        normalized.append(match_id)
    data = fetch(
        "/v1/matches/metadata",
        {
            "match_ids": ",".join(str(match_id) for match_id in normalized),
            "include_info": "true",
            "include_player_info": "true",
            "include_player_kda": str(include_player_kda).lower(),
            "include_player_stats": str(include_player_stats).lower(),
            "include_player_final_stats": str(include_player_final_stats).lower(),
            "extra_player_columns": "mvp_rank",
            "limit": str(len(normalized)),
        },
    )
    if not isinstance(data, list):
        raise ApiError("formato inesperado en matches/metadata")
    return data


def fetch_match_rosters(match_ids: list, fetch) -> list:
    """Metadatos (jugadores + KDA) de varias partidas, sin filtrar por jugador."""
    ids = []
    for match_id in match_ids or []:
        if isinstance(match_id, bool):
            continue
        try:
            value = int(match_id)
        except (TypeError, ValueError):
            continue
        if value > 0:
            ids.append(value)
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    out: list = []
    for start in range(0, len(ids), 20):
        batch = ids[start:start + 20]
        data = fetch(
            "/v1/matches/metadata",
            {
                "match_ids": ",".join(str(match_id) for match_id in batch),
                "include_player_info": "true",
                "include_player_kda": "true",
                "include_player_final_stats": "false",
                "limit": str(len(batch)),
            },
        )
        if isinstance(data, list):
            out.extend(item for item in data if isinstance(item, dict))
    return out


def fetch_player_rank(account_id: int, fetch) -> dict:
    """Rango del jugador al final de su ultima partida clasificatoria."""
    data = fetch(f"/v1/players/{int(account_id)}/rank")
    if not isinstance(data, dict):
        raise ApiError("formato inesperado en players/rank")
    return data


def fetch_rank_catalog(fetch) -> list:
    data = fetch("/v1/assets/ranks")
    if not isinstance(data, list):
        raise ApiError("formato inesperado en assets/ranks")
    return data


def fetch_ranked_seasons(fetch) -> list:
    data = fetch("/v1/assets/ranked-seasons")
    if not isinstance(data, list):
        raise ApiError("formato inesperado en assets/ranked-seasons")
    return data


def fetch_steam_profile_batch(account_ids: list, fetch) -> list:
    """Perfiles publicos de Steam en lote (nombre y avatares) desde la API."""
    ids = []
    for account_id in account_ids or []:
        if isinstance(account_id, bool):
            continue
        try:
            value = int(account_id)
        except (TypeError, ValueError):
            continue
        if value > 0:
            ids.append(value)
    ids = list(dict.fromkeys(ids))
    out: list = []
    for start in range(0, len(ids), 500):
        batch = ids[start:start + 500]
        data = fetch("/v1/players/steam", {"account_ids": ",".join(str(a) for a in batch)})
        if isinstance(data, list):
            out.extend(item for item in data if isinstance(item, dict))
    return out


def search_steam_profiles(query: str, fetch, limit: int = 8) -> list:
    """Busca perfiles de Steam por nombre (o cuenta) para el asistente inicial."""
    text = str(query or "").strip()[:64]
    if not text:
        return []
    data = fetch("/v1/players/steam-search", {"search_query": text, "limit": str(int(limit))})
    if not isinstance(data, list):
        raise ApiError("formato inesperado en players/steam-search")
    out = []
    for profile in data:
        if not isinstance(profile, dict):
            continue
        account_id = profile.get("account_id")
        if isinstance(account_id, bool) or not isinstance(account_id, int):
            continue
        avatar = str(profile.get("avatarmedium") or profile.get("avatar") or "")
        if _validate_steam_avatar_url(avatar) is None:
            avatar = ""
        out.append({
            "account_id": account_id,
            "name": str(profile.get("personaname") or "")[:64],
            "avatar": avatar,
        })
    return out


def fetch_item_catalog(fetch) -> dict:
    data = fetch("/v1/assets/items", {"language": "english"})
    if not isinstance(data, list):
        raise ApiError("formato inesperado en assets/items")
    catalog = {}
    for item in data:
        if not isinstance(item, dict) or item.get("type") != "upgrade" or "id" not in item:
            continue
        try:
            item_id = int(item["id"])
        except (TypeError, ValueError):
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name:
            continue
        catalog[item_id] = {
            "name": name,
            "image_url": (
                _trusted_asset_url(item.get("shop_image_webp"))
                or _trusted_asset_url(item.get("shop_image"))
                or _trusted_asset_url(item.get("image_webp"))
                or _trusted_asset_url(item.get("image"))
            ),
        }
    return catalog


def fetch_wiki_item_icons(item_names: list[str]) -> dict[str, str]:
    """Resolve current Deadlock Wiki thumbnails by item name, in MediaWiki-sized batches."""
    names = list(dict.fromkeys(
        name.strip()
        for name in item_names
        if isinstance(name, str)
        and name.strip()
        and "|" not in name
        and not any(ord(char) < 32 for char in name)
    ))
    icons = {}
    for start in range(0, len(names), 50):
        batch = names[start : start + 50]
        titles = "|".join(f"File:{name}.png" for name in batch)
        params = {
            "action": "query",
            "titles": titles,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": "128",
            "format": "json",
        }
        query = _fetch_wiki_query(params, "los iconos de Deadlock Wiki")
        pages = query.get("pages", {})
        if not isinstance(pages, dict):
            raise ApiError("formato inesperado en Deadlock Wiki")
        requested = {f"file:{name}.png".casefold(): name for name in batch}
        for page in pages.values():
            if not isinstance(page, dict):
                continue
            title = " ".join(str(page.get("title", "")).replace("_", " ").split())
            item_name = requested.get(title.casefold())
            imageinfo = page.get("imageinfo")
            if item_name is None or not isinstance(imageinfo, list) or not imageinfo:
                continue
            info = imageinfo[0] if isinstance(imageinfo[0], dict) else {}
            image_url = _trusted_wiki_image_url(info.get("thumburl") or info.get("url"))
            if image_url:
                icons[item_name] = image_url
    return icons


def parse_entry(account_id: int, e: dict) -> dict:
    """Una entrada de match-history -> fila de la tabla. Victoria = player_team == match_result."""
    team, result = e.get("player_team"), e.get("match_result")
    return {
        "account_id": account_id,
        "match_id": e["match_id"],
        "hero_id": e.get("hero_id"),
        "hero_level": e.get("hero_level"),
        "start_time": e.get("start_time"),
        "game_mode": e.get("game_mode"),
        "match_mode": e.get("match_mode"),
        "player_team": team,
        "match_result": result,
        "won": None if team is None or result is None else int(team == result),
        "kills": e.get("player_kills"),
        "deaths": e.get("player_deaths"),
        "assists": e.get("player_assists"),
        "denies": e.get("denies"),
        "last_hits": e.get("last_hits"),
        "net_worth": e.get("net_worth"),
        "duration_s": e.get("match_duration_s"),
        "abandoned_time_s": e.get("abandoned_time_s"),
    }


# -------------------------------------------------------------------- Storage
COLUMNS = [
    "account_id", "match_id", "hero_id", "hero_level", "start_time", "game_mode",
    "match_mode", "player_team", "match_result", "won", "kills", "deaths", "assists",
    "denies", "last_hits", "net_worth", "duration_s", "abandoned_time_s",
]
_UPSERT = (
    f"INSERT INTO matches ({', '.join(COLUMNS)}) "
    f"VALUES ({', '.join(':' + c for c in COLUMNS)}) "
    "ON CONFLICT(account_id, match_id) DO UPDATE SET "
    + ", ".join(f"{c}=excluded.{c}" for c in COLUMNS if c not in ("account_id", "match_id"))
)


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS matches (
            account_id INTEGER NOT NULL, match_id INTEGER NOT NULL,
            hero_id INTEGER, hero_level INTEGER, start_time INTEGER,
            game_mode INTEGER, match_mode INTEGER,
            player_team INTEGER, match_result INTEGER, won INTEGER,
            kills INTEGER, deaths INTEGER, assists INTEGER,
            denies INTEGER, last_hits INTEGER, net_worth INTEGER,
            duration_s INTEGER, abandoned_time_s INTEGER,
            PRIMARY KEY (account_id, match_id)
        );
        CREATE TABLE IF NOT EXISTS heroes (id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
        """
    )
    return conn


def save_matches(conn, rows: list) -> list:
    """Upsert de partidas; devuelve los match_id que no estaban guardados."""
    rows = list({r["match_id"]: r for r in rows}.values())
    if not rows:
        return []
    known = {
        r[0]
        for r in conn.execute(
            "SELECT match_id FROM matches WHERE account_id=?", (rows[0]["account_id"],)
        )
    }
    new_ids = [r["match_id"] for r in rows if r["match_id"] not in known]
    with conn:
        conn.executemany(_UPSERT, rows)
    return new_ids


def count_matches(conn, account_id: int) -> int:
    return conn.execute("SELECT COUNT(*) FROM matches WHERE account_id=?", (account_id,)).fetchone()[0]


def save_heroes(conn, names: dict) -> None:
    with conn:
        conn.executemany(
            "INSERT INTO heroes (id, name) VALUES (?, ?) "
            "ON CONFLICT(id) DO UPDATE SET name=excluded.name",
            names.items(),
        )


def hero_names(conn) -> dict:
    return {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM heroes")}


def set_default_player(conn, account_id: int) -> None:
    with conn:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES ('player', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (str(account_id),),
        )


def default_player(conn):
    row = conn.execute("SELECT value FROM meta WHERE key='player'").fetchone()
    return int(row[0]) if row else None


def load_matches(conn, account_id: int, days=None, now=None) -> list:
    """Partidas del jugador, de la más nueva a la más vieja (opcional: últimos N días)."""
    sql, args = "SELECT * FROM matches WHERE account_id=?", [account_id]
    if days:
        sql += " AND start_time >= ?"
        args.append(int((now if now is not None else time.time()) - days * 86400))
    sql += " ORDER BY start_time DESC, match_id DESC"
    return [dict(r) for r in conn.execute(sql, args)]


def sync_player(conn, player, fetch):
    """Baja el historial y lo guarda. Devuelve (account_id, partidas_en_api, ids_nuevos)."""
    account_id = resolve_player_account_id(player)
    data = fetch_match_history(account_id, fetch)
    rows = [
        parse_entry(account_id, e)
        for e in data
        if isinstance(e, dict) and e.get("match_id") is not None
    ]
    new_ids = save_matches(conn, rows)
    try:
        names, _ = fetch_hero_catalog(fetch)
        save_heroes(conn, names)
    except ApiError as err:
        print(f"Aviso: no se pudieron actualizar los nombres de héroes ({err})", file=sys.stderr)
    set_default_player(conn, account_id)
    return account_id, len(rows), new_ids


# ---------------------------------------------------------------------- Stats
def _avg(rows, key):
    vals = [r.get(key) for r in rows if r.get(key) is not None]
    return sum(vals) / len(vals) if vals else None


def streak(decided: list):
    """Racha actual sobre partidas con resultado, de la más nueva a la más vieja."""
    if not decided:
        return None, 0
    first, n = decided[0]["won"], 0
    for r in decided:
        if r["won"] != first:
            break
        n += 1
    return ("W" if first else "L"), n


def summarize(rows: list) -> dict:
    """Estadísticas de una lista de partidas ordenada de la más nueva a la más vieja."""
    decided = [r for r in rows if r.get("won") is not None]
    wins = sum(r.get("won") or 0 for r in decided)
    k = sum(r.get("kills") or 0 for r in rows)
    d = sum(r.get("deaths") or 0 for r in rows)
    a = sum(r.get("assists") or 0 for r in rows)
    times = [r.get("start_time") for r in rows if r.get("start_time") is not None]
    return {
        "matches": len(rows),
        "wins": wins,
        "losses": len(decided) - wins,
        "win_rate": wins / len(decided) if decided else None,
        "kda": (k + a) / max(d, 1) if rows else None,  # (K+A)/D, con D mínimo 1
        "avg_kills": _avg(rows, "kills"),
        "avg_deaths": _avg(rows, "deaths"),
        "avg_assists": _avg(rows, "assists"),
        "avg_duration_s": _avg(rows, "duration_s"),
        "avg_net_worth": _avg(rows, "net_worth"),
        "avg_last_hits": _avg(rows, "last_hits"),
        "avg_denies": _avg(rows, "denies"),
        "abandons": sum(1 for r in rows if (r.get("abandoned_time_s") or 0) > 0),
        "streak": streak(decided),
        "form": "".join("W" if r["won"] else "L" for r in decided[:10]),
        "first_ts": min(times) if times else None,
        "last_ts": max(times) if times else None,
    }


def by_hero(rows: list, names: dict) -> list:
    groups: dict = {}
    for r in rows:
        groups.setdefault(r["hero_id"], []).append(r)
    out = []
    for hero_id, rs in groups.items():
        label = "?" if hero_id is None else names.get(hero_id, f"Hero {hero_id}")
        out.append({"hero_id": hero_id, "hero": label, **summarize(rs)})
    out.sort(key=lambda h: (-h["matches"], -(h["win_rate"] or 0)))
    return out


# ----------------------------------------------------------------- Formatting
def fmt(x, spec: str) -> str:
    return "-" if x is None else format(x, spec)


def fmt_pct(x) -> str:
    return "-" if x is None else f"{x * 100:.1f}%"


def fmt_dur(seconds) -> str:
    if seconds is None:
        return "-"
    m, s = divmod(round(seconds), 60)
    return f"{m}:{s:02d}"


def fmt_ts(ts) -> str:
    return "-" if ts is None else datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def table(headers: list, rows: list, align=None) -> str:
    align = align or "<" * len(headers)
    widths = [max(len(str(c)) for c in col) for col in zip(headers, *rows)]

    def line(cells):
        return "  ".join(f"{c!s:{a}{w}}" for c, a, w in zip(cells, align, widths)).rstrip()

    return "\n".join([line(headers), "  ".join("-" * w for w in widths)] + [line(r) for r in rows])


def print_matches(rows: list, names: dict) -> None:
    result = {1: "W", 0: "L"}
    body = [
        [
            fmt_ts(r["start_time"]),
            "?" if r["hero_id"] is None else names.get(r["hero_id"], f"Hero {r['hero_id']}"),
            result.get(r["won"], "?"),
            "/".join("-" if r[k] is None else str(r[k]) for k in ("kills", "deaths", "assists")),
            fmt_dur(r["duration_s"]),
            fmt(r["net_worth"], ","),
        ]
        for r in rows
    ]
    print(table(["Fecha", "Héroe", "Res", "K/D/A", "Duración", "Souls"], body, align="<<<<>>"))


# ------------------------------------------------------------------- Commands
def _no_data() -> int:
    print("No hay partidas guardadas para ese filtro. Correr primero: deadlock_tracker.py sync <jugador>")
    return 0


def cmd_stats(conn, account_id: int, days) -> int:
    rows = load_matches(conn, account_id, days)
    if not rows:
        return _no_data()
    s = summarize(rows)
    scope = f"últimos {days} días" if days else "historial guardado"
    period = f"{fmt_ts(s['first_ts'])[:10]} -> {fmt_ts(s['last_ts'])[:10]}"
    kind, n = s["streak"]
    print(f"Jugador {account_id} - {s['matches']} partidas ({scope}, {period})")
    print(
        f"Win rate : {fmt_pct(s['win_rate'])}  ({s['wins']}W-{s['losses']}L)"
        + (f"  racha: {n}{kind}" if kind else "")
    )
    print(
        f"KDA      : {fmt(s['kda'], '.2f')}  (K {fmt(s['avg_kills'], '.1f')} / "
        f"D {fmt(s['avg_deaths'], '.1f')} / A {fmt(s['avg_assists'], '.1f')} por partida)"
    )
    print(
        f"Promedio : duración {fmt_dur(s['avg_duration_s'])} | net worth {fmt(s['avg_net_worth'], ',.0f')}"
        f" | last hits {fmt(s['avg_last_hits'], '.0f')} | denies {fmt(s['avg_denies'], '.1f')}"
    )
    if s["form"]:
        print(f"Forma    : {' '.join(s['form'])}  (últimas {len(s['form'])})")
    if s["abandons"]:
        print(f"Abandonos: {s['abandons']}")
    return 0


def cmd_heroes(conn, account_id: int, days, min_games: int) -> int:
    rows = load_matches(conn, account_id, days)
    heroes = [h for h in by_hero(rows, hero_names(conn)) if h["matches"] >= min_games]
    if not heroes:
        return _no_data()
    body = [
        [
            h["hero"],
            h["matches"],
            fmt_pct(h["win_rate"]),
            fmt(h["kda"], ".2f"),
            f"{fmt(h['avg_kills'], '.1f')}/{fmt(h['avg_deaths'], '.1f')}/{fmt(h['avg_assists'], '.1f')}",
        ]
        for h in heroes
    ]
    print(table(["Héroe", "Partidas", "Win%", "KDA", "K/D/A prom."], body, align="<>>>>"))
    return 0


def cmd_recent(conn, account_id: int, n: int) -> int:
    rows = load_matches(conn, account_id)[:n]
    if not rows:
        return _no_data()
    print_matches(rows, hero_names(conn))
    return 0


def cmd_watch(conn, account_id: int, fetch, interval: int) -> int:
    interval = max(interval, 60)  # no abusar de la API
    print(f"Vigilando {account_id}: sync cada {interval}s. Ctrl+C para salir.")
    try:
        while True:
            try:
                _, _, new_ids = sync_player(conn, account_id, fetch)
                if new_ids:
                    new_set = set(new_ids)
                    fresh = [r for r in load_matches(conn, account_id) if r["match_id"] in new_set]
                    print(f"\n{datetime.now():%H:%M} - {len(new_ids)} partida(s) nueva(s):")
                    print_matches(fresh[:10], hero_names(conn))
            except ApiError as err:
                print(f"Aviso: {err}", file=sys.stderr)
            time.sleep(interval)
    except KeyboardInterrupt:
        print()
    return 0


# ------------------------------------------------------------------------ CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="deadlock_tracker", description="Tracker de partidas de Deadlock")
    p.add_argument("--db", default=os.environ.get("DEADLOCK_DB", "deadlock.db"), help="archivo SQLite")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("sync", help="bajar partidas nuevas y guardarlas")
    s.add_argument("player", help="account_id, SteamID64, [U:1:N] o URL de perfil Steam")

    def player_opt(sp, days=False):
        sp.add_argument("--player", help="jugador (por defecto, el último sincronizado)")
        if days:
            sp.add_argument("--days", type=int, help="solo los últimos N días")

    s = sub.add_parser("stats", help="resumen general")
    player_opt(s, days=True)
    s = sub.add_parser("heroes", help="estadísticas por héroe")
    player_opt(s, days=True)
    s.add_argument("--min-games", type=int, default=1, help="mínimo de partidas por héroe")
    s = sub.add_parser("recent", help="últimas partidas")
    player_opt(s)
    s.add_argument("-n", type=int, default=15, help="cuántas mostrar")
    s = sub.add_parser("watch", help="sync periódico, avisa partidas nuevas")
    player_opt(s)
    s.add_argument("--interval", type=int, default=600, help="segundos entre syncs (mínimo 60)")
    return p


def _player(conn, arg):
    if arg:
        return resolve_player_account_id(arg)
    account_id = default_player(conn)
    if account_id is None:
        raise ValueError("No hay jugador guardado: correr 'sync <jugador>' o pasar --player.")
    return account_id


def main(argv=None, fetch=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = build_parser().parse_args(argv)
    fetch = fetch or default_fetch()
    conn = connect(args.db)
    try:
        if args.cmd == "sync":
            account_id, n_api, new_ids = sync_player(conn, args.player, fetch)
            print(
                f"Jugador {account_id}: la API devolvió {n_api} partidas, {len(new_ids)} nuevas. "
                f"Guardadas: {count_matches(conn, account_id)}."
            )
            return 0
        account_id = _player(conn, args.player)
        if args.cmd == "stats":
            return cmd_stats(conn, account_id, args.days)
        if args.cmd == "heroes":
            return cmd_heroes(conn, account_id, args.days, args.min_games)
        if args.cmd == "recent":
            return cmd_recent(conn, account_id, args.n)
        return cmd_watch(conn, account_id, fetch, args.interval)
    except (ApiError, ValueError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
