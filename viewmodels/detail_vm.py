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
        self._note = ""
        self._tags_text = ""
        self._note_busy = False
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

    @Property(str, notify=changed)
    def noteText(self) -> str:
        return self._note

    @Property(str, notify=changed)
    def tagsText(self) -> str:
        return self._tags_text

    @Property(bool, notify=changed)
    def noteBusy(self) -> bool:
        return self._note_busy

    # ------------------------------------------------------------------ acciones
    @Slot(str)
    def setNoteText(self, text: str) -> None:
        self._note = str(text or "")[:500]
        self.changed.emit()

    @Slot(str)
    def setTagsText(self, text: str) -> None:
        self._tags_text = str(text or "")[:200]
        self.changed.emit()

    @Slot()
    def saveNote(self) -> None:
        """Guarda la nota y las etiquetas de la partida actual."""
        player = self._app.player
        if not player or not self._match_id or self._note_busy:
            return
        self._note_busy = True
        self.changed.emit()
        match_id, note, tags = self._match_id, self._note, self._tags_text

        def done(result: Any) -> None:
            self._note_busy = False
            saved = result if isinstance(result, dict) else {}
            if match_id == self._match_id:
                self._note = str(saved.get("note") or "")
                self._tags_text = ", ".join(saved.get("tags") or [])
            self.changed.emit()
            self._app.toastRequested.emit(
                tr("Nota guardada.", "Note saved."), "ok"
            )

        def failed(err: Any) -> None:
            self._note_busy = False
            self.changed.emit()
            self._app.toastRequested.emit(
                tr(f"No se pudo guardar la nota: {getattr(err, 'message', err)}",
                   f"Could not save the note: {getattr(err, 'message', err)}"), "error"
            )

        self._runner.submit(
            loaders.save_match_note, self._db, int(player), int(match_id), note, tags,
            on_done=done, on_error=failed,
        )

    @Slot()
    def shareCard(self) -> None:
        """Genera una tarjeta PNG de la partida actual para compartir."""
        from datetime import datetime

        from services import share_card
        from services.paths import exports_dir

        if not self._data:
            return
        card = share_card.card_from_match(self._data)
        match_id = int(self._data.get("matchId") or self._match_id or 0)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = exports_dir() / f"card_{match_id}_{stamp}.png"

        def done(path: Any) -> None:
            if path:
                self._app.toastRequested.emit(
                    tr(f"Tarjeta guardada en {path}", f"Card saved to {path}"), "ok"
                )
            else:
                self._app.toastRequested.emit(
                    tr("No se pudo crear la tarjeta.", "Could not create the card."), "error"
                )

        self._runner.submit(share_card.render_card, card, str(target), on_done=done, on_error=lambda _e: done(""))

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
        self._note = ""
        self._tags_text = ""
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
            self._load_note(token)
        else:
            self._data = {}
            self._state = "offline" if self._app.offline else "empty"
        self.changed.emit()

    def _load_note(self, token: int) -> None:
        player = self._app.player
        if not player or not self._match_id:
            return
        match_id = self._match_id

        def done(result: Any) -> None:
            if token != self._token:
                return
            data = result if isinstance(result, dict) else {}
            self._note = str(data.get("note") or "")
            self._tags_text = ", ".join(data.get("tags") or [])
            self.changed.emit()

        self._runner.submit(
            loaders.load_match_note, self._db, int(player), int(match_id),
            on_done=done, on_error=lambda _e: None,
        )

    def _fail(self, token: int, err: Any) -> None:
        if token != self._token:
            return
        kind = getattr(err, "kind", "error")
        self._error = getattr(err, "message", str(err))
        self._data = {}
        self._state = "offline" if kind == "offline" else "error"
        self.changed.emit()
