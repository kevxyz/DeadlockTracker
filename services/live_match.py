"""Deteccion de la partida en curso sin tocar el juego.

Dos fuentes, ambas externas y de solo lectura:

- El registro que Deadlock escribe con la opcion de lanzamiento ``-condebug``
  (``game/citadel/console.log``): da el ID de partida, el heroe y la fase.
- La API publica de deadlock-api.com: lista de partidas activas y transmision
  en vivo (roster completo) que sale del modo espectador.

No lee memoria, no inyecta codigo, no modifica archivos del juego, no lee la
pantalla y no envia entradas al juego.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import deadlock_tracker as dt

STEAM64_BASE = 76561197960265728
USER_AGENT = "deadlock-tracker/2.1 (overlay)"
ACTIVE_URL = "https://api.deadlock-api.com/v1/matches/active"
LIVE_QUERY_URL = "https://api.deadlock-api.com/v1/matches/demo/live/query"
PLAYING_TEAMS = (2, 3)
FULL_ROSTER = 12
MIN_PARTIAL_ROSTER = 8  # Street Brawl es 4v4 (8 jugadores)
LOG_TAIL_BYTES = 1_500_000
LOG_NAME = Path("game") / "citadel" / "console.log"
STALE_LOG_S = 900  # sin escrituras en el log: la partida abierta ya no existe
GAME_DIR_NAME = "Deadlock"

PLAYING_HEROES = "playing"

# ------------------------------------------------------------------ registro
_RE_AUTH = re.compile(r"AuthStatus \(steamid:(7656119\d{10})\)")
_RE_LOBBY_OPEN = re.compile(r"Lobby\s+(\d+)\s+for\s+Match\s+(\d+)\s+created", re.I)
_RE_LOBBY_CLOSED = re.compile(r"Lobby\s+\d+\s+for\s+Match\s+(\d+)\s+destroyed", re.I)
_RE_MAP = re.compile(r'\[Client\] Map:\s+"([^"]+)"', re.I)
_RE_STATE = re.compile(r"(?:ChangeGameState|OnGameStateChanged):\s+(\w+)\s+\((\d+)\)", re.I)
_RE_DISCONNECT = re.compile(r"\[Client\] Disconnecting from server:", re.I)
_RE_LOADED_HERO = re.compile(r"\[Server\] Loaded hero \d+/(hero_\w+)", re.I)
_RE_HERO_VMDL = re.compile(r"VMDL Camera Pose Success!.*models/heroes(?:_wip|_staging)?/(\w+)/", re.I)


@dataclass
class LogSnapshot:
    """Estado que deja el registro: partida abierta, heroe y fase."""

    match_id: int = 0
    hero_key: str = ""
    hero_locked: bool = False
    phase: str = ""
    map_name: str = ""
    account_id: int = 0
    in_match: bool = False


def normalize_hero_key(value: Any) -> str:
    """'hero_Inferno' / 'models/heroes/inferno/' -> 'inferno'."""
    key = str(value or "").strip().lower()
    if key.startswith("hero_"):
        key = key[len("hero_"):]
    key = re.sub(r"_v\d+$", "", key)
    return key


def hero_id_for_key(key: Any) -> int:
    """ID numerico del heroe a partir de la clave del registro (0 si no se sabe)."""
    norm = normalize_hero_key(key)
    if not norm:
        return 0
    try:
        from services import gallery

        heroes = gallery.heroes()
    except Exception:  # noqa: BLE001 - sin catalogo no se puede resolver
        return 0
    by_slug = {
        str(h.get("slug") or "").strip().lower(): int(h.get("id") or 0)
        for h in heroes
        if h.get("id")
    }
    if norm in by_slug:
        return by_slug[norm]
    # variantes de modelo: gigawatt_prisoner -> gigawatt
    matches = [hid for slug, hid in by_slug.items() if slug and (norm.startswith(slug) or slug.startswith(norm))]
    return matches[0] if len(matches) == 1 else 0


def _clear_match(state: LogSnapshot) -> None:
    state.match_id = 0
    state.hero_key = ""
    state.hero_locked = False
    state.in_match = False


def parse_console_line(state: LogSnapshot, line: str) -> None:
    """Procesa una linea del console.log de Deadlock (funcion pura)."""
    text = line.strip()
    if not text:
        return

    m = _RE_AUTH.search(text)
    if m:
        state.account_id = int(m.group(1)) - STEAM64_BASE

    m = _RE_LOBBY_OPEN.search(text)
    if m:
        state.match_id = int(m.group(2))
        state.hero_key = ""
        state.hero_locked = False
        state.in_match = False
        state.phase = "matchintro"
        return

    m = _RE_LOBBY_CLOSED.search(text)
    if m:
        if not state.match_id or state.match_id == int(m.group(1)):
            _clear_match(state)
            state.phase = "postgame"
        return

    m = _RE_MAP.search(text)
    if m:
        name = m.group(1).strip().lower()
        state.map_name = name
        if ("hideout" in name or name in ("dl_hideout", "hideout")) and state.match_id:
            _clear_match(state)
        return

    if _RE_DISCONNECT.search(text):
        if state.match_id:
            _clear_match(state)
        return

    m = _RE_STATE.search(text)
    if m:
        name = m.group(1).strip().lower()
        state_id = int(m.group(2) or 0)
        state.phase = name
        if state_id == 7 or name == "gameinprogress":
            state.in_match = True
        elif state_id == 4 or name == "matchintro":
            state.in_match = False
        elif state_id >= 8 or name.startswith("postgame") or name in ("end", "abandoned"):
            _clear_match(state)
            state.phase = "postgame"
        return

    if not state.match_id:
        return

    m = _RE_LOADED_HERO.search(text)
    if m:
        key = normalize_hero_key(m.group(1))
        if key:
            state.hero_key = key
            state.hero_locked = True
        return

    m = _RE_HERO_VMDL.search(text)
    if m and not state.hero_locked:
        key = normalize_hero_key(m.group(1))
        if key:
            state.hero_key = key


# --------------------------------------------------------------- rutas del log
def _steam_roots() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("DEADLOCK_STEAM_DIR", "").strip()
    if env:
        roots.append(Path(env))
    try:
        import winreg

        for hive, key in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
        ):
            try:
                with winreg.OpenKey(hive, key) as handle:
                    for value in ("SteamPath", "InstallPath"):
                        try:
                            path = winreg.QueryValueEx(handle, value)[0]
                        except OSError:
                            continue
                        if path:
                            roots.append(Path(str(path)))
            except OSError:
                continue
    except Exception:  # noqa: BLE001 - fuera de Windows no hay registro
        pass
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if base:
            roots.append(Path(base) / "Steam")
    if sys.platform != "win32":
        roots.append(Path.home() / ".steam" / "steam")
    return roots


def _library_folders(steam_root: Path) -> list[Path]:
    libs: list[Path] = [steam_root]
    vdf = steam_root / "steamapps" / "libraryfolders.vdf"
    try:
        text = vdf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return libs
    for raw in re.findall(r'"path"\s+"([^"]+)"', text):
        path = Path(raw.replace("\\\\", "\\"))
        if path not in libs:
            libs.append(path)
    return libs


def console_log_candidates() -> list[Path]:
    """Rutas donde puede estar el console.log de Deadlock (la primera es la preferida)."""
    env = os.environ.get("DEADLOCK_CONSOLE_LOG", "").strip()
    if env:
        return [Path(env)]
    out: list[Path] = []
    seen: set[str] = set()
    for root in _steam_roots():
        for lib in _library_folders(root):
            path = lib / "steamapps" / "common" / GAME_DIR_NAME / LOG_NAME
            key = str(path).lower()
            if key not in seen:
                seen.add(key)
                out.append(path)
    return out


def find_console_log() -> Path | None:
    """Primer console.log existente; None si Deadlock no lo esta escribiendo."""
    for path in console_log_candidates():
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def console_log_hint() -> str:
    """Ruta que se muestra en Ajustes aunque el archivo aun no exista."""
    candidates = console_log_candidates()
    return str(candidates[0]) if candidates else str(LOG_NAME)


class ConsoleLogTailer:
    """Lee solo lo nuevo del console.log (con relectura inicial del final)."""

    def __init__(self, path: str | Path | None = None, resync_bytes: int = LOG_TAIL_BYTES):
        self._path: Path | None = Path(path) if path else None
        self._offset = 0
        self._ready = False
        self._snapshot = LogSnapshot()
        self._resync_bytes = max(0, int(resync_bytes))

    @property
    def path(self) -> Path | None:
        return self._path

    @property
    def snapshot(self) -> LogSnapshot:
        return self._snapshot

    def reset(self) -> None:
        self._offset = 0
        self._ready = False
        self._snapshot = LogSnapshot()

    def poll(self) -> LogSnapshot:
        if self._path is None:
            found = find_console_log()
            if found is None:
                return self._snapshot
            self._path = found
        try:
            info = self._path.stat()
            size = info.st_size
            mtime = info.st_mtime
        except OSError:
            return self._snapshot
        if not self._ready or size < self._offset:
            if time.time() - mtime > STALE_LOG_S:
                # partida vieja: no se resucita un lobby abierto de una sesion pasada
                self._snapshot = LogSnapshot()
                self._offset = size
                self._ready = True
                return self._snapshot
            state = LogSnapshot()
            try:
                with self._path.open("rb") as handle:
                    handle.seek(max(0, size - self._resync_bytes))
                    chunk = handle.read()
            except OSError:
                return self._snapshot
            text = chunk.decode("utf-8", "replace")
            if size > len(chunk):
                newline = text.find("\n")
                text = text[newline + 1:] if newline >= 0 else ""
            for line in text.splitlines():
                parse_console_line(state, line)
            self._offset = size
            self._ready = True
            self._snapshot = state
        elif size > self._offset:
            try:
                with self._path.open("rb") as handle:
                    handle.seek(self._offset)
                    chunk = handle.read()
            except OSError:
                return self._snapshot
            self._offset += len(chunk)
            for line in chunk.decode("utf-8", "replace").splitlines():
                parse_console_line(self._snapshot, line)
        if self._snapshot.match_id and time.time() - mtime > STALE_LOG_S:
            _clear_match(self._snapshot)
        return self._snapshot


# ------------------------------------------------------------------ API publica
def _int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _dedupe(values: list[int]) -> list[int]:
    out: list[int] = []
    for value in values:
        if value and value not in out:
            out.append(value)
    return out


def normalize_active_players(raw: Any) -> list[dict]:
    """Filas de /v1/matches/active -> mismos campos que da la transmision."""
    out: list[dict] = []
    if not isinstance(raw, list):
        return out
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        hero_id = _int_or_none(entry.get("hero_id")) or 0
        team = _int_or_none(entry.get("team"))
        account_id = _int_or_none(entry.get("account_id")) or 0
        if hero_id <= 0 or team is None:
            continue
        out.append({
            "account_id": account_id,
            "team": team,
            "hero_id": hero_id,
            "net_worth": 0,
            "owned_item_ids": None,
        })
    return out


def find_active_match(account_id: int, fetch: Any = None) -> dict | None:
    """Busca la partida activa del jugador en la lista publica (top 200 del modo espectador)."""
    account = int(account_id or 0)
    if account <= 0:
        return None
    try:
        if fetch is None:
            data = dt.http_get_json(
                "/v1/matches/active", {"account_ids": str(account)}, retries=1, timeout=15
            )
        else:
            data = fetch("/v1/matches/active", {"account_ids": str(account)})
    except Exception:  # noqa: BLE001 - sin red o sin partida se informa "no encontrada"
        return None
    if not isinstance(data, list):
        return None
    for entry in data:
        if not isinstance(entry, dict):
            continue
        players = normalize_active_players(entry.get("players"))
        if not any(p["account_id"] == account for p in players):
            continue
        match_id = _int_or_none(entry.get("match_id")) or 0
        if match_id <= 0:
            continue
        return {"match_id": match_id, "players": players, "source": "active"}
    return None


_PLAYER_COLUMNS = (
    "m_unEconAccountID",
    "m_PlayerDataGlobal__m_nHeroID",
    "m_PlayerDataGlobal__m_iGoldNetWorth",
    "m_PlayerDataGlobal__m_iAPNetWorth",
    "m_PlayerDataGlobal__m_iGold",
    "m_PlayerDataGlobal__m_vecUpgrades",
)
LIVE_QUERY = (
    'SELECT tick, entity_index, "m_iTeamNum", '
    + ", ".join(f'"{name}"' for name in _PLAYER_COLUMNS)
    + " FROM CCitadelPlayerController"
)


def parse_item_id(value: Any) -> int | None:
    """Elemento de m_vecUpgrades (hex little-endian de 64 bits) -> id de tienda."""
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            number = int.from_bytes(bytes.fromhex(text), "little")
        except ValueError:
            return None
    else:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
    item_id = number & 0xFFFFFFFF
    return item_id or None


def parse_item_ids(values: Any) -> list[int] | None:
    """IDs comprados; None si el tick no trae el vector (desconocido)."""
    if values is None or not isinstance(values, (list, tuple)):
        return None
    out: list[int] = []
    for value in values:
        item_id = parse_item_id(value)
        if item_id is not None:
            out.append(item_id)
        elif value not in (0, "0000000000000000", "00000000"):
            return None
    return out


def _player_from_row(row: dict) -> dict | None:
    if not isinstance(row, dict):
        return None
    team = _int_or_none(row.get("m_iTeamNum")) or 0
    hero_id = _int_or_none(row.get("m_PlayerDataGlobal__m_nHeroID")) or 0
    if team not in PLAYING_TEAMS or hero_id <= 0:
        return None
    account_id = _int_or_none(row.get("m_unEconAccountID")) or 0
    net_worth = (_int_or_none(row.get("m_PlayerDataGlobal__m_iGoldNetWorth")) or 0) + (
        _int_or_none(row.get("m_PlayerDataGlobal__m_iAPNetWorth")) or 0
    )
    return {
        "account_id": account_id,
        "team": team,
        "hero_id": hero_id,
        "net_worth": net_worth,
        "gold": _int_or_none(row.get("m_PlayerDataGlobal__m_iGold")),
        "owned_item_ids": parse_item_ids(row.get("m_PlayerDataGlobal__m_vecUpgrades")),
    }


def _roster_from_ticks(match_id: int, ticks: dict[int, dict[int, dict]]) -> dict | None:
    for tick in sorted(ticks, reverse=True):
        bucket = ticks[tick]
        if len(bucket) >= MIN_PARTIAL_ROSTER:
            return {"match_id": match_id, "players": list(bucket.values()), "source": "live"}
    return None


def fetch_live_roster(match_id: int, timeout: float = 60.0) -> dict | None:
    """Roster completo desde la transmision publica (SSE) de la API.

    Devuelve jugadores del tick mas avanzado con roster utilizable; None si la
    transmision no arranca a tiempo. No usa datos privados del cliente.
    """
    mid = int(match_id or 0)
    if mid <= 0:
        return None
    limit = max(5.0, float(timeout))
    deadline = time.monotonic() + limit
    url = LIVE_QUERY_URL + "?" + urllib.parse.urlencode({"match_id": mid, "query": LIVE_QUERY})
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "text/event-stream"}
    )
    ticks: dict[int, dict[int, dict]] = {}
    event = "message"
    data: list[str] = []
    try:
        with urllib.request.urlopen(request, timeout=min(limit, 25.0)) as response:
            for raw in response:
                if time.monotonic() >= deadline:
                    break
                line = raw.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith(":"):
                    continue
                if line.startswith("event:"):
                    event = line[6:].strip()
                    continue
                if line.startswith("data:"):
                    data.append(line[5:].lstrip())
                    continue
                if line != "":
                    continue
                payload: Any = None
                if data and event in ("message", ""):
                    try:
                        payload = json.loads("\n".join(data))
                    except ValueError:
                        payload = None
                if event in ("end", "error"):
                    break
                if isinstance(payload, dict) and payload.get("tick") is not None:
                    tick = _int_or_none(payload.get("tick"))
                    entity = _int_or_none(payload.get("entity_index"))
                    player = _player_from_row(payload)
                    if tick is not None and tick >= 0 and entity is not None and player is not None:
                        bucket = ticks.setdefault(tick, {})
                        bucket[entity] = player
                        if len(bucket) >= FULL_ROSTER:
                            return {
                                "match_id": mid,
                                "players": list(bucket.values()),
                                "source": "live",
                            }
                event = "message"
                data = []
    except Exception:  # noqa: BLE001 - timeout, relay caido o sin red: se reintenta luego
        pass
    return _roster_from_ticks(mid, ticks)


def build_context(players: Any, account_id: int = 0, fallback_hero_id: int = 0) -> dict | None:
    """Roster -> heroe propio, aliados y equipo enemigo (funcion pura)."""
    clean: list[dict] = []
    seen_accounts: set[int] = set()
    for player in players or []:
        if not isinstance(player, dict):
            continue
        hero_id = _int_or_none(player.get("hero_id")) or 0
        team = _int_or_none(player.get("team"))
        if hero_id <= 0 or team is None:
            continue
        acc = _int_or_none(player.get("account_id")) or 0
        if acc > 0 and acc in seen_accounts:
            continue
        if acc > 0:
            seen_accounts.add(acc)
        clean.append({**player, "hero_id": hero_id, "team": team, "account_id": acc})
    if not clean:
        return None
    me = None
    account = int(account_id or 0)
    if account > 0:
        me = next((p for p in clean if p["account_id"] == account), None)
    if me is None and fallback_hero_id:
        me = next((p for p in clean if p["hero_id"] == int(fallback_hero_id)), None)
    if me is None:
        return None
    allies = _dedupe([p["hero_id"] for p in clean if p["team"] == me["team"] and p is not me])
    enemies = _dedupe([p["hero_id"] for p in clean if p["team"] != me["team"]])
    if not enemies or not me["hero_id"]:
        return None
    owned = me.get("owned_item_ids")
    return {
        "hero_id": int(me["hero_id"]),
        "team": int(me["team"]),
        "allies": allies,
        "enemies": enemies,
        "owned_item_ids": [int(i) for i in owned] if isinstance(owned, list) else [],
        "player_count": len(clean),
    }


def resolve_match(
    match_id: int = 0,
    account_id: int = 0,
    fallback_hero_id: int = 0,
    timeout: float = 60.0,
) -> dict | None:
    """Contexto de la partida en curso: transmision en vivo o lista de activas."""
    mid = int(match_id or 0)
    roster: dict | None = None
    if mid > 0:
        roster = fetch_live_roster(mid, timeout=timeout)
        if roster is None:
            active = find_active_match(account_id)
            if active and int(active.get("match_id") or 0) == mid:
                roster = active
    else:
        roster = find_active_match(account_id)
    if roster is None:
        return None
    context = build_context(roster.get("players"), account_id, fallback_hero_id)
    if context is None:
        return None
    context["match_id"] = int(roster.get("match_id") or 0)
    context["source"] = str(roster.get("source") or "")
    return context
