"""Copias de seguridad de la base local (SQLite).

Crea copias consistentes con la API de backup de SQLite (incluye WAL), las lista,
las restaura y guarda una copia de seguridad previa antes de restaurar.
"""
from __future__ import annotations

import sqlite3
import time
from datetime import datetime
from pathlib import Path

from services.i18n import tr
from services.paths import data_dir

BACKUP_PREFIX = "deadlock-backup-"
KEEP_BACKUPS = 5
_REQUIRED_TABLE = "matches"


def backups_dir(folder: str | Path | None = None) -> Path:
    base = Path(folder) if folder else data_dir() / "backups"
    base.mkdir(parents=True, exist_ok=True)
    return base


def human_size(size: float) -> str:
    value = float(size or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{value:.1f} GB"


def _copy_db(source: Path, target: Path) -> None:
    """Copia consistente con la API de backup de SQLite."""
    src = sqlite3.connect(str(source), timeout=10)
    try:
        dst = sqlite3.connect(str(target), timeout=10)
        try:
            src.backup(dst)
            dst.commit()
        finally:
            dst.close()
    finally:
        src.close()


def validate_db(path: str | Path) -> bool:
    """Comprueba que el archivo sea una base SQLite con la tabla matches."""
    target = Path(path)
    if not target.is_file() or target.stat().st_size == 0:
        return False
    conn = None
    try:
        conn = sqlite3.connect(f"file:{target.as_posix()}?mode=ro", uri=True, timeout=5)
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (_REQUIRED_TABLE,)
        ).fetchone()
        if row is None:
            return False
        check = conn.execute("PRAGMA quick_check").fetchone()
        return bool(check and str(check[0]).lower() == "ok")
    except sqlite3.Error:
        return False
    finally:
        if conn is not None:
            conn.close()


def create_backup(db_path: str | Path, folder: str | Path | None = None) -> dict:
    """Crea una copia de seguridad de la base y devuelve sus datos."""
    source = Path(db_path)
    if not source.is_file():
        raise ValueError(tr("La base de datos no existe.", "The database does not exist."))
    base = backups_dir(folder)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = base / f"{BACKUP_PREFIX}{stamp}.db"
    counter = 1
    while target.exists():
        target = base / f"{BACKUP_PREFIX}{stamp}-{counter}.db"
        counter += 1
    _copy_db(source, target)
    if not validate_db(target):
        try:
            target.unlink()
        except OSError:
            pass
        raise ValueError(tr("La copia de seguridad no es válida.", "The backup is not valid."))
    size = target.stat().st_size
    return {
        "path": str(target),
        "name": target.name,
        "size": int(size),
        "sizeText": human_size(size),
        "createdAt": int(target.stat().st_mtime),
        "createdText": datetime.fromtimestamp(target.stat().st_mtime).strftime("%d/%m/%Y %H:%M"),
    }


def list_backups(folder: str | Path | None = None) -> list[dict]:
    """Copias de seguridad disponibles, de la más nueva a la más vieja."""
    base = backups_dir(folder)
    out = []
    for path in base.glob(f"{BACKUP_PREFIX}*.db"):
        try:
            stat = path.stat()
        except OSError:
            continue
        out.append({
            "path": str(path),
            "name": path.name,
            "size": int(stat.st_size),
            "sizeText": human_size(stat.st_size),
            "createdAt": int(stat.st_mtime),
            "createdText": datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M"),
        })
    out.sort(key=lambda item: (-item["createdAt"], item["name"]))
    return out


def prune_backups(folder: str | Path | None = None, keep: int = KEEP_BACKUPS) -> int:
    """Borra las copias más antiguas y conserva las `keep` más nuevas."""
    limit = max(0, int(keep))
    removed = 0
    for item in list_backups(folder)[limit:]:
        try:
            Path(item["path"]).unlink()
            removed += 1
        except OSError:
            pass
    return removed


def delete_backup(path: str | Path, folder: str | Path | None = None) -> bool:
    """Borra una copia concreta si está dentro de la carpeta de copias."""
    base = backups_dir(folder).resolve()
    target = Path(path).resolve()
    if target.parent != base or not target.is_file():
        return False
    try:
        target.unlink()
        return True
    except OSError:
        return False


def restore_backup(db_path: str | Path, backup_path: str | Path, folder: str | Path | None = None) -> dict:
    """Restaura una copia sobre la base activa (antes guarda una copia de seguridad)."""
    source_backup = Path(backup_path)
    if not validate_db(source_backup):
        raise ValueError(tr("La copia de seguridad no es válida.", "The backup is not valid."))
    target = Path(db_path)
    safety = create_backup(target, folder) if target.is_file() else None
    target.parent.mkdir(parents=True, exist_ok=True)
    _copy_db(source_backup, target)
    conn = sqlite3.connect(str(target), timeout=10)
    try:
        row = conn.execute("SELECT COUNT(*) FROM matches").fetchone()
        matches = int(row[0]) if row else 0
    finally:
        conn.close()
    prune_backups(folder, KEEP_BACKUPS)
    return {
        "path": str(target),
        "restoredFrom": source_backup.name,
        "safetyBackup": safety["path"] if safety else "",
        "matches": matches,
        "restoredAt": int(time.time()),
    }
