"""Temas personalizados: valida, guarda e importa/exporta una paleta JSON."""
from __future__ import annotations

import json
import re
from pathlib import Path

from services.paths import data_dir

COLOR_KEYS = (
    "bg0", "bg1", "bg2", "bg3", "bgHover", "panel", "panelDeep",
    "accent", "accentDeep", "accentSoft", "gold", "highlight", "brass", "brassDim",
    "text", "textDim", "textMute",
)
REQUIRED = ("bg0", "bg1", "bg2", "bg3", "panel", "panelDeep", "accent", "accentDeep",
            "accentSoft", "gold", "highlight", "brass", "brassDim", "text", "textDim", "textMute")
_HEX = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_ICON_NAME = re.compile(r"^[a-z0-9-]{1,40}$")
_MAX_IMAGE_PATH = 1024
_MAX_ICONS = 64

DEFAULT_COLORS = {
    "bg0": "#060909", "bg1": "#0A1011", "bg2": "#0F1819", "bg3": "#162426",
    "bgHover": "#1D3032", "panel": "#0C1415", "panelDeep": "#070C0D",
    "accent": "#6FBFA0", "accentDeep": "#1E5C52", "accentSoft": "#A9DCC4",
    "gold": "#D2A75C", "highlight": "#F2E8CF", "brass": "#8E7C55",
    "brassDim": "#4C4636", "text": "#ECE5D4", "textDim": "#A5A99C", "textMute": "#6C7972",
}


def theme_path() -> Path:
    return data_dir() / "themes" / "custom.json"


def default_theme() -> dict:
    return {
        "id": "custom", "name": "Custom", "colors": dict(DEFAULT_COLORS),
        "background": "", "icons": {},
    }


def _clean_image_path(value: object) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("invalid image path")
    text = value.strip()
    if len(text) > _MAX_IMAGE_PATH:
        raise ValueError("image path too long")
    return text


def validate_theme(data: dict) -> dict:
    """Devuelve un tema limpio; lanza ValueError si falta un color o no es hexadecimal."""
    if not isinstance(data, dict):
        raise ValueError("invalid theme payload")
    colors_in = data.get("colors") if isinstance(data.get("colors"), dict) else data
    if not isinstance(colors_in, dict) or not colors_in:
        raise ValueError("missing colors")
    colors: dict[str, str] = {}
    for key in COLOR_KEYS:
        value = colors_in.get(key)
        if value is None:
            raise ValueError(f"missing color for {key}")
        text = str(value or "").strip()
        if not _HEX.match(text):
            raise ValueError(f"invalid color for {key}: {value!r}")
        colors[key] = text
    name = " ".join(str(data.get("name") or "Custom").split())[:32] or "Custom"
    background = _clean_image_path(data.get("background"))
    icons_in = data.get("icons")
    icons: dict[str, str] = {}
    if icons_in is not None:
        if not isinstance(icons_in, dict):
            raise ValueError("invalid icons payload")
        if len(icons_in) > _MAX_ICONS:
            raise ValueError("too many icons")
        for key, value in icons_in.items():
            icon = str(key or "").strip().lower()
            if not _ICON_NAME.match(icon):
                raise ValueError(f"invalid icon name: {key!r}")
            path = _clean_image_path(value)
            if path:
                icons[icon] = path
    return {"id": "custom", "name": name, "colors": colors, "background": background, "icons": icons}


def load_custom_theme(path: str | Path | None = None) -> dict:
    target = Path(path) if path else theme_path()
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
        return validate_theme(raw)
    except (OSError, ValueError):
        return {}


def save_custom_theme(data: dict, path: str | Path | None = None) -> dict:
    theme = validate_theme(data)
    target = Path(path) if path else theme_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(theme, ensure_ascii=False, indent=1), encoding="utf-8")
    return theme


def export_theme(data: dict | None, path: str | Path) -> str:
    theme = validate_theme(data) if data else default_theme()
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(theme, ensure_ascii=False, indent=1), encoding="utf-8")
    return str(target)


def import_theme(path: str | Path) -> dict:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise ValueError(f"unreadable theme file: {err}") from err
    return validate_theme(raw)
