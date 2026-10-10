"""Importacion de partidas desde JSON o CSV (respaldo o export de otro equipo)."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import deadlock_tracker as dt
from data import database

_CSV_COLUMNS = {
    "match id": "match_id",
    "héroe": "hero",
    "heroe": "hero",
    "hero": "hero",
    "resultado": "result",
    "result": "result",
    "kills": "kills",
    "muertes": "deaths",
    "deaths": "deaths",
    "asistencias": "assists",
    "assists": "assists",
    "últimos golpes": "last_hits",
    "ultimos golpes": "last_hits",
    "last_hits": "last_hits",
    "negados": "denies",
    "denies": "denies",
    "souls": "net_worth",
    "net_worth": "net_worth",
    "duración (s)": "duration_s",
    "duracion (s)": "duration_s",
    "duration_s": "duration_s",
    "nivel": "hero_level",
    "hero_level": "hero_level",
    "abandonó": "abandoned",
    "abandono": "abandoned",
    "abandoned": "abandoned",
    "fecha": "date",
    "date": "date",
    "modo": "mode",
    "mode": "mode",
}


def _int(value: Any, default: int | None = None) -> int | None:
    if value is None or value == "":
        return default
    try:
        return int(float(str(value).replace(",", "").replace(".", "") if isinstance(value, str) and "." in value and "," in value else value))
    except (TypeError, ValueError):
        return default


def _match_row(raw: dict, account_id: int, heroes: dict[str, int]) -> dict | None:
    """Normaliza una fila de export JSON a columnas de la tabla matches."""
    if not isinstance(raw, dict):
        return None
    match_id = _int(raw.get("match_id"))
    if not match_id or match_id <= 0:
        return None
    hero_id = raw.get("hero_id")
    hero_id = _int(hero_id)
    if hero_id is None:
        hero_name = str(raw.get("hero") or raw.get("hero_name") or "").strip().lower()
        hero_id = heroes.get(hero_name)
    won = raw.get("won")
    if won is None and "result" in raw:
        res = str(raw.get("result") or "").strip().lower()
        if res in ("victoria", "win", "w"):
            won = 1
        elif res in ("derrota", "loss", "l"):
            won = 0
    if isinstance(won, str):
        won = 1 if won.strip().lower() in ("1", "true", "sí", "si", "yes", "victoria", "win") else 0
    row = {
        "account_id": account_id,
        "match_id": int(match_id),
        "hero_id": hero_id,
        "hero_level": _int(raw.get("hero_level"), 0),
        "start_time": _int(raw.get("start_time"), 0),
        "game_mode": _int(raw.get("game_mode"), 1),
        "match_mode": _int(raw.get("match_mode"), 4),
        "player_team": _int(raw.get("player_team"), 0),
        "match_result": _int(raw.get("match_result"), 0),
        "won": None if won is None else int(bool(won)),
        "kills": _int(raw.get("kills"), 0),
        "deaths": _int(raw.get("deaths"), 0),
        "assists": _int(raw.get("assists"), 0),
        "denies": _int(raw.get("denies"), 0),
        "last_hits": _int(raw.get("last_hits"), 0),
        "net_worth": _int(raw.get("net_worth"), 0),
        "duration_s": _int(raw.get("duration_s"), 0),
        "abandoned_time_s": _int(raw.get("abandoned_time_s"), 0),
    }
    if row["won"] is not None:
        row["match_result"] = row["player_team"] if row["won"] else 1 - row["player_team"]
    return row


def _hero_map(conn) -> dict[str, int]:
    return {str(name).strip().lower(): int(hid) for hid, name in dt.hero_names(conn).items()}


def _new_hero_id(conn, name: str) -> int:
    row = conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM heroes").fetchone()
    new_id = int(row[0])
    dt.save_heroes(conn, {new_id: name})
    return new_id


def import_json(db_path: str, path: str | Path, account_id: int | None = None) -> dict:
    """Importa un export JSON (formato de export_service o lista de partidas)."""
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        raise ValueError(f"unreadable JSON file: {err}") from err
    if isinstance(payload, dict) and isinstance(payload.get("matches"), list):
        items = payload["matches"]
        acc = account_id or _int(payload.get("account_id"))
    elif isinstance(payload, list):
        items = payload
        acc = account_id
    else:
        raise ValueError("invalid import payload")
    conn = database.connect(db_path)
    try:
        acc = int(acc) if acc else int(dt.default_player(conn) or database.player_account(conn) or 0)
        if acc <= 0:
            raise ValueError("no active player for import")
        heroes = _hero_map(conn)
        rows: list[dict] = []
        skipped = 0
        for item in items:
            raw = item.get("raw") if isinstance(item, dict) and isinstance(item.get("raw"), dict) else item
            row = _match_row(raw or {}, acc, heroes)
            if row is None:
                skipped += 1
                continue
            rows.append(row)
        saved = dt.save_matches(conn, rows) if rows else []
        return {"path": str(source), "count": len(rows), "skipped": skipped, "new": len(saved), "account_id": acc}
    finally:
        conn.close()


def import_csv(db_path: str, path: str | Path, account_id: int | None = None) -> dict:
    """Importa un CSV exportado por la app (columnas con cabecera)."""
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8-sig")
        reader = csv.DictReader(text.splitlines())
        records = list(reader)
    except (OSError, ValueError, csv.Error) as err:
        raise ValueError(f"unreadable CSV file: {err}") from err
    if not records:
        return {"path": str(source), "count": 0, "skipped": 0, "new": 0, "account_id": 0}
    conn = database.connect(db_path)
    try:
        acc = int(account_id) if account_id else int(dt.default_player(conn) or database.player_account(conn) or 0)
        if acc <= 0:
            raise ValueError("no active player for import")
        heroes = _hero_map(conn)
        rows: list[dict] = []
        skipped = 0
        for record in records:
            mapped: dict[str, Any] = {}
            for key, value in record.items():
                target = _CSV_COLUMNS.get(str(key or "").strip().lower())
                if target:
                    mapped[target] = value
            hero_name = str(mapped.get("hero") or "").strip()
            hero_id = heroes.get(hero_name.lower()) if hero_name else None
            if hero_name and hero_id is None:
                hero_id = _new_hero_id(conn, hero_name)
                heroes[hero_name.lower()] = hero_id
            start = None
            date_text = str(mapped.get("date") or "").strip()
            if date_text:
                for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M"):
                    try:
                        start = int(datetime.strptime(date_text, fmt).timestamp())
                        break
                    except ValueError:
                        continue
            mode_text = str(mapped.get("mode") or "").strip().lower()
            game_mode, match_mode = (1, 4)
            if "ranked" in mode_text or "clasif" in mode_text:
                game_mode, match_mode = (1, 4)
            elif "brawl" in mode_text or "pelea" in mode_text:
                game_mode, match_mode = (1, 3)
            abandoned = str(mapped.get("abandoned") or "").strip().lower() in ("sí", "si", "1", "true", "yes")
            raw = {
                "match_id": mapped.get("match_id"),
                "hero_id": hero_id,
                "start_time": start,
                "game_mode": game_mode,
                "match_mode": match_mode,
                "result": mapped.get("result"),
                "kills": mapped.get("kills"),
                "deaths": mapped.get("deaths"),
                "assists": mapped.get("assists"),
                "last_hits": mapped.get("last_hits"),
                "denies": mapped.get("denies"),
                "net_worth": mapped.get("net_worth"),
                "duration_s": mapped.get("duration_s"),
                "hero_level": mapped.get("hero_level"),
                "abandoned_time_s": 1 if abandoned else 0,
            }
            row = _match_row(raw, acc, heroes)
            if row is None:
                skipped += 1
                continue
            rows.append(row)
        saved = dt.save_matches(conn, rows) if rows else []
        return {"path": str(source), "count": len(rows), "skipped": skipped, "new": len(saved), "account_id": acc}
    finally:
        conn.close()
