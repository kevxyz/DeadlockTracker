"""Viewmodel de Ajustes: cache, exportaciones y carpeta de salida."""
from __future__ import annotations

import logging
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from services import cache, diagnostics, export_service
from services.i18n import tr
from services.paths import exports_dir, log_dir
from viewmodels.app_vm import AppVM

log = logging.getLogger("deadlock.settings")


class SettingsVM(QObject):
    changed = Signal()

    def __init__(self, app: AppVM, parent: QObject | None = None):
        super().__init__(parent)
        self._app = app
        self._busy = False
        self._cache_text = cache.human_size(cache.size_bytes())
        app.languageChanged.connect(self.refresh)

    # ------------------------------------------------------------- propiedades
    @Property(str, notify=changed)
    def cacheText(self) -> str:
        return self._cache_text

    @Property(str, notify=changed)
    def exportsPath(self) -> str:
        return str(exports_dir())

    @Property(bool, notify=changed)
    def busy(self) -> bool:
        return self._busy

    # ------------------------------------------------------------------ acciones
    @Slot()
    def refresh(self) -> None:
        self._cache_text = cache.human_size(cache.size_bytes())
        self.changed.emit()

    @Slot()
    def copyDiagnostics(self) -> None:
        """Copia version, sistema, rutas y ultimas lineas del log al portapapeles."""
        text = diagnostics.collect(self._app)
        try:
            clipboard = QGuiApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(text)
        except Exception as err:  # noqa: BLE001
            log.warning("no se pudo copiar el diagnostico: %s", err)
            self._app.toastRequested.emit(
                tr("No se pudo copiar el diagnóstico.", "Could not copy diagnostics."), "error"
            )
            return
        self._app.toastRequested.emit(
            tr("Diagnóstico copiado al portapapeles.", "Diagnostics copied to clipboard."), "ok"
        )

    @Slot()
    def openLogsFolder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_dir())))

    @Slot()
    def clearCache(self) -> None:
        removed = cache.clear()
        self._cache_text = cache.human_size(cache.size_bytes())
        self.changed.emit()
        self._app.toastRequested.emit(
            tr(f"Caché borrada: {removed} archivo(s).", f"Cache cleared: {removed} file(s)."), "ok"
        )

    @Slot()
    def pruneCache(self) -> None:
        """Limpia la cache mas vieja si supera el limite (100 MB)."""
        removed = cache.prune()
        self.refresh()
        if removed:
            self._app.toastRequested.emit(
                tr(f"Caché antiguada eliminada: {removed} archivo(s).",
                   f"Old cache removed: {removed} file(s)."), "ok"
            )

    @Slot()
    def exportCsv(self) -> None:
        self._export("csv")

    @Slot()
    def exportJson(self) -> None:
        self._export("json")

    @Slot()
    def openExportsFolder(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.exportsPath))

    # ------------------------------------------------------------------ internos
    def _export(self, kind: str) -> None:
        player = self._app.player
        if not player:
            self._app.toastRequested.emit(
                tr("No hay jugador activo para exportar.", "There is no active player to export."), "error"
            )
            return
        if self._busy:
            return
        self._busy = True
        self.changed.emit()
        fn = export_service.export_csv if kind == "csv" else export_service.export_json

        def done(result: Any) -> None:
            self._busy = False
            self.changed.emit()
            if isinstance(result, dict):
                count, path = result.get("count", 0), result.get("path", "")
                self._app.toastRequested.emit(
                    tr(f"Exportadas {count} partidas a {path}", f"Exported {count} matches to {path}"), "ok"
                )

        def failed(err: Any) -> None:
            self._busy = False
            self.changed.emit()
            self._app.toastRequested.emit(
                tr(f"No se pudo exportar: {getattr(err, 'message', err)}",
                   f"Could not export: {getattr(err, 'message', err)}"), "error"
            )

        self._app.runner().submit(fn, str(self._app.db_path()), int(player), on_done=done, on_error=failed)
