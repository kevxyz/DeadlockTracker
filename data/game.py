"""Datos de presentacion del juego: nombres de modo, arte de heroes y acentos.

El arte y los acentos salen de assets/heroes (recursos comunitarios ya incluidos en
el repo): renders (<clave>.webp), iconos de heroe (icons/), poses Gloat (gloat/) y
poses de poca vida Critical (critical/), estas tres ultimas descargadas de Deadlock
Wiki por scripts/descargar_wiki.py. Los heroes sin render usan una placa con su inicial.
"""
from __future__ import annotations

import json
import logging
from functools import lru_cache

from services.i18n import tr
from services.paths import ASSETS_DIR

log = logging.getLogger("deadlock.game")

DEFAULT_ACCENT = "#C9A15A"
ART_DIR = ASSETS_DIR / "heroes"

# ids numericos que devuelve /match-history (confirmados contra /matches/metadata)
_GAME_MODES = {1: "Normal", 2: "Practice", 3: "Sandbox", 4: "StreetBrawl", 5: "StreetBrawl"}
_MATCH_MODES = {0: "Unranked", 1: "Unranked", 2: "Unranked", 3: "", 4: "Ranked", 5: "Ranked"}


# nombres que comparten render con otra clave (el archivo limpio ya existe)
_ART_ALIASES = {"the-doorman": "doorman"}


def hero_key(name: str | None) -> str:
    """'Mo & Krill' -> 'mo-krill' (nombre de archivo del render)."""
    key = "-".join(str(name or "?").replace("&", " ").lower().split())
    return _ART_ALIASES.get(key, key)


@lru_cache(maxsize=1)
def _acentos() -> dict:
    path = ART_DIR / "acentos.json"
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError) as err:
        log.warning("no se pudo leer acentos.json: %s", err)
        return {}


@lru_cache(maxsize=1)
def _art_files() -> frozenset[str]:
    try:
        return frozenset(p.stem for p in ART_DIR.glob("*.webp"))
    except OSError:
        return frozenset()


# arte extra de la wiki: icono de heroe, pose Gloat (victoria) y pose Critical (poca vida)
WIKI_ART_DIRS = {
    "icon": ART_DIR / "icons",
    "gloat": ART_DIR / "gloat",
    "critical": ART_DIR / "critical",
}


@lru_cache(maxsize=1)
def _wiki_files() -> dict[str, frozenset[str]]:
    out: dict[str, frozenset[str]] = {}
    for kind, folder in WIKI_ART_DIRS.items():
        try:
            out[kind] = frozenset(p.stem for p in folder.glob("*.webp"))
        except OSError:
            out[kind] = frozenset()
    return out


def wiki_art(kind: str, key: str) -> str:
    """URL local del arte extra ('icon', 'gloat' o 'critical'); vacio si no existe."""
    folder = WIKI_ART_DIRS.get(kind)
    if folder is None or not key or key not in _wiki_files().get(kind, frozenset()):
        return ""
    return (folder / f"{key}.webp").resolve().as_uri()


@lru_cache(maxsize=512)
def _api_art(name: str) -> dict:
    """Arte oficial de la API (assets/api) para el heroe; vacio si no esta."""
    try:
        from services import gallery

        return gallery.hero_art(name)
    except Exception:  # noqa: BLE001 - sin API local queda el arte de la wiki
        return {}


@lru_cache(maxsize=512)
def hero_visual(name: str) -> dict:
    """Acento, clave y URL local del render de un heroe (vacio si no hay render)."""
    key = hero_key(name)
    api = _api_art(str(name or ""))
    accent = (_acentos().get(key) or {}).get("acento") or api.get("color") or DEFAULT_ACCENT
    art = ""
    if key in _art_files():
        art = (ART_DIR / f"{key}.webp").resolve().as_uri()
    if not art:
        art = api.get("card") or ""
    return {
        "key": key,
        "accent": accent,
        "art": art,
        "icon": wiki_art("icon", key) or api.get("small") or "",
        "gloat": wiki_art("gloat", key) or api.get("gloat") or "",
        "critical": wiki_art("critical", key) or api.get("critical") or "",
        "card": api.get("card") or art,
        "background": api.get("background") or "",
        "logo": api.get("nameLogo") or "",
    }


def queue_label(game_mode, match_mode) -> str:
    """Etiqueta corta del modo de juego (misma idea que dashboard.match_queue_label)."""
    g = _GAME_MODES.get(game_mode, "") if isinstance(game_mode, int) else str(game_mode or "").replace("_", "").lower()
    m = _MATCH_MODES.get(match_mode, "") if isinstance(match_mode, int) else str(match_mode or "").replace("_", "").lower()
    g = g.lower()
    m = m.lower()
    if g in ("streetbrawl", "4"):
        return tr("Pelea callejera", "Street Brawl")
    if m == "ranked":
        return tr("Clasificatoria", "Ranked")
    if g in ("normal", "standard", "1") and m in ("unranked", "", "0"):
        return tr("Estándar", "Standard")
    parts = [p for p in (str(game_mode or ""), str(match_mode or "")) if p]
    return " · ".join(parts) if parts else tr("Modo no disponible", "Mode unavailable")


def match_mode_kind(game_mode, match_mode) -> str:
    """Categoria del modo para la UI: ranked, normal, brawl u other."""
    g = _GAME_MODES.get(game_mode, "") if isinstance(game_mode, int) else str(game_mode or "").replace("_", "").lower()
    m = _MATCH_MODES.get(match_mode, "") if isinstance(match_mode, int) else str(match_mode or "").replace("_", "").lower()
    g = g.lower()
    m = m.lower()
    if g in ("streetbrawl", "4"):
        return "brawl"
    if m == "ranked":
        return "ranked"
    if g in ("normal", "standard", "1") and m in ("unranked", "", "0"):
        return "normal"
    return "other"


def team_title(team_number) -> str:
    """Nombre del equipo en el juego: 0 = Hidden King, 1 = Archmother."""
    try:
        side = int(team_number or 0)
    except (TypeError, ValueError):
        side = 0
    return "Hidden King" if side == 0 else "Archmother"


def team_key(team_number) -> str:
    try:
        side = int(team_number or 0)
    except (TypeError, ValueError):
        side = 0
    return "hidden-king" if side == 0 else "archmother"


ROMAN = ("", "I", "II", "III", "IV", "V", "VI")


def mode_key(game_mode, match_mode) -> str:
    return f"{game_mode}:{match_mode}"
