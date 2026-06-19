"""Ajustes persistentes (QSettings en INI dentro de la carpeta de datos)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QSettings

from services.paths import data_dir


def _as_bool(value: Any, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


class AppSettings:
    """Envoltorio tipado de QSettings."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else data_dir() / "settings.ini"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._s = QSettings(str(self.path), QSettings.Format.IniFormat)

    def get_bool(self, key: str, default: bool = False) -> bool:
        return _as_bool(self._s.value(key, default), default)

    def get_int(self, key: str, default: int = 0) -> int:
        return _as_int(self._s.value(key, default), default)

    def get_str(self, key: str, default: str = "") -> str:
        value = self._s.value(key, default)
        return str(value) if value is not None else default

    def set(self, key: str, value: Any) -> None:
        self._s.setValue(key, value)

    def sync(self) -> None:
        self._s.sync()
