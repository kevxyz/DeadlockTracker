"""Aviso de actualizaciones: consulta la ultima release publicada en GitHub.

Configurable con la variable DEADLOCK_UPDATE_URL o el ajuste `update_url`.
Formato esperado: JSON con `tag_name`/`version`, `html_url`/`url` y `body`/`notes`
(la API de releases de GitHub ya cumple esto).
"""
from __future__ import annotations

import json
import logging
import os
import re
import urllib.request
from typing import Any

log = logging.getLogger("deadlock.updates")

DEFAULT_UPDATE_URL = "https://api.github.com/repos/kevxyz/DeadlockTracker/releases/latest"
_VERSION_RE = re.compile(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?")


def update_url(configured: str = "") -> str:
    """URL del canal de actualizaciones: entorno, ajuste guardado o repositorio."""
    env = os.environ.get("DEADLOCK_UPDATE_URL", "").strip()
    if env:
        return env
    return (configured or "").strip() or DEFAULT_UPDATE_URL


def parse_version(text: Any) -> tuple[int, ...]:
    """'v2.1.0' -> (2, 1, 0); texto sin numeros -> ()."""
    match = _VERSION_RE.search(str(text or ""))
    if not match:
        return ()
    return tuple(int(part or 0) for part in match.groups())


def is_newer(latest: Any, current: Any) -> bool:
    """True si `latest` es una version mayor que `current`."""
    a, b = parse_version(latest), parse_version(current)
    if not a or not b:
        return False
    size = max(len(a), len(b))
    a = a + (0,) * (size - len(a))
    b = b + (0,) * (size - len(b))
    return a > b


def _release_from(data: Any) -> dict:
    if not isinstance(data, dict):
        return {}
    latest = str(data.get("tag_name") or data.get("version") or data.get("name") or "").strip()
    url = str(data.get("html_url") or data.get("download_url") or data.get("url") or "").strip()
    notes = str(data.get("body") or data.get("notes") or "").strip()
    return {"latest": latest, "url": url, "notes": notes[:600]}


def check_update(current: str, url: str | None = None, timeout: float = 6.0) -> dict:
    """Consulta el canal y devuelve {available, latest, url, notes, error}."""
    target = url or update_url()
    result: dict[str, Any] = {"available": False, "latest": "", "url": "", "notes": "", "error": ""}
    if not target:
        result["error"] = "no update channel configured"
        return result
    try:
        req = urllib.request.Request(
            target,
            headers={
                "Accept": "application/vnd.github+json, application/json",
                "User-Agent": "deadlock-tracker/update-check",
            },
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read(400_000).decode("utf-8", "replace"))
    except Exception as err:  # noqa: BLE001 - sin red se informa y no se rompe nada
        log.info("comprobacion de actualizaciones fallida: %s", err)
        result["error"] = str(err)
        return result
    release = _release_from(data)
    if not release or not release["latest"]:
        result["error"] = "invalid release payload"
        return result
    result.update(release)
    result["available"] = is_newer(release["latest"], current)
    return result
