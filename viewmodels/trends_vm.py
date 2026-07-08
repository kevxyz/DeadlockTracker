"""Viewmodel de Tendencias: series rolling, KDA semanal y heatmap dia/hora."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from data import analytics
from services.i18n import tr
from services.tasks import Runner
from viewmodels import loaders
from viewmodels.app_vm import AppVM

WINDOWS = [10, 20, 50]


class TrendsVM(QObject):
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
        self._window_index = 1
        self._loaded_rev = -1
        self._token = 0
        app.dataChanged.connect(self._on_data_changed)
        app.languageChanged.connect(self._load)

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

    @Property(int, notify=changed)
    def windowIndex(self) -> int:
        return self._window_index

    @Property("QVariantList", notify=changed)
    def windowOptions(self) -> list[dict]:
        word = tr("partidas", "matches")
        return [{"label": f"{n} {word}", "value": n} for n in WINDOWS]

    # ------------------------------------------------------------------ acciones
    @Slot()
    def enter(self) -> None:
        if self._state != "ready" or self._loaded_rev != self._app.dataRevision:
            self._load()

    @Slot()
    def reload(self) -> None:
        self._load()

    @Slot()
    def retry(self) -> None:
        self._load()

    @Slot(int)
    def setWindowIndex(self, index: int) -> None:
        index = max(0, min(len(WINDOWS) - 1, int(index)))
        if index == self._window_index:
            return
        self._window_index = index
        self.changed.emit()
        self._load()  # recalcula la serie en segundo plano; mantiene los datos actuales

    # ------------------------------------------------------------------ internos
    def _on_data_changed(self) -> None:
        self._load()

    def _load(self) -> None:
        player = self._app.player
        if not player:
            self._data = {}
            self._set_state("empty")
            return
        self._token += 1
        token = self._token
        window = WINDOWS[self._window_index]
        if self._state != "ready":
            self._error = ""
            self._set_state("loading")
        self._runner.submit(
            loaders.load_trends,
            self._db,
            player,
            window,
            on_done=lambda result, t=token: self._done(t, result),
            on_error=lambda err, t=token: self._fail(t, err),
        )

    def _set_state(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    def _done(self, token: int, result: Any) -> None:
        if token != self._token:
            return
        self._error = ""
        self._loaded_rev = self._app.dataRevision
        if isinstance(result, dict) and result:
            self._data = result
            self._state = "ready"
        else:
            self._data = {}
            self._state = "offline" if self._app.offline else "empty"
        self.changed.emit()

    def _fail(self, token: int, err: Any) -> None:
        if token != self._token:
            return
        self._error = getattr(err, "message", str(err))
        self._data = {}
        self._state = "offline" if getattr(err, "kind", "error") == "offline" else "error"
        self.changed.emit()
