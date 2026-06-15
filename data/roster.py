"""Presentacion de la plantilla de una partida (12 jugadores) para la UI."""
from __future__ import annotations

from typing import Any

from data.game import hero_visual, team_key, team_title
from services.i18n import tr
from services.paths import cache_dir

_TEAM_RGB = {0: (231, 160, 74), 1: (78, 144, 219)}  # Hidden King oro, Archmother azul


def avatar_uri(account_id: int, remote_url: str = "") -> str:
    """Archivo local del avatar si existe en la cache; si no, la URL remota."""
    try:
        target = cache_dir() / f"avatar-{int(account_id)}.img"
        if target.is_file() and target.stat().st_size > 0:
            return target.resolve().as_uri()
    except (OSError, ValueError):
        pass
    return remote_url or ""


def team_color(team: int) -> str:
    r, g, b = _TEAM_RGB.get(1 if int(team or 0) else 0, _TEAM_RGB[0])
    return f"#{r:02X}{g:02X}{b:02X}"


def _thousands(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.0f}".replace(",", ".")


def team_no(value: Any) -> int:
    text = str(value or "").strip().lower().replace(" ", "")
    if text in ("team0", "0", "0.0"):
        return 0
    if text in ("team1", "1", "1.0"):
        return 1
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return 0 if int(value) == 0 else 1
    return 1


def player_name(profile: dict | None, account_id: int, with_hero: str = "") -> str:
    """Nombre visible del jugador; si el perfil es privado, el numero de cuenta."""
    name = str((profile or {}).get("name") or "").strip()
    if not name and isinstance((profile or {}).get("personaname"), str):
        name = str(profile.get("personaname")).strip()
    if name:
        return name
    if account_id and int(account_id) > 0:
        return f"#{int(account_id)}"
    return tr("Jugador privado", "Private player")


def decorate_roster(
    rows: list[dict],
    profiles: dict[int, dict],
    heroes: dict[int, str] | None = None,
    me: int | None = None,
) -> list[dict]:
    """Filas de match_players -> fichas listas para QML, ordenadas por equipo y souls."""
    heroes = heroes or {}
    out = []
    for row in rows:
        account_id = int(row.get("account_id") or 0)
        profile = profiles.get(account_id) or {}
        hero_id = row.get("hero_id")
        hero_name = heroes.get(hero_id) or (f"Hero {hero_id}" if hero_id is not None else "?")
        visual = hero_visual(hero_name)
        team = team_no(row.get("team"))
        k = int(row.get("kills") or 0)
        d = int(row.get("deaths") or 0)
        a = int(row.get("assists") or 0)
        out.append({
            "accountId": account_id,
            "name": player_name(profile, account_id),
            "avatar": avatar_uri(account_id, str(profile.get("avatar_url") or "")),
            "heroId": int(hero_id) if hero_id is not None else -1,
            "heroName": hero_name,
            "heroArt": visual["art"],
            "heroIcon": visual["icon"],
            "accent": visual["accent"],
            "team": team,
            "teamKey": team_key(team),
            "teamTitle": team_title(team),
            "teamColor": team_color(team),
            "isMe": bool(me and account_id == int(me)),
            "kills": k,
            "deaths": d,
            "assists": a,
            "kdaText": f"{(k + a) / max(d, 1):.2f}",
            "soulsText": _thousands(row.get("net_worth")),
            "netWorth": int(row.get("net_worth") or 0),
        })
    out.sort(key=lambda p: (p["team"], -p["netWorth"], p["accountId"]))
    return out
