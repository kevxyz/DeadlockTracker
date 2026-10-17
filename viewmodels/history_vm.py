"""Viewmodel del Historial: filtros con debounce de 50 ms y modelo paginado."""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QModelIndex, QObject, QTimer, Signal, Slot

from data import database
from data.models import MatchListModel
from services.i18n import tr
from services.tasks import Runner
from viewmodels import loaders
from viewmodels.app_vm import AppVM

RESULT_OPTIONS = [
    {"label": "Todos", "labelEn": "All", "value": "all"},
    {"label": "Victorias", "labelEn": "Wins", "value": "win"},
    {"label": "Derrotas", "labelEn": "Losses", "value": "loss"},
]
DAYS_OPTIONS = [
    {"label": "Todo el tiempo", "labelEn": "All time", "value": 0},
    {"label": "Últimos 7 días", "labelEn": "Last 7 days", "value": 7},
    {"label": "Últimos 30 días", "labelEn": "Last 30 days", "value": 30},
    {"label": "Últimos 90 días", "labelEn": "Last 90 days", "value": 90},
]
SORT_OPTIONS = [
    {"label": "Más recientes", "labelEn": "Newest first", "value": "date_desc"},
    {"label": "Más antiguas", "labelEn": "Oldest first", "value": "date_asc"},
    {"label": "Mejor KDA", "labelEn": "Best KDA", "value": "kda"},
    {"label": "Más souls", "labelEn": "Most souls", "value": "souls"},
    {"label": "Más duración", "labelEn": "Longest", "value": "duration"},
]
DEBOUNCE_MS = 50


def _options(items: list[dict]) -> list[dict]:
    return [{"label": tr(i["label"], i.get("labelEn", i["label"])), "value": i["value"]} for i in items]


