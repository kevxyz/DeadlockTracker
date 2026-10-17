"""Viewmodel del Resumen (Dashboard)."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

from services.i18n import tr
from services.tasks import Runner
from viewmodels import loaders
from viewmodels.app_vm import AppVM


class DashboardVM(QObject):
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
        self._animate = False
        self._first_ready = True
        self._loaded_rev = -1
        self._token = 0
        app.dataChanged.connect(self._on_data_changed)
        app.languageChanged.connect(self._on_language)
        app.goalsChanged.connect(self._on_goals_changed)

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

    @Property(bool, notify=changed)
    def animateKpi(self) -> bool:
        return self._animate

    # ------------------------------------------------------------------ acciones
    @Slot()
    def enter(self) -> None:
        """La pantalla se mostro: carga si hace falta."""
        if self._state != "ready" or self._loaded_rev != self._app.dataRevision:
            self._load(silent=bool(self._data))

    @Slot()
    def reload(self) -> None:
        self._load(silent=False)

    @Slot()
    def retry(self) -> None:
        self._load(silent=False)

    @Slot()
    def shareCard(self) -> None:
        """Genera una tarjeta PNG del resumen para compartir."""
        from datetime import datetime

        from services import share_card
        from services.paths import exports_dir

        if not self._data:
            return
        player_name = self._app.maskName(self._app.profileName)
        card = share_card.card_from_session(self._data, player_name)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        target = exports_dir() / f"card_session_{stamp}.png"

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

    # ------------------------------------------------------------------ internos
    def _on_goals_changed(self) -> None:
        self._load(silent=bool(self._data))

    def _on_data_changed(self) -> None:
        self._load(silent=bool(self._data))

    def _on_language(self) -> None:
        self._load(silent=True)
        self.changed.emit()

    def _load(self, silent: bool) -> None:
        player = self._app.player
        if not player:
            self._data = {}
            self._set_state("empty")
            return
        self._token += 1
        token = self._token
        if not silent:
            self._error = ""
            self._set_state("loading")
        self._runner.submit(
            loaders.load_dashboard,
            self._db,
            player,
            self._app.weeklyGamesGoal,
            self._app.weeklyWinsGoal,
            on_done=lambda data, t=token: self._done(t, data),
            on_error=lambda err, t=token: self._fail(t, err),
        )

    def _set_state(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    def _done(self, token: int, data: Any) -> None:
        if token != self._token:
            return
        self._error = ""
        if isinstance(data, dict) and data:
            self._data = data
            self._animate = self._first_ready
            self._first_ready = False
            self._loaded_rev = self._app.dataRevision
            self._state = "ready"
        else:
            self._data = {}
            self._animate = False
            self._state = "offline" if self._app.offline else "empty"
        self.changed.emit()

    def _fail(self, token: int, err: Any) -> None:
        if token != self._token:
            return
        self._error = getattr(err, "message", str(err))
        self._animate = False
        self._state = "offline" if getattr(err, "kind", "error") == "offline" else "error"
        self.changed.emit()
