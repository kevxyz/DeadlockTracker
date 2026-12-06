"""Lectura de las notas de parche oficiales: cambios por heroe y su direccion.

El texto llega en HTML desde el feed de deadlock-api (`/v2/patches`: Steam News y
foro oficial). Aqui se limpia, se separa por heroe y se clasifica cada linea en
buff, nerf, ajuste o arreglo con reglas simples sobre el texto en ingles.
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime
from functools import lru_cache
from typing import Any

from data.game import hero_visual
from services.paths import ASSETS_DIR

PATCH_LIMIT = 5

_PARA_RE = re.compile(r"<(p|li)[^>]*>(.*?)</\1>", re.S | re.I)
_BR_RE = re.compile(r"<br\s*/?>", re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_DATE_SUFFIX_RE = re.compile(r"\s*[-\u2013\u2014]\s*\d{1,2}[-/]\d{1,2}[-/]\d{4}\s*$")
_FIX_RE = re.compile(r"\bfix(?:ed|es)?\b", re.I)
_UP_RE = re.compile(r"\b(increased|raised|higher|more|longer|faster|buffed)\b")
_DOWN_RE = re.compile(r"\b(reduced|decreased|lowered|less|shorter|slower|nerfed)\b")
_HARM_RE = re.compile(r"\b(no longer|can no longer|removed|removes|disables)\b")
_BENEFIT_RE = re.compile(
    r"\b(now grants|now applies|now also|can now|now deals|now does|now has|now procs|"
    r"now reflects|now deflects|now pierces|now stacks|now scales|now spawns|added)\b"
)
# propiedades donde un numero mas bajo es mejor para el jugador
_LOWER_BETTER = (
    "cooldown", "cost", "cast time", "channel time", "windup", "wind-up",
    "reload", "delay", "respawn", "penalty", "damage taken",
)

KIND_BUFF = "buff"
KIND_NERF = "nerf"
KIND_ADJUST = "adjust"
KIND_FIX = "fix"


def classify_change(text: str) -> str:
    """Devuelve 'buff', 'nerf', 'adjust' o 'fix' para una linea de cambio."""
    low = str(text or "").strip().lower()
    if not low:
        return KIND_ADJUST
    if _FIX_RE.search(low):
        return KIND_FIX
    # "no longer" es una perdida: se quita antes de buscar "longer" (que suma como buff)
    harm = bool(_HARM_RE.search(low))
    cleaned = _HARM_RE.sub(" ", low)
    score = 0
    for pattern, sign in ((_UP_RE, 1), (_DOWN_RE, -1)):
        for match in pattern.finditer(cleaned):
            before = cleaned[max(0, match.start() - 48):match.start()]
            metric = " ".join(before.split()[-5:])
            effective = -sign if any(word in metric for word in _LOWER_BETTER) else sign
            score += effective
    if harm:
        score -= 1
    if score > 0:
        return KIND_BUFF
    if score < 0:
        return KIND_NERF
    if _BENEFIT_RE.search(cleaned):
        return KIND_BUFF
    return KIND_ADJUST


@lru_cache(maxsize=1)
def _hero_lookup() -> dict[str, str]:
    """Nombre en minusculas o clave -> nombre canonico del heroe (acentos.json)."""
    out: dict[str, str] = {}
    try:
        data = json.loads((ASSETS_DIR / "heroes" / "acentos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    if isinstance(data, dict):
        for key, info in data.items():
            name = str((info or {}).get("nombre") or key).strip()
            if not name:
                continue
            out.setdefault(name.lower(), name)
            out.setdefault(str(key).replace("-", " ").lower(), name)
    out.setdefault("doorman", "Doorman")
    out.setdefault("the doorman", "The Doorman")
    return out


def _paragraphs(content: str) -> list[str]:
    raw = str(content or "")
    parts = [body for _tag, body in _PARA_RE.findall(raw)]
    if not parts:
        parts = _BR_RE.split(raw)
    out: list[str] = []
    for part in parts:
        text = html.unescape(_TAG_RE.sub("", part)).replace("\xa0", " ").strip()
        if text:
            out.append(text)
    return out


def _split_hero(text: str) -> tuple[str, str]:
    """Separa 'Heroe: detalle' cuando el prefijo es un heroe conocido."""
    if ":" not in text:
        return "", text
    prefix, rest = text.split(":", 1)
    name = _hero_lookup().get(prefix.strip().lower(), "")
    if not name:
        return "", text
    return name, rest.strip().lstrip("-").strip()


def parse_changes(content: str) -> list[dict]:
    """Lineas de cambio del HTML de un parche: heroe (o vacio), texto y tipo."""
    out: list[dict] = []
    for line in _paragraphs(content):
        if not line.startswith("-") or line.startswith("--"):
            continue
        text = line.lstrip("-").strip()
        if not text or text.startswith("--") or text.lower().startswith("note:"):
            continue
        hero, detail = _split_hero(text)
        out.append({
            "hero": hero,
            "text": detail,
            "kind": classify_change(detail),
            "general": not hero,
        })
    return out


def _direction(buffs: int, nerfs: int, fixes: int) -> str:
    if buffs and nerfs:
        return "mixed"
    if buffs:
        return KIND_BUFF
    if nerfs:
        return KIND_NERF
    if fixes:
        return KIND_FIX
    return KIND_ADJUST


def _clean_title(title: str) -> str:
    return " ".join(str(title or "").split())


def _date_text(value: Any) -> str:
    raw = str(value or "")
    try:
        moment = datetime.strptime(raw[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return ""
    return moment.strftime("%d/%m/%Y")


def parse_patch(item: Any) -> dict | None:
    """Convierte una entrada del feed en un parche listo para la UI.

    Devuelve None si la entrada no tiene cambios (noticias, anuncios, etc.).
    """
    if not isinstance(item, dict):
        return None
    changes = parse_changes(str(item.get("content") or ""))
    if not changes:
        return None
    heroes: dict[str, dict] = {}
    general: list[dict] = []
    totals = {KIND_BUFF: 0, KIND_NERF: 0, KIND_ADJUST: 0, KIND_FIX: 0}
    for change in changes:
        kind = change["kind"]
        totals[kind] = totals.get(kind, 0) + 1
        if change["general"]:
            general.append({"text": change["text"], "kind": kind})
            continue
        name = change["hero"]
        entry = heroes.get(name)
        if entry is None:
            visual = hero_visual(name)
            entry = {
                "name": name,
                "key": visual["key"],
                "accent": visual["accent"],
                "art": visual["art"],
                "icon": visual["icon"],
                "buffs": 0,
                "nerfs": 0,
                "adjusts": 0,
                "fixes": 0,
                "changes": [],
            }
            heroes[name] = entry
        entry["changes"].append({"text": change["text"], "kind": kind})
        if kind == KIND_BUFF:
            entry["buffs"] += 1
        elif kind == KIND_NERF:
            entry["nerfs"] += 1
        elif kind == KIND_FIX:
            entry["fixes"] += 1
        else:
            entry["adjusts"] += 1

    rows: list[dict] = []
    for entry in heroes.values():
        entry["total"] = len(entry["changes"])
        entry["direction"] = _direction(entry["buffs"], entry["nerfs"], entry["fixes"])
        entry["tone"] = (
            "buff" if entry["direction"] == KIND_BUFF
            else "nerf" if entry["direction"] == KIND_NERF
            else "mixed" if entry["direction"] == "mixed"
            else "fix" if entry["direction"] == KIND_FIX
            else "adjust"
        )
        rows.append(entry)
    rows.sort(key=lambda h: (-h["total"], h["name"]))
    buff_heroes = [h for h in rows if h["direction"] == KIND_BUFF]
    nerf_heroes = [h for h in rows if h["direction"] == KIND_NERF]
    other_heroes = [h for h in rows if h["direction"] not in (KIND_BUFF, KIND_NERF)]

    title = _clean_title(item.get("title", ""))
    name = _DATE_SUFFIX_RE.sub("", title).strip() or title
    return {
        "title": title,
        "name": name,
        "dateText": _date_text(item.get("pub_date")),
        "dateISO": str(item.get("pub_date") or ""),
        "link": str(item.get("link") or ""),
        "source": str(item.get("source") or ""),
        "heroes": rows,
        "buffHeroes": buff_heroes,
        "nerfHeroes": nerf_heroes,
        "otherHeroes": other_heroes,
        "heroCount": len(rows),
        "buffs": totals[KIND_BUFF],
        "nerfs": totals[KIND_NERF],
        "adjusts": totals[KIND_ADJUST],
        "fixes": totals[KIND_FIX],
        "changeCount": len(changes),
        "generalCount": len(general),
        "generalChanges": general,
    }


def parse_feed(items: Any, limit: int = PATCH_LIMIT) -> list[dict]:
    """Ultimos parches con cambios, del mas nuevo al mas viejo."""
    rows = [it for it in (items or []) if isinstance(it, dict)]
    rows.sort(key=lambda it: str(it.get("pub_date") or ""), reverse=True)
    out: list[dict] = []
    try:
        top = max(1, int(limit))
    except (TypeError, ValueError):
        top = PATCH_LIMIT
    for item in rows:
        patch = parse_patch(item)
        if patch is None:
            continue
        out.append(patch)
        if len(out) >= top:
            break
    return out
