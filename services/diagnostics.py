"""Diagnostico y registro de errores: excepciones al log y resumen copiable."""
from __future__ import annotations

import logging
import platform
import sys
import time
import traceback
from pathlib import Path
from typing import Any

from services import APP_VERSION, cache
from services.paths import data_dir, exports_dir, log_dir

log = logging.getLogger("deadlock.diagnostics")
LOG_TAIL_LINES = 30


def install_excepthook() -> None:
    """Registra excepciones no capturadas en el log (sin ocultar el error)."""
    previous = sys.excepthook

    def hook(exc_type, exc, tb):
        try:
            if not issubclass(exc_type, KeyboardInterrupt):
                log.error(
                    "excepcion no capturada:\n%s",
                    "".join(traceback.format_exception(exc_type, exc, tb)),
                )
        except Exception:  # noqa: BLE001 - nunca fallar dentro del hook
            pass
        previous(exc_type, exc, tb)

    sys.excepthook = hook


def log_tail(lines: int = LOG_TAIL_LINES) -> str:
    """Ultimas lineas del log de escritorio (vacio si aun no existe)."""
    path = log_dir() / "desktop.log"
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-lines:])


def _qt_version() -> str:
    try:
        import PySide6

        return str(PySide6.__version__)
    except Exception:  # noqa: BLE001
        return ""


def _screen_info() -> str:
    try:
        from PySide6.QtGui import QGuiApplication

        if QGuiApplication.instance() is None:
            return ""
        parts = []
        for screen in QGuiApplication.screens():
            g = screen.availableGeometry()
            parts.append(f"{screen.name()} {g.width()}x{g.height()} @{g.x()},{g.y()}")
        return "; ".join(parts)
    except Exception:  # noqa: BLE001
        return ""


def collect(app_vm: Any = None) -> str:
    """Resumen de diagnostico en texto plano (para copiar y compartir)."""
    lines = [
        f"Deadlock Tracker {APP_VERSION}",
        f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"SO: {platform.platform()}",
        f"Python: {sys.version.split()[0]}",
        f"Qt: {_qt_version()}",
        f"Empaquetado: {'si' if getattr(sys, 'frozen', False) else 'no'}",
        f"Datos: {data_dir()}",
        f"Exportaciones: {exports_dir()}",
        f"Cache: {cache.human_size(cache.size_bytes())}",
    ]
    screens = _screen_info()
    if screens:
        lines.append(f"Pantallas: {screens}")
    if app_vm is not None:
        try:
            lines.extend([
                f"Jugador: #{app_vm.player} (propio: #{app_vm.ownPlayer})",
                f"Idioma: {app_vm.language}",
                f"Base de datos: {app_vm.dbPathText}",
                f"Ultima sincronizacion: {app_vm.syncStatus}",
                f"Ventana: {app_vm.windowWidth}x{app_vm.windowHeight} en {app_vm.windowX},{app_vm.windowY}",
                f"Sincronizacion automatica: {'si' if app_vm.watchEnabled else 'no'} ({app_vm.watchInterval}s)",
            ])
        except Exception:  # noqa: BLE001
            pass
    tail = log_tail()
    lines.append("")
    lines.append(f"--- Ultimas {LOG_TAIL_LINES} lineas del log ---")
    lines.append(tail or "(sin registros)")
    return "\n".join(lines)
