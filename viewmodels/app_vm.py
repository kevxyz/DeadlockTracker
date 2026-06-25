"""Estado global: jugador, sincronizacion, ajustes, ventana y navegacion."""
from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

import deadlock_tracker as dt
from data import database
from services import APP_VERSION, autostart, i18n, sync_service, updates
from services.i18n import tr
from services.paths import find_db
from services.settings import AppSettings
from services.tasks import Runner, TaskError

log = logging.getLogger("deadlock.app")

NAV_COUNT = 5
MIN_WATCH = 60
MAX_WATCH = 3600
THEME_IDS = (
    "grey-talon", "rem", "infernus", "haze", "wraith", "seven",
    "yamato", "kelvin", "dynamo", "ivy", "lady-geist", "holliday",
)
THEME_ALIASES = {"verdigris": "grey-talon"}
DEFAULT_THEME = "grey-talon"


class AppVM(QObject):
    """Propiedades globales que la UI QML lee y acciones que dispara."""

    changed = Signal()
    dataChanged = Signal()
    dataRevisionChanged = Signal()
    playerChanged = Signal()
    profileChanged = Signal()
    identityChanged = Signal()
    viewingChanged = Signal()
    rankChanged = Signal()
    searchChanged = Signal()
    syncingChanged = Signal()
    statusChanged = Signal()
    offlineChanged = Signal()
    flagsChanged = Signal()
    watchChanged = Signal()
    navChanged = Signal()
    selectedMatchChanged = Signal()
    languageChanged = Signal()
    themeChanged = Signal()
    windowChanged = Signal()
    toastRequested = Signal(str, str)
    heroHistoryRequested = Signal(int)
    newMatchesFound = Signal(int, int)
    updateChanged = Signal()
    systemChanged = Signal()

    def __init__(
        self,
        db_path: Any = None,
        settings: AppSettings | None = None,
        runner: Runner | None = None,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._db_path = Path(db_path) if db_path else find_db()
        self._settings = settings or AppSettings()
        self._runner = runner or Runner(self)

        self._player: int | None = None
        self._own_player = 0
        self._player_name = ""
        self._player_avatar = ""
        self._rank: dict = {}
        self._search_results: list[dict] = []
        self._searching = False
        self._search_error = ""
        self._syncing = False
        self._offline = False
        self._last_sync = self._settings.get_int("last_sync", 0)
        self._revision = 0
        self._nav = 0
        self._selected_match = 0
        self._reduce_motion = self._settings.get_bool("reduce_motion", False)
        self._performance = self._settings.get_bool("performance", False)
        self._watch_enabled = self._settings.get_bool("watch_enabled", False)
        self._watch_interval = min(MAX_WATCH, max(MIN_WATCH, self._settings.get_int("watch_interval", 600)))
        self._language = self._settings.get_str("language", i18n.DEFAULT_LANGUAGE) or i18n.DEFAULT_LANGUAGE
        i18n.set_language(self._language)
        theme = THEME_ALIASES.get(self._settings.get_str("theme", DEFAULT_THEME), self._settings.get_str("theme", DEFAULT_THEME))
        self._theme = theme if theme in THEME_IDS else DEFAULT_THEME
        self._translator_hook: Callable[[str], None] | None = None
        self._benchmark = False
        self._bench_scrolling = True
        self._quiet_sync = False
        self._sync_quiet = False
        self._tray_available = False
        self._sidebar_collapsed = self._settings.get_bool("sidebar_collapsed", False)
        self._compact = self._settings.get_bool("compact", False)
        self._close_to_tray = self._settings.get_bool("close_to_tray", False)
        self._notify_new = self._settings.get_bool("notify_new", True)
        self._autostart = autostart.is_enabled() if autostart.supported() else False
        self._update_status = "idle"
        self._update_latest = ""
        self._update_url = ""
        self._update_notes = ""
        self._win_geom: tuple[int, int, int, int] | None = None

        self._status_timer = QTimer(self)
        self._status_timer.setInterval(30_000)
        self._status_timer.timeout.connect(self.statusChanged.emit)
        self._status_timer.start()

        self._watch_timer = QTimer(self)
        self._watch_timer.timeout.connect(self._watch_tick)
        self._restore_player()
        if self._watch_enabled and self._player is not None:
            self._watch_timer.start(self._watch_interval * 1000)

    # ------------------------------------------------------------------ setup
    def _restore_player(self) -> None:
        player = self._settings.get_int("player", 0)
        if player <= 0:
            try:
                conn = database.connect(self._db_path)
                try:
                    player = database.player_account(conn) or 0
                finally:
                    conn.close()
            except Exception as err:  # noqa: BLE001
                log.warning("no se pudo leer el jugador de la base: %s", err)
                player = 0
        self._own_player = int(player) if player > 0 else 0
        self._player = self._own_player or None
        if self._player:
            self._fetch_profile()
            self._fetch_rank()

    def db_path(self) -> Path:
        return self._db_path

    def runner(self) -> Runner:
        return self._runner

    def settings(self) -> AppSettings:
        return self._settings

    def set_translator_hook(self, hook: Callable[[str], None] | None) -> None:
        self._translator_hook = hook

    def set_benchmark(self, enabled: bool) -> None:
        self._benchmark = enabled
        self._bench_scrolling = True
        self.changed.emit()

    @Slot()
    def stopBenchScroll(self) -> None:
        """Detiene el auto-scroll del benchmark para medir CPU/RAM en reposo."""
        self._bench_scrolling = False
        self.changed.emit()

    # ------------------------------------------------------- propiedades QML
    @Property(int, notify=playerChanged)
    def player(self) -> int:
        return int(self._player or 0)

    @Property(int, notify=playerChanged)
    def ownPlayer(self) -> int:
        """Cuenta propia (la que se guarda en Ajustes y en el asistente inicial)."""
        return int(self._own_player or 0)

    @Property(bool, notify=identityChanged)
    def needsOnboarding(self) -> bool:
        """Sin jugador configurado: la app pide buscar la cuenta de Steam."""
        return not self._player and not self._own_player

    @Property(bool, notify=viewingChanged)
    def viewingOther(self) -> bool:
        """Se esta viendo el perfil de otro jugador (no la cuenta propia)."""
        return bool(self._player and self._own_player and int(self._player) != int(self._own_player))

    @Property(str, notify=profileChanged)
    def profileName(self) -> str:
        return self._player_name

    @Property(str, notify=profileChanged)
    def profileAvatar(self) -> str:
        """URL local del avatar de Steam (o su URL remota si no se pudo descargar)."""
        return self._player_avatar

    @Property("QVariantMap", notify=rankChanged)
    def rank(self) -> dict:
        """Rango actual del jugador visible: emblema, nombre y progreso."""
        return self._rank

    @Property(bool, notify=searchChanged)
    def searchingPlayers(self) -> bool:
        return self._searching

    @Property("QVariantList", notify=searchChanged)
    def playerResults(self) -> list[dict]:
        return self._search_results

    @Property(str, notify=searchChanged)
    def playerSearchError(self) -> str:
        return self._search_error

    @Property(str, notify=identityChanged)
    def playerText(self) -> str:
        if self._player is None:
            return tr("Sin jugador", "No player")
        name = self._player_name or f"#{self._player}"
        return f"{name} · #{self._player}"

    @Property(str, notify=identityChanged)
    def playerHandle(self) -> str:
        return f"#{self._player}" if self._player else "—"

    @Property(bool, notify=syncingChanged)
    def syncing(self) -> bool:
        return self._syncing

    @Property(str, notify=statusChanged)
    def syncStatus(self) -> str:
        if self._syncing:
            return tr("Sincronizando…", "Syncing…")
        if not self._last_sync:
            return tr("Sin sincronizar", "Not synced yet")
        delta = max(0, int(time.time()) - self._last_sync)
        if delta < 60:
            return tr("Actualizado ahora", "Updated just now")
        if delta < 3600:
            return tr(f"Actualizado hace {delta // 60} min", f"Updated {delta // 60} min ago")
        if delta < 86400:
            return tr(f"Actualizado hace {delta // 3600} h", f"Updated {delta // 3600} h ago")
        return tr(f"Actualizado el {dt.fmt_ts(self._last_sync)[:10]}", f"Updated on {dt.fmt_ts(self._last_sync)[:10]}")

    @Property(bool, notify=offlineChanged)
    def offline(self) -> bool:
        return self._offline

    @Property(int, notify=dataRevisionChanged)
    def dataRevision(self) -> int:
        return self._revision

    @Property(int, notify=navChanged)
    def navIndex(self) -> int:
        return self._nav

    @Property(int, notify=selectedMatchChanged)
    def selectedMatchId(self) -> int:
        return self._selected_match

    @Property(bool, notify=flagsChanged)
    def reduceMotion(self) -> bool:
        return self._reduce_motion

    @Property(bool, notify=flagsChanged)
    def performanceMode(self) -> bool:
        return self._performance

    @Property(bool, notify=flagsChanged)
    def sidebarCollapsed(self) -> bool:
        return self._sidebar_collapsed

    @Property(bool, notify=flagsChanged)
    def compactMode(self) -> bool:
        return self._compact

    @Property(bool, notify=watchChanged)
    def watchEnabled(self) -> bool:
        return self._watch_enabled

    @Property(int, notify=watchChanged)
    def watchInterval(self) -> int:
        return self._watch_interval

    @Property(str, notify=languageChanged)
    def language(self) -> str:
        return self._language

    @Property(str, notify=themeChanged)
    def theme(self) -> str:
        """Tema visual activo (paleta, emblema y fondo)."""
        return self._theme

    @Property(str, constant=True)
    def appVersion(self) -> str:
        return APP_VERSION

    @Property(str, constant=True)
    def dbPathText(self) -> str:
        return str(self._db_path)

    @Property(bool, constant=True)
    def benchmarkMode(self) -> bool:
        return self._benchmark or bool(os.environ.get("DEADLOCK_BENCH"))

    @Property(bool, notify=changed)
    def benchScrolling(self) -> bool:
        return (self._benchmark or bool(os.environ.get("DEADLOCK_BENCH"))) and self._bench_scrolling

    def _window_geometry(self) -> tuple[int, int, int, int]:
        if self._win_geom is None:
            x = self._settings.get_int("win_x", -1)
            y = self._settings.get_int("win_y", -1)
            w = max(1100, self._settings.get_int("win_w", 1440))
            h = max(720, self._settings.get_int("win_h", 900))
            self._win_geom = self._clamp_geometry(x, y, w, h)
