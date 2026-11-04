"""Viewmodel de Amigos: lista de jugadores seguidos y comparativa en partidas compartidas."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, Signal, Slot

import deadlock_tracker as dt
from data import database
from services import friends as friends_service
from services.i18n import tr
from services.tasks import Runner
from viewmodels import loaders
from viewmodels.app_vm import AppVM


class FriendsVM(QObject):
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
        self._friends: list[dict] = []
        self._state = "idle"
        self._error = ""
        self._selected_id = 0
        self._compare: dict = {}
        self._party: list[dict] = []
        self._leaderboard: list[dict] = []
        app.playerChanged.connect(self._on_player_changed)
        app.languageChanged.connect(self.reload)
        app.dataChanged.connect(self.reload)

    # ------------------------------------------------------------- propiedades
    @Property(str, notify=changed)
    def state(self) -> str:
        return self._state

    @Property(str, notify=changed)
    def errorText(self) -> str:
        return self._error

    @Property("QVariantList", notify=changed)
    def friends(self) -> list[dict]:
        return self._friends

    @Property(int, notify=changed)
    def selectedId(self) -> int:
        return self._selected_id

    @Property("QVariantMap", notify=changed)
    def compareData(self) -> dict:
        return self._compare

    @Property("QVariantList", notify=changed)
    def partyData(self) -> list[dict]:
        return self._party

    @Property("QVariantList", notify=changed)
    def teamData(self) -> list[dict]:
        return self._party

    @Property("QVariantList", notify=changed)
    def leaderboard(self) -> list[dict]:
        return self._leaderboard

    @Property("QVariantList", notify=changed)
    def leaderboardData(self) -> list[dict]:
        return self._leaderboard

    @Property("QVariantList", notify=changed)
    def ranking(self) -> list[dict]:
        return self._leaderboard

    @Property(bool, notify=changed)
    def hasFriends(self) -> bool:
        return bool(self._friends)

    # ------------------------------------------------------------------ acciones
    @Slot()
    def enter(self) -> None:
        self.reload()

    @Slot()
    def reload(self) -> None:
        player = self._app.player
        if not player:
            self._friends = []
            self._party = []
            self._leaderboard = []
            self._compare = {}
            self._state = "empty"
            self.changed.emit()
            return
        self._state = "loading" if not self._friends else self._state
        self.changed.emit()
        self._runner.submit(
            loaders.load_friends,
            self._db,
            int(player),
            on_done=self._done,
            on_error=self._fail,
        )

    @Slot(str)
    def addFriend(self, text: str) -> None:
        """Añade un amigo por ID de cuenta, SteamID64, [U:1:N] o URL de Steam."""
        value = (text or "").strip()
        player = self._app.player
        if not value:
            self._app.toastRequested.emit(
                tr("Escribe el ID o la URL de Steam del amigo.", "Enter your friend's ID or Steam URL."), "error"
            )
            return
        if not player:
            return

        def add(account_id: int) -> dict:
            conn = database.connect(self._db)
            try:
                database.add_friend(conn, int(player), int(account_id), "")
            finally:
                conn.close()
            return {"id": int(account_id)}

        def resolve() -> int:
            return int(dt.resolve_player_account_id(value))

        def done(result: Any) -> None:
            if isinstance(result, dict) and result.get("id"):
                self._app.toastRequested.emit(
                    tr(f"Amigo añadido: #{result['id']}", f"Friend added: #{result['id']}"), "ok"
                )
                self.reload()

        def failed(err: Any) -> None:
            self._app.toastRequested.emit(
                tr(f"No se pudo añadir el amigo: {getattr(err, 'message', err)}",
                   f"Could not add friend: {getattr(err, 'message', err)}"), "error"
            )

        def run() -> dict:
            return add(resolve())

        self._runner.submit(run, on_done=done, on_error=failed)

    @Slot(int)
    def removeFriend(self, friend_id: int) -> None:
        player = self._app.player
        if not player:
            return
        conn = database.connect(self._db)
        try:
            database.remove_friend(conn, int(player), int(friend_id))
        finally:
            conn.close()
        if int(friend_id) == self._selected_id:
            self._selected_id = 0
            self._compare = {}
        self.reload()

    @Slot(int)
    def selectFriend(self, friend_id: int) -> None:
        """Muestra la comparativa detallada de un amigo."""
        friend_id = int(friend_id or 0)
        player = self._app.player
        if not player:
            return
        self._selected_id = friend_id
        if not friend_id:
            self._compare = {}
            self.changed.emit()
            return
        conn = database.connect(self._db)
        try:
            cmp = friends_service.compare_players(conn, int(player), friend_id)
        finally:
            conn.close()
        friend = next((f for f in self._friends if int(f.get("id", 0)) == friend_id), {}) or {}
        name = friend.get("name") or f"#{friend_id}"
        self._compare = {
            **cmp, "name": name, "hasData": cmp["shared"] > 0,
            "myAvatar": self._app.profileAvatar, "friendAvatar": str(friend.get("avatar") or ""),
            "myName": self._app.maskName(self._app.profileName) or "Tú",
        }
        self.changed.emit()

    @Slot(int)
    def openFriend(self, friend_id: int) -> None:
        """Abre el perfil del amigo en Resumen si tiene partidas locales."""
        if friend_id and int(friend_id) != self._app.player:
            self._app.openPlayer(int(friend_id))

    # ------------------------------------------------------------------ internos
    def _on_player_changed(self) -> None:
        self._selected_id = 0
        self._compare = {}
        self._friends = []
        self._party = []
        self._leaderboard = []
        self.reload()

    def _done(self, result: Any) -> None:
        self._error = ""
        if isinstance(result, dict):
            self._friends = [f for f in result.get("friends", []) if isinstance(f, dict)]
            self._party = [p for p in result.get("party", []) if isinstance(p, dict)]
            self._leaderboard = sorted(self._friends, key=lambda f: (f.get("myWinRate", -1) or -1, f.get("shared", 0) or 0), reverse=True)
            self._state = "ready" if self._friends else "empty"
        else:
            self._friends = []
            self._state = "empty"
        if self._selected_id and self._selected_id in [int(f.get("id", 0)) for f in self._friends]:
            self.selectFriend(self._selected_id)
        self.changed.emit()

    def _fail(self, err: Any) -> None:
        self._error = getattr(err, "message", str(err))
        self._state = "offline" if getattr(err, "kind", "error") == "offline" else "error"
        self.changed.emit()
