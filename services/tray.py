"""Icono en la bandeja del sistema y notificaciones (Windows).

Si el sistema no ofrece bandeja (pruebas headless, sesiones remotas sin shell),
el controlador queda inactivo y la app sigue funcionando igual.
"""
from __future__ import annotations

import logging
from typing import Any, Callable

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from services.i18n import tr
from services.paths import RES_DIR

log = logging.getLogger("deadlock.tray")


class TrayController:
    """Envuelve QSystemTrayIcon: mostrar/ocultar, sincronizar, salir y avisos."""

    def __init__(
        self,
        qt_app: Any,
        root: Any,
        app_vm: Any,
        on_quit: Callable[[], None] | None = None,
    ):
        self._app = qt_app
        self._root = root
        self._vm = app_vm
        self._on_quit = on_quit
        self._tray: QSystemTrayIcon | None = None
        self._menu: QMenu | None = None
        self._overlay_action: Any = None
        self._show_overlay_action: Any = None
        self._overlay_shortcut = True
        try:
            if QSystemTrayIcon.isSystemTrayAvailable() and QSystemTrayIcon.supportsMessages():
                self._build()
            elif QSystemTrayIcon.isSystemTrayAvailable():
                self._build()
        except Exception as err:  # noqa: BLE001
            log.info("bandeja del sistema no disponible: %s", err)
            self._tray = None

    @property
    def available(self) -> bool:
        return self._tray is not None

    def _icon(self) -> QIcon:
        for name in ("app.ico", "diamond.svg"):
            path = RES_DIR / "assets" / "icons" / name
            if path.is_file():
                return QIcon(str(path))
        return QIcon()

    def _build(self) -> None:
        tray = QSystemTrayIcon(self._icon(), self._app)
        menu = QMenu()
        show_action = menu.addAction(tr("Abrir Deadlock Tracker", "Open Deadlock Tracker"))
        show_action.triggered.connect(self.show_window)
        sync_action = menu.addAction(tr("Sincronizar ahora", "Sync now"))
        sync_action.triggered.connect(self._vm.syncNow)
        if hasattr(self._vm, "overlayEnabled") and hasattr(self._vm, "setOverlayEnabled"):
            overlay_action = menu.addAction(tr("Overlay en vivo", "Live overlay"))
            overlay_action.setCheckable(True)
            overlay_action.setChecked(bool(self._vm.overlayEnabled))
            overlay_action.toggled.connect(self._vm.setOverlayEnabled)
            if hasattr(self._vm, "toggleOverlayHidden") and hasattr(self._vm, "overlayHidden"):
                show_overlay = menu.addAction(tr("Mostrar overlay (F8)", "Show overlay (F8)"))
                show_overlay.setCheckable(True)
                show_overlay.setChecked(not bool(self._vm.overlayHidden))
                show_overlay.toggled.connect(self._on_show_overlay_toggled)
                self._show_overlay_action = show_overlay
            menu.aboutToShow.connect(self._sync_overlay_action)
            self._overlay_action = overlay_action
        menu.addSeparator()
        quit_action = menu.addAction(tr("Salir", "Quit"))
        quit_action.triggered.connect(self.quit)
        tray.setContextMenu(menu)
        tray.setToolTip("Deadlock Tracker")
        tray.activated.connect(self._on_activated)
        tray.show()
        self._tray = tray
        self._menu = menu
        self._vm.setTrayAvailable(True)
        try:
            self._vm.newMatchesFound.connect(self._on_new_matches)
        except Exception:  # noqa: BLE001
            pass

    def _on_show_overlay_toggled(self, checked: bool) -> None:
        try:
            self._vm.setOverlayHidden(not bool(checked))
        except Exception as err:  # noqa: BLE001
            log.info("no se pudo cambiar la visibilidad del overlay: %s", err)

    def set_overlay_shortcut(self, registered: bool) -> None:
        """Ajusta la etiqueta de la accion segun si F8 se registro."""
        self._overlay_shortcut = bool(registered)
        if self._show_overlay_action is not None and not self._overlay_shortcut:
            self._show_overlay_action.setText(tr("Mostrar overlay", "Show overlay"))

    def _sync_overlay_action(self) -> None:
        if self._overlay_action is None:
            return
        try:
            value = bool(self._vm.overlayEnabled)
        except Exception:  # noqa: BLE001
            return
        self._overlay_action.blockSignals(True)
        self._overlay_action.setChecked(value)
        self._overlay_action.blockSignals(False)
        if self._show_overlay_action is not None:
            try:
                shown = not bool(self._vm.overlayHidden)
            except Exception:  # noqa: BLE001
                return
            self._show_overlay_action.blockSignals(True)
            self._show_overlay_action.setChecked(shown)
            self._show_overlay_action.blockSignals(False)

    def _on_activated(self, reason: Any) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_window()

    def _on_new_matches(self, new: int, total: int) -> None:
        if not self.available or new <= 0 or not self._vm.notifyNewMatches:
            return
        body = tr(
            f"{new} partida{'s' if new != 1 else ''} nueva{'s' if new != 1 else ''} · {total} guardadas.",
            f"{new} new match{'es' if new != 1 else ''} · {total} saved.",
        )
        self.notify("Deadlock Tracker", body)

    def notify(self, title: str, body: str) -> None:
        if self._tray is None:
            return
        try:
            self._tray.showMessage(title, body, self._icon(), 5000)
        except Exception as err:  # noqa: BLE001
            log.info("notificacion no disponible: %s", err)

    def show_window(self) -> None:
        try:
            if self._root.visibility() == self._root.Visibility.Minimized:
                self._root.showNormal()
            else:
                self._root.show()
            getattr(self._root, "raise")()
            self._root.requestActivate()
        except Exception as err:  # noqa: BLE001
            log.info("no se pudo mostrar la ventana: %s", err)

    def hide_window(self) -> None:
        try:
            self._root.hide()
        except Exception:  # noqa: BLE001
            pass

    def quit(self) -> None:
        if self._on_quit is not None:
            self._on_quit()
        else:
            self._app.quit()

    def dispose(self) -> None:
        if self._tray is not None:
            try:
                self._tray.hide()
                self._tray.setContextMenu(None)
                self._tray.deleteLater()
            except Exception:  # noqa: BLE001
                pass
            self._tray = None
