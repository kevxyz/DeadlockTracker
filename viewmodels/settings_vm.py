"""Viewmodel de Ajustes: cache, exportaciones y carpeta de salida."""
from __future__ import annotations

import logging
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication

from services import backup_service, cache, diagnostics, export_service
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
        self._backup_busy = False
        self._backups: list[dict] = []
        self._cache_text = cache.human_size(cache.size_bytes())
        self._reload_backups()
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

    @Property("QVariantList", notify=changed)
    def backups(self) -> list[dict]:
        return self._backups

    @Property(bool, notify=changed)
    def backupBusy(self) -> bool:
        return self._backup_busy

    # ------------------------------------------------------------------ acciones
    @Slot()
    def refresh(self) -> None:
        self._cache_text = cache.human_size(cache.size_bytes())
        self._reload_backups()
        self.changed.emit()

    @Slot()
    def createBackup(self) -> None:
        """Crea una copia de seguridad de la base local."""
        if self._backup_busy:
            return
        self._backup_busy = True
        self.changed.emit()

        def done(result: Any) -> None:
            self._backup_busy = False
            try:
                backup_service.prune_backups(keep=backup_service.KEEP_BACKUPS)
            except Exception:  # noqa: BLE001
                pass
            self.refresh()
            name = result.get("name", "") if isinstance(result, dict) else ""
            size = result.get("sizeText", "") if isinstance(result, dict) else ""
            self._app.toastRequested.emit(
                tr(f"Copia de seguridad creada: {name} ({size})",
                   f"Backup created: {name} ({size})"), "ok",
            )

        def failed(err: Any) -> None:
            self._backup_busy = False
            self.changed.emit()
            self._app.toastRequested.emit(
                tr(f"No se pudo crear la copia: {getattr(err, 'message', err)}",
                   f"Could not create the backup: {getattr(err, 'message', err)}"), "error",
            )

        self._app.runner().submit(
            backup_service.create_backup, str(self._app.db_path()), on_done=done, on_error=failed
        )

    @Slot(str)
    def restoreBackup(self, path: str) -> None:
        """Restaura una copia de seguridad elegida (guarda antes una copia de seguridad)."""
        source = str(path or "").strip()
        if not source or self._backup_busy:
            return
        self._backup_busy = True
        self.changed.emit()

        def done(result: Any) -> None:
            self._backup_busy = False
            self.refresh()
            try:
                self._app._bump_data()
            except Exception:  # noqa: BLE001
                pass
            count = result.get("matches", 0) if isinstance(result, dict) else 0
            self._app.toastRequested.emit(
                tr(f"Copia restaurada: {count} partidas.", f"Backup restored: {count} matches."), "ok"
            )

        def failed(err: Any) -> None:
            self._backup_busy = False
            self.changed.emit()
            self._app.toastRequested.emit(
                tr(f"No se pudo restaurar la copia: {getattr(err, 'message', err)}",
                   f"Could not restore the backup: {getattr(err, 'message', err)}"), "error",
            )

        self._app.runner().submit(
            backup_service.restore_backup, str(self._app.db_path()), source,
            on_done=done, on_error=failed,
        )

    @Slot(str)
    def deleteBackup(self, path: str) -> None:
        """Borra una copia de seguridad concreta."""
        removed = backup_service.delete_backup(str(path or ""))
        self.refresh()
        if removed:
            self._app.toastRequested.emit(
                tr("Copia de seguridad eliminada.", "Backup deleted."), "ok"
            )
        else:
            self._app.toastRequested.emit(
                tr("No se pudo eliminar la copia.", "Could not delete the backup."), "error"
            )

    def _reload_backups(self) -> None:
        try:
            self._backups = backup_service.list_backups()
        except Exception:  # noqa: BLE001 - la lista no bloquea los ajustes
            self._backups = []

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

    @Slot(str)
    def importFile(self, path: str) -> None:
        """Importa partidas desde un JSON o CSV elegido por el usuario."""
        from pathlib import Path

        from services import importer

        source = str(path or "").strip()
        if not source:
            return
        if self._busy:
            return
        self._busy = True
        self.changed.emit()
        ext = Path(source).suffix.lower()
        fn = importer.import_csv if ext == ".csv" else importer.import_json

        def done(result: Any) -> None:
            self._busy = False
            self.changed.emit()
            if isinstance(result, dict):
                count = int(result.get("count", 0))
                skipped = int(result.get("skipped", 0))
                self._app.toastRequested.emit(
                    tr(f"Importadas {count} partidas ({skipped} omitidas).",
                       f"Imported {count} matches ({skipped} skipped)."), "ok"
                )
                self._app._bump_data()

        def failed(err: Any) -> None:
            self._busy = False
            self.changed.emit()
            self._app.toastRequested.emit(
                tr(f"No se pudo importar: {getattr(err, 'message', err)}",
                   f"Could not import: {getattr(err, 'message', err)}"), "error"
            )

        self._app.runner().submit(fn, str(self._app.db_path()), source, on_done=done, on_error=failed)

    @Slot()
    def exportProfileHtml(self) -> None:
        """Exporta un perfil web HTML con las estadisticas del jugador."""
        from services import public_profile

        player = self._app.player
        if not player:
            self._app.toastRequested.emit(
                tr("No hay jugador activo para exportar.", "There is no active player to export."), "error"
            )
            return
        name = self._app.maskName(self._app.profileName)
        folder = str(exports_dir())

        def done(result: Any) -> None:
            if isinstance(result, dict) and result.get("path"):
                self._app.toastRequested.emit(
                    tr(f"Perfil web guardado en {result['path']}", f"Web profile saved to {result['path']}"), "ok"
                )

        def failed(err: Any) -> None:
            self._app.toastRequested.emit(
                tr(f"No se pudo exportar el perfil: {getattr(err, 'message', err)}",
                   f"Could not export the profile: {getattr(err, 'message', err)}"), "error"
            )

        self._app.runner().submit(
            public_profile.export_profile, str(self._app.db_path()), int(player), name, folder,
            on_done=done, on_error=failed,
        )

    @Slot(str)
    def importCustomTheme(self, path: str) -> None:
        self._app.importCustomTheme(path)

    @Slot(str)
    def exportCustomTheme(self, path: str) -> None:
        self._app.exportCustomTheme(path)

    @Slot(str, str)
    def setCustomThemeColor(self, key: str, value: str) -> None:
        self._app.setCustomThemeColor(key, value)

    @Slot(str)
    def setCustomThemeName(self, name: str) -> None:
        self._app.setCustomThemeName(name)

    @Slot(str)
    def setCustomThemeBackground(self, path: str) -> None:
        self._app.setCustomThemeBackground(path)

    @Slot(str, str)
    def setCustomThemeIcon(self, name: str, path: str) -> None:
        self._app.setCustomThemeIcon(name, path)

    @Slot()
    def resetCustomTheme(self) -> None:
        self._app.resetCustomTheme()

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
