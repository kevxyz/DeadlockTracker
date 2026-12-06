"""Feed de notas de parche oficiales (deadlock-api /v2/patches) con cache en disco."""
from __future__ import annotations

from typing import Any

import deadlock_tracker as dt
from data.patches import PATCH_LIMIT, parse_feed
from services import cache

FEED_KEY = "patches-feed-v1"
FEED_TTL = 6 * 3600


def load_patches(limit: int = PATCH_LIMIT, force: bool = False) -> list[dict]:
    """Ultimos parches con cambios; cache de 6 h y copia vieja si falla la red."""
    items: Any = None if force else cache.get(FEED_KEY, FEED_TTL)
    if not isinstance(items, list):
        try:
            items = dt.http_get_json("/v2/patches")
        except Exception:
            stale = cache.get(FEED_KEY, 10**9)
            if isinstance(stale, list):
                items = stale
            else:
                raise
        else:
            if not isinstance(items, list):
                raise dt.ApiError("respuesta inesperada del feed de parches")
            cache.put(FEED_KEY, items)
    return parse_feed(items, limit=limit)
