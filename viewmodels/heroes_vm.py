"""Viewmodel de Heroes: tabla completa y filtros ligeros (minimo de partidas, texto)."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from services.i18n import tr
from services.tasks import Runner
from viewmodels import loaders
from viewmodels.app_vm import AppVM

MIN_GAMES_OPTIONS = [
    {"label": "1+ partidas", "labelEn": "1+ matches", "value": 1},
    {"label": "3+ partidas", "labelEn": "3+ matches", "value": 3},
    {"label": "5+ partidas", "labelEn": "5+ matches", "value": 5},
    {"label": "10+ partidas", "labelEn": "10+ matches", "value": 10},
]


class HeroesVM(QObject):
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
        self._table: list[dict] = []
        self._data: dict = {"heroes": [], "shown": 0, "total": 0, "matches": 0}
        self._mastery: list[dict] = []
        self._pool: dict = {}
        self._min_index = 0
        self._search = ""
        self._detail: dict = {}
        self._detail_loading = False
        self._detail_token = 0
        self._loaded_rev = -1
        self._token = 0
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(50)
        self._debounce.timeout.connect(self._refilter)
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
    def minIndex(self) -> int:
        return self._min_index

    @Property(str, notify=changed)
    def searchText(self) -> str:
        return self._search

    @Property("QVariantList", notify=changed)
    def minOptions(self) -> list[dict]:
        return [{"label": tr(i["label"], i["labelEn"]), "value": i["value"]} for i in MIN_GAMES_OPTIONS]

    @Property("QVariantMap", notify=changed)
    def detail(self) -> dict:
        return self._detail

    @Property(bool, notify=changed)
    def detailOpen(self) -> bool:
        return bool(self._detail or self._detail_loading)

    @Property(bool, notify=changed)
    def detailLoading(self) -> bool:
        return self._detail_loading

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
    def setMinIndex(self, index: int) -> None:
        index = max(0, min(len(MIN_GAMES_OPTIONS) - 1, int(index)))
        if index != self._min_index:
            self._min_index = index
            self._refilter()
            self.changed.emit()

    @Slot(int)
    def openHero(self, hero_id: int) -> None:
        """Abre la ficha de un heroe (estadisticas y ultimas partidas)."""
        hero_id = int(hero_id or 0)
        player = self._app.player
        if hero_id < 0 or not player:
            return
        self._detail_token += 1
        token = self._detail_token
        self._detail = {}
        self._detail_loading = True
        self.changed.emit()
        self._runner.submit(
            loaders.load_hero_detail,
            self._db,
            int(player),
            hero_id,
            on_done=lambda result, t=token: self._detail_done(t, result),
            on_error=lambda _err, t=token: self._detail_done(t, {}),
        )

    @Slot()
    def closeHero(self) -> None:
        self._detail_token += 1
        self._detail = {}
        self._detail_loading = False
        self.changed.emit()

    @Slot(str)
    def setSearchText(self, text: str) -> None:
        text = (text or "")[:48]
        if text != self._search:
            self._search = text
            self.changed.emit()
            self._debounce.start()

    # ------------------------------------------------------------------ internos
    def _on_data_changed(self) -> None:
        self._load()
        if self._detail:
            hero_id = int(self._detail.get("heroId", -1))
            if hero_id >= 0:
                self.openHero(hero_id)

    def _load(self) -> None:
        player = self._app.player
        if not player:
            self._table = []
            self._set_state("empty")
            return
        self._token += 1
        token = self._token
        if self._state != "ready":
            self._error = ""
            self._set_state("loading")
        self._runner.submit(
            loaders.load_heroes,
            self._db,
            player,
            on_done=lambda result, t=token: self._done(t, result),
            on_error=lambda err, t=token: self._fail(t, err),
        )

    def _detail_done(self, token: int, result: Any) -> None:
        if token != self._detail_token:
            return
        self._detail_loading = False
        self._detail = result if isinstance(result, dict) else {}
        self.changed.emit()

    def _set_state(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    def _done(self, token: int, result: Any) -> None:
        if token != self._token:
            return
        self._table = list(result.get("heroes", [])) if isinstance(result, dict) else []
        self._matches = int(result.get("matches", 0)) if isinstance(result, dict) else 0
        self._mastery = list(result.get("mastery", [])) if isinstance(result, dict) else []
        self._pool = dict(result.get("pool", {})) if isinstance(result, dict) else {}
        self._error = ""
        self._loaded_rev = self._app.dataRevision
        if not self._table:
            self._data = {"heroes": [], "shown": 0, "total": 0, "matches": 0, "mastery": [], "pool": {}}
            self._state = "offline" if self._app.offline else "empty"
        else:
            self._state = "ready"
            self._data = self._filtered()
        self.changed.emit()

    def _fail(self, token: int, err: Any) -> None:
        if token != self._token:
            return
        self._error = getattr(err, "message", str(err))
        self._table = []
        self._state = "offline" if getattr(err, "kind", "error") == "offline" else "error"
        self.changed.emit()

    def _filtered(self) -> dict:
        min_games = MIN_GAMES_OPTIONS[self._min_index]["value"]
        needle = self._search.strip().lower()
        rows = [
            h for h in self._table
            if h["games"] >= min_games and (not needle or needle in h["name"].lower())
        ]
        return {
            "heroes": rows,
            "shown": len(rows),
            "total": len(self._table),
            "matches": getattr(self, "_matches", 0),
            "minGames": min_games,
            "mastery": getattr(self, "_mastery", []),
            "pool": getattr(self, "_pool", {}),
        }

    def _refilter(self) -> None:
        if self._table:
            self._data = self._filtered()
            self.changed.emit()
