"""Exportacion del historial a CSV y JSON en la carpeta de exportaciones."""
from __future__ import annotations

import csv
import json
from datetime import datetime
from pathlib import Path

import deadlock_tracker as dt

from data import database
from data.game import queue_label
from services.paths import exports_dir

_COLUMNS = (
    ("Fecha", "start_time"),
    ("Match ID", "match_id"),
    ("Héroe", "hero"),
    ("Resultado", "result"),
    ("Modo", "mode"),
    ("Kills", "kills"),
    ("Muertes", "deaths"),
    ("Asistencias", "assists"),
    ("KDA", "kda"),
    ("Últimos golpes", "last_hits"),
    ("Negados", "denies"),
    ("Souls", "net_worth"),
    ("Duración (s)", "duration_s"),
    ("Nivel", "hero_level"),
    ("Abandonó", "abandoned"),
)


def _rows(db_path: str, account_id: int) -> list[dict]:
    conn = database.connect(db_path)
    try:
        rows = dt.load_matches(conn, account_id)
        names = dt.hero_names(conn)
    finally:
        conn.close()
    out = []
    for r in rows:
        won = r.get("won")
        out.append({
            "match_id": r.get("match_id"),
            "start_time": r.get("start_time"),
            "date": dt.fmt_ts(r.get("start_time")),
            "hero": names.get(r.get("hero_id"), f"Hero {r.get('hero_id')}"),
            "won": won,
            "result": "Victoria" if won else ("Derrota" if won is not None else "Sin resultado"),
            "mode": queue_label(r.get("game_mode"), r.get("match_mode")),
            "kills": r.get("kills") or 0,
            "deaths": r.get("deaths") or 0,
            "assists": r.get("assists") or 0,
            "kda": round(((r.get("kills") or 0) + (r.get("assists") or 0)) / max(r.get("deaths") or 0, 1), 2),
            "last_hits": r.get("last_hits") or 0,
            "denies": r.get("denies") or 0,
            "net_worth": r.get("net_worth") or 0,
            "duration_s": r.get("duration_s") or 0,
            "hero_level": r.get("hero_level") or 0,
            "abandoned": "sí" if (r.get("abandoned_time_s") or 0) > 0 else "no",
            "raw": r,
        })
    return out


def _target(folder: str | Path | None, account_id: int, ext: str) -> Path:
    base = Path(folder) if folder else exports_dir()
    base.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return base / f"deadlock_{account_id}_{stamp}.{ext}"


def match_summary(payload: dict) -> str:
    """Resumen corto de una partida para copiar y compartir en texto."""
    if not isinstance(payload, dict) or not payload:
        return ""
    lines = [
        f"{payload.get('resultText', '')} · {payload.get('heroName', '')} · {payload.get('modeLabel', '')}",
        f"{payload.get('dateText', '')} · {payload.get('durationText', '')}",
        f"KDA {payload.get('kills', 0)}/{payload.get('deaths', 0)}/{payload.get('assists', 0)}"
        f" ({payload.get('kdaText', '')}) · {payload.get('netWorthText', '')} souls",
    ]
    teams = payload.get("teams") if isinstance(payload.get("teams"), list) else []
    if teams:
        lines.append(" vs ".join(
            f"{t.get('title', '')} {t.get('kills', 0)}" for t in teams if isinstance(t, dict)
        ))
    lines.append("Deadlock Tracker")
    return "\n".join(lines)


def save_png(source: str, target: str | Path, max_width: int = 1600) -> str:
    """Copia una imagen (QImage/QPixmap o ruta file://) a PNG. Devuelve la ruta o ''."""
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QImage

    path = source
    if path.startswith("file:"):
        path = QUrl(path).toLocalFile()
    image = QImage(path)
    if image.isNull():
        return ""
    if image.width() > max_width:
        image = image.scaledToWidth(max_width, 1)
    out = Path(target)
    out.parent.mkdir(parents=True, exist_ok=True)
    return str(out) if image.save(str(out), "PNG") else ""


def export_csv(db_path: str, account_id: int, folder: str | Path | None = None) -> dict:
    rows = _rows(db_path, account_id)
    path = _target(folder, account_id, "csv")
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow([label for label, _ in _COLUMNS])
        for row in rows:
            writer.writerow([row[key] for _, key in _COLUMNS])
    return {"path": str(path), "count": len(rows)}


def export_json(db_path: str, account_id: int, folder: str | Path | None = None) -> dict:
    rows = _rows(db_path, account_id)
    path = _target(folder, account_id, "json")
    payload = {
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "account_id": account_id,
        "matches": rows,
    }
    with path.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
    return {"path": str(path), "count": len(rows)}
