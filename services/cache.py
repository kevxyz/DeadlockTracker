"""Cache en disco con TTL para respuestas de la API (JSON)."""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any

from services.paths import cache_dir

log = logging.getLogger("deadlock.cache")


def _path(key: str) -> Path:
    safe = "".join(ch for ch in key if ch.isalnum() or ch in "_-")
    return cache_dir() / f"{safe}.json"


def get(key: str, ttl_s: float) -> Any | None:
    """Devuelve el valor cacheado si existe y no vencio; si no, None."""
    path = _path(key)
    try:
        if time.time() - path.stat().st_mtime > ttl_s:
            return None
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def put(key: str, value: Any) -> None:
    """Guarda un valor JSON de forma atomica; un fallo de disco no es fatal."""
    path = _path(key)
    tmp = path.with_suffix(".tmp")
    try:
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(value, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, path)
    except OSError as err:
        log.warning("no se pudo escribir cache %s: %s", path.name, err)
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def _asset_globs() -> list:
    base = cache_dir()
    return list(base.glob("*.json")) + list(base.glob("avatar-*.img")) + list(
        base.glob("item-*.img")
    ) + list(base.glob("rank-*.img"))


def clear() -> int:
    """Borra todos los archivos de cache (JSON, avatares, iconos y rangos). Devuelve cuantos borro."""
    removed = 0
    for path in _asset_globs():
        try:
            path.unlink()
            removed += 1
        except OSError:
            pass
    return removed


def size_bytes() -> int:
    total = 0
    for path in _asset_globs():
        try:
            total += path.stat().st_size
        except OSError:
            pass
    return total


def prune(max_bytes: int = 100 * 1024 * 1024) -> int:
    """Borra los archivos mas viejos de la cache hasta quedar por debajo de max_bytes."""
    entries: list[tuple[float, int, Path]] = []
    total = 0
    for path in _asset_globs():
        try:
            st = path.stat()
        except OSError:
            continue
        total += st.st_size
        entries.append((st.st_mtime, st.st_size, path))
    if total <= max_bytes:
        return 0
    removed = 0
    entries.sort(key=lambda item: item[0])
    for _mtime, size, path in entries:
        if total <= max_bytes:
            break
        try:
            path.unlink()
            removed += 1
            total -= size
        except OSError:
            pass
    return removed


def human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            return f"{num:.0f} {unit}" if unit == "B" else f"{num:.1f} {unit}"
        num /= 1024
    return f"{num:.1f} GB"
