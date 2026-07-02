"""Viewmodel del Detalle de partida: fila local + API (cache 6 h)."""
from __future__ import annotations

import logging
from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot
from services.i18n import tr

from services.tasks import Runner
from viewmodels import loaders
from viewmodels.app_vm import AppVM


log = logging.getLogger("deadlock.detail")


class DetailVM(QObject):
    changed = Signal()

    def __init__(
        self,
        app: AppVM,
        db_path: str | None = None,
        runner: Runner | None = None,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._app = app
        self._db = db_path or str(app.db_path())
        self._runner = runner or app.runner()
        self._state = "idle"
        self._error = ""
        self._data: dict = {}
        self._match_id = 0
        self._token = 0
        app.languageChanged.connect(self._on_language)
        app.playerChanged.connect(self._on_player_changed)

    # ------------------------------------------------------------- propiedades
    @Property(str, notify=changed)
    def state(self) -> str:
        return self._state

    @Property(str, notify=changed)
    def errorText(self) -> str:
        return self._error

    @Property("QVariantMap", notify=changed)
    def data(self) -> dict:
        return self._data

    # ------------------------------------------------------------------ acciones
    @Slot()
    def enter(self) -> None:
        match_id = self._app.selectedMatchId
        if match_id and (match_id != self._match_id or self._state in ("idle", "error", "offline")):
            self.loadFor(match_id)

    @Slot(int)
    def loadFor(self, match_id: int) -> None:
        match_id = int(match_id)
        if not match_id:
            self._set_state("empty")
            return
        player = self._app.player
        if not player:
            self._set_state("empty")
            return
        self._match_id = match_id
        self._token += 1
        token = self._token
        self._error = ""
        self._data = {}
        self._set_state("loading")
        self._runner.submit(
            loaders.load_detail,
            self._db,
            player,
            match_id,
            on_done=lambda payload, t=token: self._done(t, payload),
            on_error=lambda err, t=token: self._fail(t, err),
        )

    @Slot()
    def copySummary(self) -> None:
        """Copia un resumen de la partida como texto para compartir."""
        from PySide6.QtGui import QGuiApplication

        from services import export_service

        text = export_service.match_summary(self._data)
        if not text:
            return
        try:
            clipboard = QGuiApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(text)
        except Exception:  # noqa: BLE001
            pass
        self._app.toastRequested.emit(
            tr("Resumen de la partida copiado.", "Match summary copied."), "ok"
        )

    @Slot(str)
    def saveImage(self, source: str) -> None:
        """Guarda una captura de la partida (PNG) en la carpeta de exportaciones."""
        from datetime import datetime

        from services import export_service
        from services.paths import exports_dir

        match_id = int(self._data.get("matchId") or self._match_id or 0)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = exports_dir() / f"match_{match_id}_{stamp}.png"
        try:
            saved = export_service.save_png(str(source or ""), target)
        except Exception as err:  # noqa: BLE001
            log.warning("no se pudo exportar la imagen: %s", err)
            saved = ""
        if saved:
            self._app.toastRequested.emit(
                tr(f"Imagen guardada en {saved}", f"Image saved to {saved}"), "ok"
            )
        else:
            self._app.toastRequested.emit(
                tr("No se pudo guardar la imagen.", "Could not save the image."), "error"
            )

    @Slot()
    def retry(self) -> None:
        if self._match_id:
            self.loadFor(self._match_id)

    # ------------------------------------------------------------------ internos
    def _on_language(self) -> None:
        if self._match_id:
            self.loadFor(self._match_id)

    def _on_player_changed(self) -> None:
        """Otro jugador: la partida seleccionada ya no aplica hasta que elija una."""
        self._token += 1
        self._match_id = 0
        self._data = {}
        self._error = ""
        self._state = "empty"
        self.changed.emit()

    def _set_state(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    def _done(self, token: int, payload: Any) -> None:
        if token != self._token:
            return
        if isinstance(payload, dict) and payload:
            self._data = payload
            self._error = ""
            self._state = "ready"
        else:
            self._data = {}
            self._state = "offline" if self._app.offline else "empty"
        self.changed.emit()

    def _fail(self, token: int, err: Any) -> None:
        if token != self._token:
            return
        kind = getattr(err, "kind", "error")
        self._error = getattr(err, "message", str(err))
        self._data = {}
        self._state = "offline" if kind == "offline" else "error"
        self.changed.emit()
