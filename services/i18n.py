"""Textos bilingues para el codigo Python (la UI QML usa qsTr + catalogo .qm).

Por defecto la app habla ingles; `set_language('es')` cambia a espanol.
"""
from __future__ import annotations

DEFAULT_LANGUAGE = "en"
_LANGUAGE = DEFAULT_LANGUAGE


def set_language(code: str | None) -> str:
    global _LANGUAGE
    _LANGUAGE = "es" if str(code or "").lower().startswith("es") else "en"
    return _LANGUAGE


def language() -> str:
    return _LANGUAGE


def tr(es: str, en: str) -> str:
    """Devuelve el texto en el idioma activo (ingles por defecto)."""
    return es if _LANGUAGE == "es" else en
