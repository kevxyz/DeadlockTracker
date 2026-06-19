"""Rutas de la app (funciona desde el repo y empaquetada con PyInstaller)."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _base_dir() -> Path:
    """Carpeta de la app: la del .exe si esta empaquetada, si no la del repo."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


APP_DIR = _base_dir()
_RES = Path(getattr(sys, "_MEIPASS", APP_DIR))
RES_DIR = _RES if (_RES / "ui" / "qml").is_dir() else APP_DIR
QML_DIR = RES_DIR / "ui" / "qml"
ASSETS_DIR = RES_DIR / "assets"


def find_db() -> Path:
    """Base de datos de la app: DEADLOCK_DB o la carpeta de datos del usuario.

    Nunca busca bases junto al .exe ni en carpetas superiores: una instalacion nueva
    arranca sin datos de nadie mas.
    """
    env = os.environ.get("DEADLOCK_DB")
    if env:
        return Path(env)
    return data_dir() / "deadlock.db"


def data_dir() -> Path:
    env = os.environ.get("DEADLOCK_DATA_DIR")
    base = Path(env) if env else Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "DeadlockTracker"
    base.mkdir(parents=True, exist_ok=True)
    return base


def cache_dir() -> Path:
    env = os.environ.get("DEADLOCK_CACHE_DIR")
    base = Path(env) if env else data_dir() / "cache"
    base.mkdir(parents=True, exist_ok=True)
    return base


def log_dir() -> Path:
    base = data_dir() / "logs"
    base.mkdir(parents=True, exist_ok=True)
    return base


def exports_dir() -> Path:
    env = os.environ.get("DEADLOCK_EXPORTS_DIR")
    base = Path(env) if env else Path.home() / "Documents" / "Deadlock Tracker"
    base.mkdir(parents=True, exist_ok=True)
    return base