class HistoryVM(QObject):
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
        self._model = MatchListModel(self._db, self)
        self._model.totalChanged.connect(self._on_total)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(DEBOUNCE_MS)
        self._debounce.timeout.connect(self._apply)

        self._state = "idle"
        self._error = ""
        self._total = 0
        self._hero_index = 0
        self._result_index = 0
        self._mode_index = 0
        self._days_index = 0
        self._sort_index = 0
        self._search = ""
        self._hero_options: list[dict] = [{"label": "Todos los héroes", "value": -1}]
        self._mode_options: list[dict] = [{"label": "Todos los modos", "value": ""}]
        self._tag_index = 0
        self._tag_options: list[dict] = [{"label": "Todas las etiquetas", "value": ""}]
        self._saved_filters: list[dict] = []
        self._saved_options: list[dict] = []
        self._pending_hero: int | None = None
        self._loaded_rev = -1
        self._token = 0
        self._roster_attempted: set[int] = set()
        self._roster_busy = False
        self._roster_queue: list[int] = []

        app.dataChanged.connect(self._on_data_changed)
        app.heroHistoryRequested.connect(self._on_hero_requested)
        app.languageChanged.connect(self._on_language)
        app.playerChanged.connect(self._on_player_changed)
        self._model.rostersNeeded.connect(self._on_rosters_needed)

    # ------------------------------------------------------------- propiedades
    @Property(QObject, constant=True)
    def model(self) -> MatchListModel:
        return self._model

    @Property(str, notify=changed)
    def state(self) -> str:
        return self._state

    @Property(str, notify=changed)
    def errorText(self) -> str:
        return self._error

    @Property(int, notify=changed)
    def total(self) -> int:
        return self._total

    @Property(str, notify=changed)
    def totalText(self) -> str:
        n = self._total
        return tr(f"{n} partida" if n == 1 else f"{n} partidas", f"{n} match" if n == 1 else f"{n} matches")

    @Property("QVariantList", notify=changed)
    def heroOptions(self) -> list[dict]:
        return self._hero_options

    @Property("QVariantList", notify=changed)
    def modeOptions(self) -> list[dict]:
        return self._mode_options

    @Property("QVariantList", notify=changed)
    def resultOptions(self) -> list[dict]:
        return _options(RESULT_OPTIONS)

    @Property("QVariantList", notify=changed)
    def daysOptions(self) -> list[dict]:
        return _options(DAYS_OPTIONS)

    @Property("QVariantList", notify=changed)
    def sortOptions(self) -> list[dict]:
        return _options(SORT_OPTIONS)

    @Property(int, notify=changed)
    def tagIndex(self) -> int:
        return self._tag_index

    @Property("QVariantList", notify=changed)
    def tagOptions(self) -> list[dict]:
        return self._tag_options

    @Property("QVariantList", notify=changed)
    def savedOptions(self) -> list[dict]:
        return self._saved_options

    @Property(int, notify=changed)
    def heroIndex(self) -> int:
        return self._hero_index

    @Property(int, notify=changed)
    def resultIndex(self) -> int:
        return self._result_index

    @Property(int, notify=changed)
    def modeIndex(self) -> int:
        return self._mode_index

    @Property(int, notify=changed)
    def daysIndex(self) -> int:
        return self._days_index

    @Property(int, notify=changed)
    def sortIndex(self) -> int:
        return self._sort_index

    @Property(str, notify=changed)
    def searchText(self) -> str:
        return self._search

    @Property(bool, notify=changed)
    def hasFilters(self) -> bool:
        return bool(
            self._hero_index or self._result_index or self._mode_index
            or self._days_index or self._sort_index or self._search or self._tag_index
        )

    # ------------------------------------------------------------------ acciones
    @Slot()
    def enter(self) -> None:
        if self._state != "ready" or self._loaded_rev != self._app.dataRevision:
            self.reload()

    @Slot()
    def reload(self) -> None:
        player = self._app.player
        if not player:
            self._model.set_account(None)
            self._set_state("empty")
            return
        self._token += 1
        token = self._token
        if self._state in ("idle", "error", "offline") or self._total == 0:
            self._error = ""
            self._set_state("loading")
        self._runner.submit(
            loaders.load_history_options,
            self._db,
            player,
            on_done=lambda result, t=token: self._options_done(t, result),
            on_error=lambda err, t=token: self._fail(t, err),
        )

    @Slot()
    def retry(self) -> None:
        self.reload()

    @Slot(int)
    def setHeroIndex(self, index: int) -> None:
        index = max(0, min(len(self._hero_options) - 1, int(index)))
        if index != self._hero_index:
            self._hero_index = index
            self.changed.emit()
            self._schedule()

    @Slot(int)
    def setResultIndex(self, index: int) -> None:
        index = max(0, min(len(RESULT_OPTIONS) - 1, int(index)))
        if index != self._result_index:
            self._result_index = index
            self.changed.emit()
            self._schedule()

    @Slot(int)
    def setModeIndex(self, index: int) -> None:
        index = max(0, min(len(self._mode_options) - 1, int(index)))
        if index != self._mode_index:
            self._mode_index = index
            self.changed.emit()
            self._schedule()

    @Slot(int)
    def setDaysIndex(self, index: int) -> None:
        index = max(0, min(len(DAYS_OPTIONS) - 1, int(index)))
        if index != self._days_index:
            self._days_index = index
            self.changed.emit()
            self._schedule()

    @Slot(int)
    def setSortIndex(self, index: int) -> None:
        index = max(0, min(len(SORT_OPTIONS) - 1, int(index)))
        if index != self._sort_index:
            self._sort_index = index
            self.changed.emit()
            self._schedule()

    @Slot(str)
    def setSearchText(self, text: str) -> None:
        text = (text or "")[:64]
        if text != self._search:
            self._search = text
            self.changed.emit()
            self._schedule()

    @Slot(int)
    def setTagIndex(self, index: int) -> None:
        index = max(0, min(len(self._tag_options) - 1, int(index)))
        if index != self._tag_index:
            self._tag_index = index
            self.changed.emit()
            self._schedule()

    @Slot(str)
    def saveCurrentFilter(self, name: str) -> None:
        """Guarda los filtros actuales con un nombre."""
        clean = " ".join(str(name or "").split())[:40]
        player = self._app.player
        if not clean:
            self._app.toastRequested.emit(
                tr("Escribe un nombre para guardar el filtro.", "Enter a name to save the filter."), "error"
            )
            return
        if not player:
            return
        conn = database.connect(self._db)
        try:
            database.save_filter(conn, int(player), clean, self.current_filter().to_dict())
        except Exception as err:  # noqa: BLE001
            self._app.toastRequested.emit(
                tr(f"No se pudo guardar el filtro: {err}", f"Could not save the filter: {err}"), "error"
            )
            return
        finally:
            conn.close()
        self._app.toastRequested.emit(
            tr(f"Filtro guardado: {clean}", f"Filter saved: {clean}"), "ok"
        )
        self.reload()

    @Slot(int)
    def applySavedFilter(self, filter_id: int) -> None:
        """Aplica un filtro guardado por id."""
        self._debounce.stop()
        item = next((f for f in self._saved_filters if int(f.get("id", 0)) == int(filter_id)), None)
        if item is None:
            return
        data = item.get("filter") or {}
        hero_id = data.get("hero_id")
        self._hero_index = next(
            (i for i, o in enumerate(self._hero_options) if o["value"] == hero_id), 0
        )
        self._result_index = next(
            (i for i, o in enumerate(RESULT_OPTIONS) if o["value"] == data.get("result", "all")), 0
        )
        mode = data.get("mode")
        mode_key = f"{mode[0]}:{mode[1]}" if isinstance(mode, list) and len(mode) == 2 else ""
        self._mode_index = next(
            (i for i, o in enumerate(self._mode_options) if o["value"] == mode_key), 0
        )
        days = int(data.get("days") or 0)
        self._days_index = next(
            (i for i, o in enumerate(DAYS_OPTIONS) if int(o["value"]) == days), 0
        )
        self._sort_index = next(
            (i for i, o in enumerate(SORT_OPTIONS) if o["value"] == data.get("sort", "date_desc")), 0
        )
        self._search = str(data.get("search") or "")[:64]
        tag = str(data.get("tag") or "")
        self._tag_index = next(
            (i for i, o in enumerate(self._tag_options) if o["value"] == tag), 0
        )
        self.changed.emit()
        self._apply()

    @Slot(int)
    def deleteSavedFilter(self, filter_id: int) -> None:
        player = self._app.player
        if not player:
            return
        conn = database.connect(self._db)
        try:
            database.delete_saved_filter(conn, int(player), int(filter_id))
        finally:
            conn.close()
        self.reload()

    @Slot()
    def clearFilters(self) -> None:
        self._debounce.stop()
        self._hero_index = 0
        self._result_index = 0
        self._mode_index = 0
        self._days_index = 0
        self._sort_index = 0
        self._tag_index = 0
        self._search = ""
        self.changed.emit()
        self._apply()

    @Slot()
    def loadMore(self) -> None:
        if self._model.canFetchMore(QModelIndex()):
            self._model.fetchMore(QModelIndex())

    @Slot()
    def close(self) -> None:
        self._model.close()

    # ------------------------------------------------------------------ consulta
    def current_filter(self) -> database.MatchFilter:
        hero_id = self._hero_options[self._hero_index]["value"] if self._hero_options else -1
        mode_value = self._mode_options[self._mode_index]["value"] if self._mode_options else ""
        mode: tuple[int, int] | None = None
        if mode_value:
            g, m = str(mode_value).split(":", 1)
            mode = (int(g), int(m))
        days = int(DAYS_OPTIONS[self._days_index]["value"]) or None
        tag = self._tag_options[self._tag_index]["value"] if self._tag_options else ""
        return database.MatchFilter(
            hero_id=None if hero_id is None or int(hero_id) < 0 else int(hero_id),
            result=str(RESULT_OPTIONS[self._result_index]["value"]),
            mode=mode,
            days=days,
            search=self._search,
            sort=str(SORT_OPTIONS[self._sort_index]["value"]),
            tag=str(tag or ""),
        ).normalized()

    # ------------------------------------------------------------------ internos
    def _schedule(self) -> None:
        self._debounce.start()

    def _set_state(self, state: str) -> None:
        self._state = state
        self.changed.emit()

    def _on_data_changed(self) -> None:
        self.reload()

    def _on_language(self) -> None:
        self.reload()

    def _on_player_changed(self) -> None:
        self._roster_attempted.clear()
        self._roster_queue.clear()

    def _on_rosters_needed(self, match_ids: Any) -> None:
        """Filas nuevas sin plantilla local: pide los 12 jugadores en segundo plano."""
        pending = [int(m) for m in (match_ids or []) if int(m) not in self._roster_attempted]
        if not pending:
            return
        for match_id in pending:
            self._roster_attempted.add(match_id)
            if match_id not in self._roster_queue:
                self._roster_queue.append(match_id)
        self._pump_rosters()

    def _pump_rosters(self) -> None:
        if self._roster_busy or not self._roster_queue:
            return
        player = self._app.player
        if not player:
            self._roster_queue.clear()
            return
        batch = self._roster_queue[:20]
        self._roster_queue = self._roster_queue[20:]
        self._roster_busy = True
        self._runner.submit(
            loaders.load_match_players,
            self._db,
            int(player),
            batch,
            on_done=self._rosters_done,
            on_error=lambda _err: self._rosters_failed(),
        )

    def _rosters_done(self, result: Any) -> None:
        self._roster_busy = False
        if isinstance(result, dict) and result and self._app.player:
            self._model.apply_rosters(result)
        self._pump_rosters()

    def _rosters_failed(self) -> None:
        self._roster_busy = False
        self._pump_rosters()

    def _on_hero_requested(self, hero_id: int) -> None:
        for i, option in enumerate(self._hero_options):
            if option["value"] == hero_id:
                self._pending_hero = None
                if self._hero_index != i:
                    self._hero_index = i
                    self.changed.emit()
                self._apply()
                return
        self._pending_hero = hero_id
        self.reload()

    def _options_done(self, token: int, result: Any) -> None:
        if token != self._token or not isinstance(result, dict):
            return
        prev_hero = self._hero_options[self._hero_index]["value"] if self._hero_options else -1
        prev_mode = self._mode_options[self._mode_index]["value"] if self._mode_options else ""
        prev_tag = self._tag_options[self._tag_index]["value"] if self._tag_options else ""
        self._hero_options = [{"label": tr("Todos los héroes", "All heroes"), "value": -1}] + [
            {"label": f"{h['name']} ({h['games']})", "value": int(h["id"])} for h in result.get("heroes", [])
        ]
        self._mode_options = [{"label": tr("Todos los modos", "All modes"), "value": ""}] + [
            {"label": f"{md['label']} ({md['games']})", "value": md["key"]} for md in result.get("modes", [])
        ]
        self._tag_options = [{"label": tr("Todas las etiquetas", "All tags"), "value": ""}] + [
            {"label": f"#{t['name']} ({t['games']})", "value": t["value"]} for t in result.get("tags", [])
        ]
        self._saved_filters = [f for f in result.get("saved", []) if isinstance(f, dict)]
        self._saved_options = [
            {"label": str(f.get("name") or ""), "value": int(f.get("id", 0))} for f in self._saved_filters
        ]
        # conservar la seleccion si sigue existiendo; un heroe pedido desde Heroes manda
        target_hero = self._pending_hero if self._pending_hero is not None else prev_hero
        self._hero_index = next(
            (i for i, o in enumerate(self._hero_options) if o["value"] == target_hero), 0
        )
        self._pending_hero = None
        self._mode_index = next(
            (i for i, o in enumerate(self._mode_options) if o["value"] == prev_mode), 0
        )
        self._tag_index = next(
            (i for i, o in enumerate(self._tag_options) if o["value"] == prev_tag), 0
        )
        self._loaded_rev = self._app.dataRevision
        self._apply()

    def _apply(self) -> None:
        self._debounce.stop()
        player = self._app.player
        if not player:
            self._set_state("empty")
            return
        self._loaded_rev = self._app.dataRevision
        self._roster_queue.clear()
        self._roster_attempted.clear()
        self._model.set_account(player)
        self._model.set_filter(self.current_filter())  # dispara _on_total

    def _on_total(self) -> None:
        self._total = self._model.total()
        self._error = ""
        if self._total > 0:
            self._state = "ready"
        else:
            self._state = "empty"
            self._loaded_rev = self._app.dataRevision
        self.changed.emit()

    def _fail(self, token: int, err: Any) -> None:
        if token != self._token:
            return
        self._error = getattr(err, "message", str(err))
        self._state = "offline" if getattr(err, "kind", "error") == "offline" else "error"
        self.changed.emit()
