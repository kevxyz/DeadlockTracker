"""Atajo global de teclado (F8) para mostrar u ocultar el overlay.

Solo Windows. Usa RegisterHotKey del propio sistema sobre la ventana principal
de la app y escucha WM_HOTKEY con un filtro de eventos nativos de Qt. No envia
entradas al juego ni toca su proceso: es un atajo global de Windows.
"""
from __future__ import annotations

import ctypes
import logging
import sys
from typing import Any

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal

log = logging.getLogger("deadlock.hotkey")

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000
VK_F8 = 0x77
HOTKEY_ID = 0x4C44  # "LD"


class _HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, hotkey_id: int, callback: Any) -> None:
        super().__init__()
        self._id = int(hotkey_id)
        self._callback = callback

    def nativeEventFilter(self, event_type: Any, message: Any) -> tuple[bool, int]:
        try:
            kind = bytes(event_type) if not isinstance(event_type, (bytes, bytearray)) else event_type
            if kind in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                import ctypes.wintypes

                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and int(msg.wParam) == self._id:
                    self._callback()
                    return True, 0
        except Exception as err:  # noqa: BLE001 - el filtro nunca rompe la app
            log.info("fallo al leer el atajo global: %s", err)
        return False, 0


class GlobalHotkey(QObject):
    """Registra F8 como atajo global mientras la app esta abierta."""

    activated = Signal()

    def __init__(self, parent: QObject | None = None, virtual_key: int = VK_F8) -> None:
        super().__init__(parent)
        self._virtual_key = int(virtual_key)
        self._hwnd: int | None = None
        self._filter: _HotkeyFilter | None = None
        self._app: Any = None

    @property
    def registered(self) -> bool:
        return self._hwnd is not None

    def install(self, window_id: Any) -> bool:
        """Registra el atajo sobre el HWND de una ventana Qt ya creada."""
        if self._hwnd is not None:
            return True
        if sys.platform != "win32":
            return False
        try:
            hwnd = int(window_id)
        except (TypeError, ValueError):
            return False
        if hwnd <= 0:
            return False
        try:
            from PySide6.QtWidgets import QApplication

            self._app = QApplication.instance()
            if self._app is None:
                return False
            user32 = ctypes.windll.user32
            if not user32.RegisterHotKey(ctypes.c_void_p(hwnd), HOTKEY_ID, MOD_NOREPEAT, self._virtual_key):
                error = ctypes.GetLastError()
                log.info("no se pudo registrar F8 (error %s); usa el interruptor de Ajustes", error)
                return False
            self._hwnd = hwnd
            self._filter = _HotkeyFilter(HOTKEY_ID, self.activated.emit)
            self._app.installNativeEventFilter(self._filter)
            log.info("atajo global F8 registrado")
            return True
        except Exception as err:  # noqa: BLE001 - sin atajo la app sigue igual
            log.info("no se pudo registrar el atajo F8: %s", err)
            return False

    def dispose(self) -> None:
        if self._filter is not None and self._app is not None:
            try:
                self._app.removeNativeEventFilter(self._filter)
            except Exception:  # noqa: BLE001
                pass
        self._filter = None
        if self._hwnd is not None:
            try:
                ctypes.windll.user32.UnregisterHotKey(ctypes.c_void_p(self._hwnd), HOTKEY_ID)
            except Exception:  # noqa: BLE001
                pass
        self._hwnd = None
