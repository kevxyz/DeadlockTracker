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
from services import APP_VERSION, autostart, custom_theme, gallery, i18n, live_advisor, live_match, screen_reader, sync_service, updates
from services.audio import AudioPlayer
from services.i18n import tr
from services.paths import find_db
from services.settings import AppSettings
from services.tasks import Runner, TaskError

log = logging.getLogger("deadlock.app")

NAV_COUNT = 7
MIN_WATCH = 60
MAX_WATCH = 3600
THEME_IDS = (
    "grey-talon", "rem", "infernus", "haze", "wraith", "seven",
    "yamato", "kelvin", "dynamo", "ivy", "lady-geist", "holliday",
    "abrams", "bebop", "calico", "hidden-king", "archmother",
)
THEME_ALIASES = {"verdigris": "grey-talon"}
DEFAULT_THEME = "grey-talon"

OVERLAY_CORNERS = ("left-center", "right-center", "top-left", "top-right", "bottom-left", "bottom-right")
OVERLAY_PREVIEW_HERO = 1
OVERLAY_PREVIEW_ALLIES = (2, 3, 4, 72)
OVERLAY_PREVIEW_ENEMIES = (6, 7, 13, 31, 50, 15)
OVERLAY_POLL_MS = 1000
OVERLAY_LIVE_EVERY_S = 20.0
OVERLAY_ACTIVE_EVERY_S = 25.0
OVERLAY_ADVICE_EVERY_S = 600.0
OVERLAY_SCREEN_EVERY_S = 1.8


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
    goalsChanged = Signal()
    privacyChanged = Signal()
    miniChanged = Signal()
    overlayChanged = Signal()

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
        self._audio = AudioPlayer(self._settings, self)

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
        self._custom_theme = custom_theme.load_custom_theme()
        theme = THEME_ALIASES.get(self._settings.get_str("theme", DEFAULT_THEME), self._settings.get_str("theme", DEFAULT_THEME))
        self._theme = theme if theme in THEME_IDS or (theme == "custom" and self._custom_theme) else DEFAULT_THEME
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
        self._weekly_games_goal = min(50, max(0, self._settings.get_int("weekly_games_goal", 5)))
        self._weekly_wins_goal = min(50, max(0, self._settings.get_int("weekly_wins_goal", 3)))
        self._privacy = self._settings.get_bool("privacy_mode", False)
        self._mini = self._settings.get_bool("mini_mode", False)
        self._overlay_enabled = self._settings.get_bool("overlay_enabled", False)
        corner = self._settings.get_str("overlay_corner", "left-center")
        self._overlay_corner = corner if corner in OVERLAY_CORNERS else "left-center"
        self._overlay_preview = False
        self._overlay_tailer: live_match.ConsoleLogTailer | None = None
        self._overlay_log = live_match.LogSnapshot()
        self._overlay_log_available = False
        self._overlay_roster: dict | None = None
        self._overlay_advice: dict = {}
        self._overlay_advice_key: tuple | None = None
        self._overlay_advice_loading = False
        self._overlay_live_busy = False
        self._overlay_next_live = 0.0
        self._overlay_next_active = 0.0
        self._overlay_next_advice = 0.0
        self._overlay_active_misses = 0
        self._overlay_error = ""
        self._overlay_hidden = self._settings.get_bool("overlay_hidden", False)
        self._overlay_screen_enabled = self._settings.get_bool("overlay_screen_enabled", True)
        self._overlay_tracker = screen_reader.HudTracker()
        self._overlay_screen: dict = {}
        self._overlay_log_match_seen = 0
        self._overlay_screen_busy = False
        self._overlay_screen_next = 0.0
        self._overlay_screen_error = ""
        self._auto_update = self._settings.get_bool("auto_update_check", True)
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
        self._overlay_timer = QTimer(self)
        self._overlay_timer.setInterval(OVERLAY_POLL_MS)
        self._overlay_timer.timeout.connect(self._overlay_tick)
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

    def audio(self) -> AudioPlayer:
        return self._audio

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
        return self._win_geom

    @staticmethod
    def _clamp_geometry(x: int, y: int, w: int, h: int) -> tuple[int, int, int, int]:
        """Si la posicion guardada quedo fuera de las pantallas actuales, centra la ventana."""
        if x < 0 or y < 0:
            return -1, -1, w, h
        try:
            from PySide6.QtGui import QGuiApplication

            if QGuiApplication.instance() is None:
                return x, y, w, h
            screens = QGuiApplication.screens()
            visible = any(
                x + 120 > s.availableGeometry().x()
                and x + 120 < s.availableGeometry().x() + s.availableGeometry().width()
                and y + 40 > s.availableGeometry().y()
                and y + 40 < s.availableGeometry().y() + s.availableGeometry().height()
                for s in screens
            )
            if visible:
                return x, y, w, h
            primary = QGuiApplication.primaryScreen()
            if primary is not None:
                g = primary.availableGeometry()
                nw, nh = max(1100, min(w, g.width())), max(720, min(h, g.height()))
                return (
                    g.x() + max(0, (g.width() - nw) // 2),
                    g.y() + max(0, (g.height() - nh) // 2),
                    nw, nh,
                )
        except Exception:  # noqa: BLE001 - sin GUI usa la posicion guardada
            pass
        return x, y, w, h

    @Property(int, notify=windowChanged)
    def windowX(self) -> int:
        return self._window_geometry()[0]

    @Property(int, notify=windowChanged)
    def windowY(self) -> int:
        return self._window_geometry()[1]

    @Property(int, notify=windowChanged)
    def windowWidth(self) -> int:
        return self._window_geometry()[2]

    @Property(int, notify=windowChanged)
    def windowHeight(self) -> int:
        return self._window_geometry()[3]

    @Property(bool, notify=windowChanged)
    def windowMaximized(self) -> bool:
        return self._settings.get_bool("win_max", False)

    @Property(bool, notify=systemChanged)
    def trayAvailable(self) -> bool:
        return self._tray_available

    @Property(bool, notify=systemChanged)
    def closeToTray(self) -> bool:
        return self._close_to_tray

    @Property(bool, notify=systemChanged)
    def notifyNewMatches(self) -> bool:
        return self._notify_new

    @Property(bool, notify=systemChanged)
    def autostartEnabled(self) -> bool:
        return self._autostart

    @Property(bool, notify=updateChanged)
    def updateChecking(self) -> bool:
        return self._update_status == "checking"

    @Property(str, notify=updateChanged)
    def updateStatus(self) -> str:
        return self._update_status

    @Property(str, notify=updateChanged)
    def updateLatest(self) -> str:
        return self._update_latest

    @Property(str, notify=updateChanged)
    def updateUrl(self) -> str:
        return self._update_url

    @Property(str, notify=updateChanged)
    def updateNotes(self) -> str:
        return self._update_notes

    @Property(bool, notify=updateChanged)
    def updateAvailable(self) -> bool:
        return self._update_status == "available"

    @Property(bool, notify=updateChanged)
    def autoUpdateCheck(self) -> bool:
        return self._auto_update

    @Property(int, notify=goalsChanged)
    def weeklyGamesGoal(self) -> int:
        return self._weekly_games_goal

    @Property(int, notify=goalsChanged)
    def weeklyWinsGoal(self) -> int:
        return self._weekly_wins_goal

    @Property(bool, notify=privacyChanged)
    def privacyMode(self) -> bool:
        return self._privacy

    @Property(bool, notify=miniChanged)
    def miniMode(self) -> bool:
        return self._mini

    @Property("QVariantMap", notify=themeChanged)
    def customTheme(self) -> dict:
        return self._custom_theme or custom_theme.default_theme()

    # ------------------------------------------------------- overlay en vivo
    @Property(bool, notify=overlayChanged)
    def overlayEnabled(self) -> bool:
        return self._overlay_enabled

    @Property(str, notify=overlayChanged)
    def overlayCorner(self) -> str:
        return self._overlay_corner

    @Property(bool, notify=overlayChanged)
    def overlayPreview(self) -> bool:
        return self._overlay_preview

    @Property(bool, notify=overlayChanged)
    def overlayHidden(self) -> bool:
        return self._overlay_hidden

    @Property(bool, notify=overlayChanged)
    def overlayVisible(self) -> bool:
        if not self._overlay_enabled:
            return False
        if self._overlay_preview:
            return True
        if self._overlay_hidden:
            return False
        return self.overlayOnScreen

    @Property(bool, notify=overlayChanged)
    def overlayOnScreen(self) -> bool:
        """Hay una partida o HUD en pantalla que mostrar en el overlay."""
        return bool(
            self._overlay_roster
            or self._overlay_log.match_id > 0
            or self._overlay_screen.get("hud")
        )

    @Property(str, notify=overlayChanged)
    def overlayStatus(self) -> str:
        if self._overlay_preview:
            if self._overlay_advice_loading:
                return tr("Calculando recomendaciones…", "Computing recommendations…")
            error = self._overlay_advice.get("error") if isinstance(self._overlay_advice, dict) else ""
            if error:
                return str(error)
            return tr("Vista previa activa.", "Preview active.")
        if not self._overlay_enabled:
            return tr("Overlay desactivado.", "Overlay off.")
        if self._overlay_advice_loading:
            return tr("Calculando recomendaciones…", "Computing recommendations…")
        if self._overlay_hidden and self.overlayOnScreen:
            return tr("Overlay oculto. Pulsa F8 para mostrarlo.", "Overlay hidden. Press F8 to show it.")
        if self._overlay_roster or self._overlay_screen.get("hud"):
            error = self._overlay_advice.get("error") if isinstance(self._overlay_advice, dict) else ""
            if error:
                return str(error)
            return tr("Asistente listo para la partida.", "Advisor ready for the match.")
        if self._overlay_screen_error and not self._overlay_screen_enabled:
            return self._overlay_screen_error
        if self._overlay_log.match_id:
            return tr("Partida detectada. Leyendo el equipo enemigo…", "Match detected. Reading enemy team…")
        if self._overlay_error:
            return self._overlay_error
        return tr("Esperando partida…", "Waiting for a match…")

    @Property("QVariantMap", notify=overlayChanged)
    def overlayHero(self) -> dict:
        return self._overlay_hero_payload(self._overlay_hero_id())

    @Property("QVariantList", notify=overlayChanged)
    def overlayEnemies(self) -> list[dict]:
        out: list[dict] = []
        for raw in self._overlay_enemy_ids():
            payload = self._overlay_hero_payload(self._int_or_zero(raw))
            if payload:
                out.append(payload)
        return out

    @Property("QVariantList", notify=overlayChanged)
    def overlayAllies(self) -> list[dict]:
        out: list[dict] = []
        for raw in self._overlay_ally_ids():
            payload = self._overlay_hero_payload(self._int_or_zero(raw))
            if payload:
                out.append(payload)
        return out

    @Property(str, notify=overlayChanged)
    def overlayTeam(self) -> str:
        team = str(self._overlay_screen.get("team") or "")
        if team in ("sapphire", "amber"):
            return team
        return ""

    @Property(str, notify=overlayChanged)
    def overlayTeamName(self) -> str:
        team = self.overlayTeam
        if team == "sapphire":
            return tr("Sapphire", "Sapphire")
        if team == "amber":
            return tr("Amber", "Amber")
        return ""

    @Property("QVariantList", notify=overlayChanged)
    def overlayCore(self) -> list[dict]:
        return self._overlay_filtered("core")

    @Property("QVariantList", notify=overlayChanged)
    def overlayCounters(self) -> list[dict]:
        return self._overlay_filtered("counters")

    @Property(str, notify=overlayChanged)
    def overlayNote(self) -> str:
        if self._overlay_preview:
            return tr(
                "Vista previa con datos de ejemplo · estadísticas de los últimos 7 días.",
                "Preview with sample data · stats from the last 7 days.",
            )
        if not self._overlay_enabled:
            return tr("Overlay desactivado.", "Overlay off.")
        roster = self._overlay_roster
        screen_hud = bool(self._overlay_screen.get("hud"))
        if roster:
            if roster.get("source") == "live":
                base = tr("Plantilla en vivo · retraso de 60–90 s", "Live roster · 60–90 s delay")
            else:
                base = tr("Lista pública de partidas activas", "Public active-match list")
            count = self._int_or_zero(roster.get("player_count"))
            if 0 < count < 12:
                base += tr(f" · {count} jugadores", f" · {count} players")
            if screen_hud:
                base += tr(" · héroes leídos de tu pantalla", " · heroes read from your screen")
            return base
        if screen_hud:
            return tr(
                "Héroe y equipos leídos de la barra superior de tu pantalla · build con datos públicos de los últimos 7 días.",
                "Hero and teams read from the top HUD bar on your screen · build from public stats of the last 7 days.",
            )
        if self._overlay_log.match_id:
            return tr("Partida detectada en el registro del juego.", "Match detected in the game log.")
        return tr(
            "Entra en una partida: el overlay aparece solo. F8 lo muestra u oculta.",
            "Join a match: the overlay appears by itself. F8 shows or hides it.",
        )

    @Property(bool, notify=overlayChanged)
    def overlayLogDetected(self) -> bool:
        return self._overlay_log_available

    @Property(str, notify=overlayChanged)
    def overlayLogHint(self) -> str:
        return live_match.console_log_hint()

    @Property(bool, notify=overlayChanged)
    def overlayScreenEnabled(self) -> bool:
        return self._overlay_screen_enabled

    @Property(str, notify=overlayChanged)
    def overlayScreenStatus(self) -> str:
        if not self._overlay_screen_enabled:
            return tr("Lectura de pantalla desactivada.", "Screen reading off.")
        if self._overlay_screen_error:
            return self._overlay_screen_error
        screen = self._overlay_screen
        if screen.get("hud"):
            heroes = len(screen.get("allies") or []) + (1 if screen.get("hero_id") else 0) + len(screen.get("enemies") or [])
            text = tr(f"HUD detectado: {heroes} héroes reconocidos.", f"HUD detected: {heroes} heroes recognized.")
            name = self.overlayTeamName
            if name:
                text += tr(f" Equipo: {name}.", f" Team: {name}.")
            return text
        if self._overlay_log.match_id:
            return tr(
                "Partida detectada. Buscando la barra de héroes en pantalla…",
                "Match detected. Looking for the hero bar on screen…",
            )
        return tr(
            "Lectura automática: busca la barra de héroes del HUD en la pantalla.",
            "Automatic reading: looking for the hero bar in the HUD.",
        )

    @Slot(str, result=str)
    def maskName(self, name: str) -> str:
        """Modo privacidad: oculta nombres de jugadores para capturas o streaming."""
        text = str(name or "")
        if self._privacy and text:
            return tr("Jugador", "Player")
        return text

    @Property(str, notify=updateChanged)
    def updateMessage(self) -> str:
        if self._update_status == "checking":
            return tr("Buscando actualizaciones…", "Checking for updates…")
        if self._update_status == "available":
            return tr(
                f"Nueva versión {self._update_latest} disponible.",
                f"New version {self._update_latest} is available.",
            )
        if self._update_status == "uptodate":
            return tr(f"Tienes la última versión ({APP_VERSION}).", f"You have the latest version ({APP_VERSION}).")
        if self._update_status == "error":
            return tr("No se pudo comprobar el canal de actualizaciones.", "Could not check the update channel.")
        return tr("Comprueba si hay una versión nueva.", "Check whether a new version exists.")

    # ------------------------------------------------------------- acciones
    @Slot()
    def syncNow(self) -> None:
        if self._syncing:
            return
        if self._player is None:
            self.toastRequested.emit(
                tr("Configura tu jugador en Ajustes antes de sincronizar.", "Set your player in Settings before syncing."),
                "error",
            )
            return
        quiet = self._quiet_sync
        self._quiet_sync = False
        self._sync_quiet = quiet
        self._set_syncing(True)
        self._runner.submit(
            sync_service.sync_player_now,
            str(self._db_path),
            int(self._player),
            on_done=self._sync_done,
            on_error=self._sync_failed,
        )

    @Slot(str)
    def savePlayer(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            self.toastRequested.emit(
                tr("Escribe un jugador: ID, SteamID64, [U:1:N] o URL de Steam.",
                   "Enter a player: ID, SteamID64, [U:1:N] or Steam URL."),
                "error",
            )
            return
        if self._syncing:
            return
        self._set_syncing(True)
        self._runner.submit(
            sync_service.change_player,
            str(self._db_path),
            text,
            on_done=self._player_changed,
            on_error=self._sync_failed,
        )

    @Slot(str)
    def searchPlayer(self, query: str) -> None:
        """Busca perfiles de Steam para el asistente inicial o por ID/URL directa."""
        text = (query or "").strip()
        if not text:
            self._search_results = []
            self._search_error = ""
            self._searching = False
            self.searchChanged.emit()
            return
        if self._searching:
            return
        self._searching = True
        self._search_error = ""
        self.searchChanged.emit()
        self._runner.submit(
            sync_service.search_player,
            text,
            on_done=self._search_done,
            on_error=self._search_failed,
        )

    @Slot(int)
    def choosePlayer(self, account_id: int) -> None:
        """Elige una cuenta desde el asistente inicial: queda como jugador propio."""
        account_id = int(account_id or 0)
        if account_id > 0:
            self.savePlayer(str(account_id))

    @Slot(int)
    def openPlayer(self, account_id: int) -> None:
        """Abre el perfil de otro jugador (desde Historial o Detalle) y carga sus datos."""
        account_id = int(account_id or 0)
        if account_id <= 0 or account_id == self._player:
            return
        self._player = account_id
        self._player_name = ""
        self._player_avatar = ""
        self._rank = {}
        self.playerChanged.emit()
        self.profileChanged.emit()
        self.identityChanged.emit()
        self.viewingChanged.emit()
        self.rankChanged.emit()
        if self._watch_enabled:
            self._watch_timer.start(self._watch_interval * 1000)
        self._fetch_profile()
        self._fetch_rank()
        self._bump_data()
        self.syncNow()
        # el perfil de otro jugador se muestra en Resumen (Overview)
        if self._nav != 0:
            self._nav = 0
            self.navChanged.emit()

    @Slot()
    def backToMe(self) -> None:
        """Vuelve al perfil propio despues de ver el de otro jugador."""
        if self._own_player > 0 and self._player != self._own_player:
            self.openPlayer(self._own_player)

    @Slot(int)
    def setNav(self, index: int) -> None:
        index = max(0, min(NAV_COUNT - 1, int(index)))
        if index == self._nav:
            # pulsar Historial estando en el detalle vuelve a la lista
            if index == 1 and self._selected_match:
                self._selected_match = 0
                self.selectedMatchChanged.emit()
            return
        self._nav = index
        if index != 1 and self._selected_match:
            self._selected_match = 0
            self.selectedMatchChanged.emit()
        self.navChanged.emit()
        self._audio.play("page")

    @Slot(int)
    def openMatch(self, match_id: int) -> None:
        """Abre el detalle de una partida dentro de la pestana Historial."""
        self._selected_match = int(match_id)
        self.selectedMatchChanged.emit()
        if self._nav != 1:
            self._nav = 1
            self.navChanged.emit()
        self._audio.play("swoop")

    @Slot()
    def closeMatch(self) -> None:
        """Vuelve a la lista del Historial desde el detalle de partida."""
        if self._selected_match:
            self._selected_match = 0
            self.selectedMatchChanged.emit()
            self._audio.play("back")

    @Slot(int)
    def openHeroHistory(self, hero_id: int) -> None:
        self.heroHistoryRequested.emit(int(hero_id))
        if self._nav != 1:
            self._nav = 1
            self.navChanged.emit()

    @Slot()
    def toggleSidebar(self) -> None:
        self._sidebar_collapsed = not self._sidebar_collapsed
        self._settings.set("sidebar_collapsed", self._sidebar_collapsed)
        self.flagsChanged.emit()

    @Slot(bool)
    def setCompactMode(self, value: bool) -> None:
        value = bool(value)
        if value == self._compact:
            return
        self._compact = value
        self._settings.set("compact", value)
        self.flagsChanged.emit()

    @Slot(bool)
    def setReduceMotion(self, value: bool) -> None:
        value = bool(value)
        if value == self._reduce_motion:
            return
        self._reduce_motion = value
        self._settings.set("reduce_motion", value)
        self.flagsChanged.emit()

    @Slot(bool)
    def setPerformanceMode(self, value: bool) -> None:
        value = bool(value)
        if value == self._performance:
            return
        self._performance = value
        self._settings.set("performance", value)
        self.flagsChanged.emit()

    @Slot(bool)
    def setWatchEnabled(self, value: bool) -> None:
        value = bool(value)
        self._watch_enabled = value
        self._settings.set("watch_enabled", value)
        if value and self._player is not None:
            self._watch_timer.start(self._watch_interval * 1000)
        else:
            self._watch_timer.stop()
        self.watchChanged.emit()
        self.changed.emit()

    @Slot(int)
    def setWatchInterval(self, seconds: int) -> None:
        seconds = min(MAX_WATCH, max(MIN_WATCH, int(seconds)))
        self._watch_interval = seconds
        self._settings.set("watch_interval", seconds)
        if self._watch_timer.isActive():
            self._watch_timer.start(seconds * 1000)
        self.watchChanged.emit()

    @Slot(str)
    def setLanguage(self, code: str) -> None:
        code = "es" if str(code or "").lower().startswith("es") else "en"
        if code == self._language:
            return
        self._language = code
        self._settings.set("language", code)
        self._settings.sync()
        i18n.set_language(code)
        self.languageChanged.emit()
        self.identityChanged.emit()
        self.statusChanged.emit()
        self.updateChanged.emit()
        if self._translator_hook is not None:
            self._translator_hook(code)

    @Slot(str)
    def setTheme(self, code: str) -> None:
        code = str(code or "").strip().lower()
        code = THEME_ALIASES.get(code, code)
        if code == "custom" and not self._custom_theme:
            code = DEFAULT_THEME
        if code not in THEME_IDS and code != "custom":
            code = DEFAULT_THEME
        if code == self._theme:
            return
        self._theme = code
        self._settings.set("theme", code)
        self._sync_settings()
        self.themeChanged.emit()
        self._audio.play("swoop_theme")

    @Slot(bool)
    def setTrayAvailable(self, value: bool) -> None:
        value = bool(value)
        if value != self._tray_available:
            self._tray_available = value
            self.systemChanged.emit()

    @Slot(bool)
    def setCloseToTray(self, value: bool) -> None:
        value = bool(value)
        if value == self._close_to_tray:
            return
        self._close_to_tray = value
        self._settings.set("close_to_tray", value)
        self._sync_settings()
        self.systemChanged.emit()

    @Slot(bool)
    def setNotifyNewMatches(self, value: bool) -> None:
        value = bool(value)
        if value == self._notify_new:
            return
        self._notify_new = value
        self._settings.set("notify_new", value)
        self._sync_settings()
        self.systemChanged.emit()

    @Slot(bool)
    def setAutostart(self, value: bool) -> None:
        value = bool(value)
        if not autostart.supported():
            self.toastRequested.emit(
                tr("El inicio automático solo está disponible en Windows.",
                   "Autostart is only available on Windows."), "info",
            )
            return
        self._autostart = autostart.set_enabled(value)
        self._settings.set("autostart", self._autostart)
        self._sync_settings()
        self.systemChanged.emit()
        self.toastRequested.emit(
            tr("La app se abrirá con Windows.", "The app will start with Windows.") if self._autostart
            else tr("La app ya no se abrirá con Windows.", "The app will no longer start with Windows."),
            "ok",
        )

    @Slot(bool)
    def setAutoUpdateCheck(self, value: bool) -> None:
        value = bool(value)
        if value == self._auto_update:
            return
        self._auto_update = value
        self._settings.set("auto_update_check", value)
        self._sync_settings()
        self.updateChanged.emit()

    @Slot(int, int)
    def setWeeklyGoals(self, games: int, wins: int) -> None:
        games = min(50, max(0, int(games)))
        wins = min(50, max(0, int(wins)))
        if games == self._weekly_games_goal and wins == self._weekly_wins_goal:
            return
        self._weekly_games_goal = games
        self._weekly_wins_goal = wins
        self._settings.set("weekly_games_goal", games)
        self._settings.set("weekly_wins_goal", wins)
        self._sync_settings()
        self.goalsChanged.emit()

    @Slot(bool)
    def setPrivacyMode(self, value: bool) -> None:
        value = bool(value)
        if value == self._privacy:
            return
        self._privacy = value
        self._settings.set("privacy_mode", value)
        self._sync_settings()
        self.privacyChanged.emit()

    @Slot(bool)
    def setMiniMode(self, value: bool) -> None:
        value = bool(value)
        if value == self._mini:
            return
        self._mini = value
        self._settings.set("mini_mode", value)
        self._sync_settings()
        self.miniChanged.emit()

    @Slot()
    def toggleMiniMode(self) -> None:
        self.setMiniMode(not self._mini)

    @Slot(bool)
    def setOverlayEnabled(self, value: bool) -> None:
        value = bool(value)
        if value == self._overlay_enabled:
            return
        self._overlay_enabled = value
        self._settings.set("overlay_enabled", value)
        self._sync_settings()
        if value:
            if self._overlay_tailer is None:
                self._overlay_tailer = live_match.ConsoleLogTailer()
            else:
                self._overlay_tailer.reset()
            self._overlay_log = live_match.LogSnapshot()
            self._overlay_log_available = live_match.find_console_log() is not None
            self._overlay_next_live = 0.0
            self._overlay_next_active = 0.0
            self._overlay_next_advice = 0.0
            self._overlay_error = ""
            self._overlay_reset_screen()
            self._overlay_timer.start()
        else:
            self._overlay_timer.stop()
            self._overlay_preview = False
            self._overlay_reset()
        self.overlayChanged.emit()
        if value:
            self._overlay_tick()

    @Slot(str)
    def setOverlayCorner(self, value: str) -> None:
        corner = str(value or "").strip()
        if corner not in OVERLAY_CORNERS or corner == self._overlay_corner:
            return
        self._overlay_corner = corner
        self._settings.set("overlay_corner", corner)
        self._sync_settings()
        self.overlayChanged.emit()

    @Slot()
    def toggleOverlayPreview(self) -> None:
        preview = not self._overlay_preview
        if preview and not self._overlay_enabled:
            self.setOverlayEnabled(True)
        self._overlay_preview = preview
        if preview:
            self._overlay_roster = {
                "match_id": 0, "hero_id": OVERLAY_PREVIEW_HERO, "team": 0,
                "allies": list(OVERLAY_PREVIEW_ALLIES),
                "enemies": list(OVERLAY_PREVIEW_ENEMIES),
                "owned_item_ids": [], "player_count": 12, "source": "preview",
                "detected_by": "preview",
            }
            self._overlay_advice = {}
            self._overlay_advice_key = None
            self._overlay_advice_loading = False
            self._overlay_error = ""
            self._overlay_next_advice = 0.0
        elif self._overlay_roster and self._overlay_roster.get("detected_by") == "preview":
            self._overlay_roster = None
            self._overlay_advice = {}
            self._overlay_advice_key = None
            self._overlay_advice_loading = False
            self._overlay_error = ""
        self.overlayChanged.emit()
        if preview:
            self._overlay_maybe_fetch_advice(force=True)

    @Slot()
    def refreshOverlay(self) -> None:
        if not self._overlay_enabled:
            return
        self._overlay_next_live = 0.0
        self._overlay_next_active = 0.0
        self._overlay_next_advice = 0.0
        self._overlay_screen_next = 0.0
        if self._overlay_preview:
            self._overlay_maybe_fetch_advice(force=True)
        else:
            self._overlay_tick()
            if self._overlay_roster or self._overlay_screen.get("hud"):
                self._overlay_maybe_fetch_advice(force=True)
        self.overlayChanged.emit()

    @Slot(bool)
    def setOverlayScreenEnabled(self, value: bool) -> None:
        value = bool(value)
        if value == self._overlay_screen_enabled:
            return
        self._overlay_screen_enabled = value
        self._settings.set("overlay_screen_enabled", value)
        self._sync_settings()
        self._overlay_screen_error = ""
        self._overlay_screen_next = 0.0
        if not value:
            self._overlay_reset_screen()
        self.overlayChanged.emit()
        if value and self._overlay_enabled and not self._overlay_preview and not self._overlay_hidden:
            self._overlay_tick()

    @Slot(bool)
    def setOverlayHidden(self, value: bool) -> None:
        value = bool(value)
        if value == self._overlay_hidden:
            return
        self._overlay_hidden = value
        self._settings.set("overlay_hidden", value)
        self._sync_settings()
        self.overlayChanged.emit()
        if not value and self._overlay_enabled and not self._overlay_preview and not self._overlay_screen_busy:
            self._overlay_screen_next = 0.0
            self._overlay_tick()

    @Slot()
    def toggleOverlayHidden(self) -> None:
        """Atajo F8 y bandeja: muestra u oculta el overlay sin apagar la lectura."""
        if self._overlay_hidden:
            if not self._overlay_enabled:
                self.setOverlayEnabled(True)
            self.setOverlayHidden(False)
        else:
            self.setOverlayHidden(True)

    @staticmethod
    def _local_path(path: str) -> str:
        text = str(path or "").strip()
        if text.lower().startswith("file:"):
            local = QUrl(text).toLocalFile()
            if local:
                return str(Path(local))
        return text

    def _apply_custom_theme(self, data: dict, play: bool = False) -> dict:
        """Valida, guarda y aplica el tema personalizado como tema activo."""
        saved = custom_theme.save_custom_theme(data)
        self._custom_theme = saved
        self._theme = "custom"
        self._settings.set("theme", "custom")
        self._sync_settings()
        self.themeChanged.emit()
        if play:
            self._audio.play("swoop_theme")
        return saved

    def _custom_base(self) -> dict:
        base = dict(self._custom_theme or custom_theme.default_theme())
        base["colors"] = dict(base.get("colors") or custom_theme.DEFAULT_COLORS)
        base["icons"] = dict(base.get("icons") or {})
        return base

    @Slot(str, str, result=bool)
    def setCustomThemeColor(self, key: str, value: str) -> bool:
        """Cambia un color de la paleta personalizada y lo aplica en vivo."""
        key = str(key or "").strip()
        if key not in custom_theme.COLOR_KEYS:
            return False
        base = self._custom_base()
        base["colors"][key] = str(value or "").strip()
        try:
            self._apply_custom_theme(base)
        except ValueError:
            return False
        return True

    @Slot(str, result=bool)
    def setCustomThemeName(self, name: str) -> bool:
        base = self._custom_base()
        base["name"] = str(name or "")
        try:
            self._apply_custom_theme(base)
        except ValueError:
            return False
        return True

    @Slot(str, result=bool)
    def setCustomThemeBackground(self, path: str) -> bool:
        """Elige la imagen de fondo del tema personalizado (vacío la quita)."""
        base = self._custom_base()
        base["background"] = self._local_path(path)
        try:
            self._apply_custom_theme(base)
        except ValueError:
            return False
        return True

    @Slot(str, str, result=bool)
    def setCustomThemeIcon(self, name: str, path: str) -> bool:
        """Reemplaza un icono por una imagen propia (vacío lo devuelve al de fábrica)."""
        key = str(name or "").strip().lower()
        base = self._custom_base()
        icons = base["icons"]
        local = self._local_path(path)
        if local:
            icons[key] = local
        else:
            icons.pop(key, None)
        try:
            self._apply_custom_theme(base)
        except ValueError:
            return False
        return True

    @Slot(result=bool)
    def resetCustomTheme(self) -> bool:
        """Devuelve la paleta, el fondo y los iconos personalizados a su valor base."""
        try:
            self._apply_custom_theme(custom_theme.default_theme(), play=True)
        except ValueError:
            return False
        self.toastRequested.emit(tr("Tema personalizado restablecido.", "Custom theme reset."), "ok")
        return True

    @Slot(str, result=bool)
    def importCustomTheme(self, path: str) -> bool:
        """Valida y guarda un tema JSON; lo aplica como tema activo."""
        try:
            theme = custom_theme.import_theme(path)
            self._apply_custom_theme(theme)
        except ValueError as err:
            self.toastRequested.emit(tr(f"Tema no válido: {err}", f"Invalid theme: {err}"), "error")
            return False
        self._audio.play("swoop_theme")
        self.toastRequested.emit(tr("Tema personalizado importado.", "Custom theme imported."), "ok")
        return True

    @Slot(str, result=bool)
    def exportCustomTheme(self, path: str) -> bool:
        """Exporta la paleta personalizada actual (o la de fábrica) a un JSON."""
        try:
            custom_theme.export_theme(self._custom_theme or custom_theme.default_theme(), path)
        except (OSError, ValueError) as err:
            self.toastRequested.emit(tr(f"No se pudo exportar el tema: {err}", f"Could not export theme: {err}"), "error")
            return False
        self.toastRequested.emit(tr(f"Tema exportado a {path}", f"Theme exported to {path}"), "ok")
        return True

    @Slot()
    def checkForUpdate(self) -> None:
        if self._update_status == "checking":
            return
        self._update_status = "checking"
        self.updateChanged.emit()
        self._runner.submit(
            updates.check_update,
            APP_VERSION,
            updates.update_url(self._settings.get_str("update_url", "")),
            on_done=self._update_done,
            on_error=self._update_failed,
        )

    @Slot()
    def openUpdateUrl(self) -> None:
        if self._update_url:
            QDesktopServices.openUrl(QUrl(self._update_url))

    @Slot()
    def onWindowActive(self) -> None:
        """La ventana vuelve al frente: sincroniza en segundo plano si los datos estan viejos."""
        if not self._watch_enabled or self._syncing or self._player is None:
            return
        stale = int(time.time()) - self._last_sync
        if stale >= max(MIN_WATCH, min(self._watch_interval, 300)):
            self._auto_sync()

    @Slot()
    def startBackground(self) -> None:
        """Arranque normal: comprobacion de actualizaciones y sincronizacion inicial."""
        if self._auto_update:
            QTimer.singleShot(2500, self.checkForUpdate)
        if self._player is not None:
            stale = int(time.time()) - self._last_sync
            if self._last_sync == 0 or stale >= 300:
                QTimer.singleShot(1200, self._auto_sync)
        if self._overlay_enabled:
            if self._overlay_tailer is None:
                self._overlay_tailer = live_match.ConsoleLogTailer()
            self._overlay_log_available = live_match.find_console_log() is not None
            self._overlay_next_live = 0.0
            self._overlay_next_active = 0.0
            self._overlay_timer.start()

    @Slot(int, int, int, int, bool)
    def saveWindow(self, x: int, y: int, w: int, h: int, maximized: bool) -> None:
        self._settings.set("win_x", int(x))
        self._settings.set("win_y", int(y))
        self._settings.set("win_w", int(w))
        self._settings.set("win_h", int(h))
        self._settings.set("win_max", bool(maximized))
        self._sync_settings()

    @Slot()
    def shutdown(self) -> None:
        self._watch_timer.stop()
        self._status_timer.stop()
        self._overlay_timer.stop()
        self._audio.shutdown()
        self._sync_settings()

    # ------------------------------------------------------------- internos
    def _sync_settings(self) -> None:
        try:
            self._settings.sync()
        except Exception as err:  # noqa: BLE001
            log.warning("no se pudieron guardar ajustes: %s", err)

    def _set_syncing(self, value: bool) -> None:
        self._syncing = value
        self.syncingChanged.emit()
        self.statusChanged.emit()

    def _auto_sync(self) -> None:
        if self._syncing or self._player is None:
            return
        self._quiet_sync = True
        self.syncNow()

    def _update_done(self, result: Any) -> None:
        data = result if isinstance(result, dict) else {}
        self._update_latest = str(data.get("latest") or "")
        self._update_url = str(data.get("url") or "")
        self._update_notes = str(data.get("notes") or "")
        if data.get("available"):
            self._update_status = "available"
            self.toastRequested.emit(
                tr(f"Nueva versión {self._update_latest} disponible.",
                   f"New version {self._update_latest} is available."), "info",
            )
        elif data.get("error") and not data.get("latest"):
            self._update_status = "error"
        else:
            self._update_status = "uptodate"
        self.updateChanged.emit()

    def _update_failed(self, _err: Any) -> None:
        self._update_status = "error"
        self.updateChanged.emit()

    def _player_changed(self, account_id: int) -> None:
        self._set_syncing(False)
        self._assign_player(int(account_id), own=True)
        self.toastRequested.emit(tr("Jugador actualizado. Sincronizando…", "Player updated. Syncing…"), "info")
        self.syncNow()

    def _assign_player(self, account_id: int, own: bool = False) -> None:
        was_other = self.viewingOther
        changed = False
        if own and account_id != self._own_player:
            self._own_player = account_id
            self._settings.set("player", account_id)
            self._sync_settings()
            changed = True
        if account_id != self._player or changed:
            if account_id != self._player:
                self._player = account_id
                self._player_name = ""
                self._player_avatar = ""
                self._rank = {}
                self._fetch_profile()
                self._fetch_rank()
                self.rankChanged.emit()
                self.profileChanged.emit()
                changed = True
            self.playerChanged.emit()
            self.identityChanged.emit()
        if own:
            self.searchChanged.emit()
        if changed or was_other != self.viewingOther:
            self.viewingChanged.emit()
        if self._watch_enabled:
            self._watch_timer.start(self._watch_interval * 1000)
        self._bump_data()

    def _bump_data(self) -> None:
        self._revision += 1
        self.dataRevisionChanged.emit()
        self.dataChanged.emit()

    def _sync_done(self, result: dict) -> None:
        self._set_syncing(False)
        if self._offline:
            self._offline = False
            self.offlineChanged.emit()
        self._last_sync = int(time.time())
        self._settings.set("last_sync", self._last_sync)
        self._sync_settings()
        self.statusChanged.emit()
        if int(result.get("account_id", 0)) != self._player:
            self._assign_player(int(result["account_id"]), own=self._own_player == 0)
        else:
            self._bump_data()
        quiet = self._sync_quiet
        self._sync_quiet = False
        new, total = int(result.get("new", 0)), int(result.get("total", 0))
        if new:
            msg = tr(
                f"Sincronización completa: {new} partida{'s' if new != 1 else ''} nueva{'s' if new != 1 else ''} · {total} guardadas.",
                f"Sync complete: {new} new match{'es' if new != 1 else ''} · {total} saved.",
            )
            self.newMatchesFound.emit(new, total)
            self._audio.play("notify")
            self.toastRequested.emit(msg, "ok")
        elif not quiet:
            msg = tr(f"Sin partidas nuevas · {total} guardadas.", f"No new matches · {total} saved.")
            self.toastRequested.emit(msg, "ok")
        log.info("sync ok: %s", result)

    def _sync_failed(self, err: Any) -> None:
        self._set_syncing(False)
        quiet = self._sync_quiet
        self._sync_quiet = False
        kind = getattr(err, "kind", "error")
        message = getattr(err, "message", str(err))
        if kind == "offline":
            if not self._offline:
                self._offline = True
                self.offlineChanged.emit()
            if not quiet:
                self.toastRequested.emit(tr(f"Sin conexión: {message}", f"Offline: {message}"), "error")
        elif not quiet:
            self.toastRequested.emit(tr(f"Error: {message}", f"Error: {message}"), "error")
        log.warning("tarea fallida (%s): %s", kind, message)

    def _search_done(self, data: Any) -> None:
        self._searching = False
        results = data if isinstance(data, list) else []
        self._search_results = [item for item in results if isinstance(item, dict)]
        self._search_error = ""
        self.searchChanged.emit()

    def _search_failed(self, err: Any) -> None:
        self._searching = False
        self._search_results = []
        self._search_error = getattr(err, "message", str(err))
        self.searchChanged.emit()

    def _fetch_profile(self) -> None:
        if self._player is None:
            return
        player = int(self._player)
        self._runner.submit(
            sync_service.load_profile,
            player,
            on_done=lambda data, p=player: self._profile_done(p, data),
            on_error=lambda _err: None,
        )

    def _fetch_rank(self) -> None:
        if self._player is None:
            return
        player = int(self._player)
        self._runner.submit(
            sync_service.load_rank,
            player,
            on_done=lambda data, p=player: self._rank_done(p, data),
            on_error=lambda _err: None,
        )

    def _rank_done(self, player: int, data: Any) -> None:
        if player != self._player:
            return
        rank = data if isinstance(data, dict) else {}
        if rank != self._rank:
            self._rank = rank
            self.rankChanged.emit()

    def _profile_done(self, player: int, data: Any) -> None:
        if player != self._player or not isinstance(data, dict):
            return
        changed = False
        name = str(data.get("name") or "")
        if name and name != self._player_name:
            self._player_name = name
            changed = True
        avatar_path = data.get("avatar_path") or ""
        if avatar_path and os.path.isfile(str(avatar_path)):
            avatar = Path(str(avatar_path)).resolve().as_uri()
        else:
            avatar = str(data.get("avatar_url") or "")
        if avatar != self._player_avatar:
            self._player_avatar = avatar
            changed = True
        if changed:
            self.profileChanged.emit()
            self.identityChanged.emit()

    def _watch_tick(self) -> None:
        if not self._syncing and self._player is not None:
            self.syncNow()

    # ---------------------------------------------------- overlay: internos
    @staticmethod
    def _int_or_zero(value: Any) -> int:
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    def _overlay_hero_id(self) -> int:
        screen_hero = self._int_or_zero(self._overlay_screen.get("hero_id"))
        if screen_hero > 0:
            return screen_hero
        if self._overlay_roster:
            return self._int_or_zero(self._overlay_roster.get("hero_id"))
        key = getattr(self._overlay_log, "hero_key", "")
        return live_match.hero_id_for_key(key) if key else 0

    def _overlay_hero_payload(self, hero_id: int) -> dict:
        hid = self._int_or_zero(hero_id)
        if hid <= 0:
            return {}
        try:
            for hero in gallery.heroes():
                if int(hero.get("id") or 0) == hid:
                    minimap = str(hero.get("minimap") or "")
                    card = str(hero.get("card") or "")
                    small = str(hero.get("small") or "")
                    return {
                        "id": hid,
                        "name": str(hero.get("name") or ""),
                        "icon": minimap or card or small,
                        "minimap": minimap or card or small,
                        "card": card or small,
                        "art": str(hero.get("top") or card or small),
                        "accent": str(hero.get("color") or ""),
                    }
        except Exception as err:  # noqa: BLE001
            log.info("no se pudo leer el catalogo de heroes: %s", err)
        return {"id": hid, "name": f"Hero {hid}", "icon": "", "minimap": "", "card": "", "art": "", "accent": ""}

    def _overlay_enemy_ids(self) -> list[int]:
        roster = self._overlay_roster or {}
        out: list[int] = []
        for raw in roster.get("enemies") or []:
            value = self._int_or_zero(raw)
            if value > 0 and value not in out:
                out.append(value)
        if out:
            return out
        out = []
        for raw in self._overlay_screen.get("enemies") or []:
            value = self._int_or_zero(raw)
            if value > 0 and value not in out:
                out.append(value)
        return out

    def _overlay_ally_ids(self) -> list[int]:
        hero_id = self._overlay_hero_id()
        roster = self._overlay_roster or {}
        out: list[int] = []
        for raw in roster.get("allies") or []:
            value = self._int_or_zero(raw)
            if value > 0 and value != hero_id and value not in out:
                out.append(value)
        if out:
            return out
        out = []
        for raw in self._overlay_screen.get("allies") or []:
            value = self._int_or_zero(raw)
            if value > 0 and value != hero_id and value not in out:
                out.append(value)
        return out

    def _overlay_reset_screen(self) -> None:
        self._overlay_tracker.reset()
        self._overlay_screen = {}
        self._overlay_screen_error = ""
        self._overlay_screen_next = 0.0

    def _overlay_screen_tick(self, now: float) -> None:
        if (
            not self._overlay_screen_enabled
            or not self._overlay_enabled
            or self._overlay_preview
            or self._overlay_hidden
        ):
            return
        if self._overlay_screen_busy or now < self._overlay_screen_next:
            return
        self._overlay_screen_next = now + OVERLAY_SCREEN_EVERY_S
        capture = screen_reader.capture_top_bar()
        if capture is None:
            self._overlay_screen_error = tr(
                "No se pudo capturar la pantalla; se reintenta…",
                "Could not capture the screen; retrying…",
            )
            self.overlayChanged.emit()
            return
        self._overlay_screen_busy = True
        self._overlay_screen_error = ""
        self._runner.submit(
            screen_reader.read_top_bar,
            capture,
            on_done=self._overlay_screen_done,
            on_error=self._overlay_screen_failed,
        )

    def _overlay_screen_done(self, result: Any) -> None:
        self._overlay_screen_busy = False
        if not self._overlay_enabled or self._overlay_preview:
            return
        if not isinstance(result, dict):
            return
        if result.get("error") and not result.get("slots"):
            self._overlay_screen_error = tr(
                "Lectura de pantalla no disponible; se reintenta…",
                "Screen reading not available; retrying…",
            )
            self.overlayChanged.emit()
            return
        snap = self._overlay_tracker.update(result)
        self._overlay_screen_error = ""
        if snap != self._overlay_screen:
            self._overlay_screen = snap
            self.overlayChanged.emit()
            self._overlay_maybe_fetch_advice()

    def _overlay_screen_failed(self, err: Any) -> None:
        self._overlay_screen_busy = False
        log.info("fallo al reconocer la pantalla: %s", err)
        self._overlay_screen_next = time.monotonic() + 5.0

    def _overlay_owned_ids(self) -> set[int]:
        roster = self._overlay_roster or {}
        out: set[int] = set()
        for raw in roster.get("owned_item_ids") or []:
            try:
                out.add(int(raw))
            except (TypeError, ValueError):
                continue
        return out

    def _overlay_filtered(self, key: str) -> list[dict]:
        rows = self._overlay_advice.get(key) if isinstance(self._overlay_advice, dict) else None
        if not isinstance(rows, list):
            return []
        owned = self._overlay_owned_ids()
        out: list[dict] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            if self._int_or_zero(row.get("itemId")) in owned:
                continue
            out.append(row)
        return out

    def _overlay_clear_roster(self) -> None:
        self._overlay_roster = None
        self._overlay_advice = {}
        self._overlay_advice_key = None
        self._overlay_advice_loading = False
        self._overlay_error = ""
        self._overlay_active_misses = 0

    def _overlay_reset(self) -> None:
        self._overlay_clear_roster()
        self._overlay_reset_screen()
        self._overlay_log = live_match.LogSnapshot()
        self._overlay_log_match_seen = 0

    def _overlay_desired_advice_key(self) -> tuple | None:
        roster = self._overlay_roster
        if not self._overlay_preview and not self._overlay_enabled:
            return None
        hero_id = self._overlay_hero_id()
        if hero_id <= 0:
            return None
        enemies: list[int] = []
        for raw in self._overlay_enemy_ids():
            value = self._int_or_zero(raw)
            if value > 0 and value != hero_id and value not in enemies:
                enemies.append(value)
        if not enemies:
            return None
        enemies.sort()
        return (hero_id, tuple(enemies))

    def _overlay_maybe_fetch_advice(self, force: bool = False) -> None:
        key = self._overlay_desired_advice_key()
        if key is None or self._overlay_advice_loading:
            return
        now = time.monotonic()
        if key != self._overlay_advice_key:
            self._overlay_advice_key = key
            self._overlay_advice = {}
            self._overlay_next_advice = 0.0
            self.overlayChanged.emit()
        if not force and now < self._overlay_next_advice:
            return
        self._overlay_advice_loading = True
        self._overlay_next_advice = now + 60.0
        self.overlayChanged.emit()
        hero_id, enemies = key
        self._runner.submit(
            live_advisor.recommend,
            hero_id,
            list(enemies),
            on_done=lambda res, k=key: self._overlay_advice_done(k, res),
            on_error=lambda err, k=key: self._overlay_advice_failed(k, err),
        )

    def _overlay_advice_done(self, key: tuple, result: Any) -> None:
        self._overlay_advice_loading = False
        if key != self._overlay_advice_key:
            self._overlay_maybe_fetch_advice()
            return
        data = result if isinstance(result, dict) else {}
        self._overlay_advice = data
        self._overlay_next_advice = time.monotonic() + (
            60.0 if data.get("error") else OVERLAY_ADVICE_EVERY_S
        )
        self.overlayChanged.emit()

    def _overlay_advice_failed(self, key: tuple, err: Any) -> None:
        self._overlay_advice_loading = False
        if key != self._overlay_advice_key:
            return
        self._overlay_advice = {
            "error": tr(
                "No se pudieron cargar las recomendaciones.",
                "Could not load recommendations.",
            )
        }
        self._overlay_next_advice = time.monotonic() + 60.0
        self.overlayChanged.emit()

    def _overlay_live_done(self, result: Any) -> None:
        self._overlay_live_busy = False
        if not self._overlay_enabled or self._overlay_preview:
            return
        log_match = int(self._overlay_log.match_id or 0)
        if not isinstance(result, dict):
            self._overlay_next_live = time.monotonic() + 12.0
            if log_match and not self._overlay_error:
                self._overlay_error = tr(
                    "La transmisión en vivo aún no responde. Se reintenta…",
                    "Live broadcast not responding yet. Retrying…",
                )
                self.overlayChanged.emit()
            return
        match_id = self._int_or_zero(result.get("match_id"))
        if log_match and match_id and match_id != log_match:
            return
        ctx = dict(result)
        ctx["detected_by"] = "log" if log_match else "active"
        self._overlay_roster = ctx
        self._overlay_error = ""
        self._overlay_next_live = time.monotonic() + OVERLAY_LIVE_EVERY_S
        self._overlay_maybe_fetch_advice()
        self.overlayChanged.emit()

    def _overlay_live_failed(self, err: Any) -> None:
        self._overlay_live_busy = False
        if not self._overlay_enabled:
            return
        self._overlay_next_live = time.monotonic() + 12.0
        self._overlay_error = getattr(err, "message", "") or tr(
            "Sin conexión con la API. Se reintenta…",
            "No connection to the API. Retrying…",
        )
        self.overlayChanged.emit()

    def _overlay_active_done(self, result: Any) -> None:
        self._overlay_live_busy = False
        if not self._overlay_enabled or self._overlay_preview:
            return
        if self._overlay_log.match_id > 0:
            self._overlay_next_live = 0.0
            return
        ctx = None
        if isinstance(result, dict):
            try:
                ctx = live_match.build_context(
                    result.get("players"), self._int_or_zero(self._own_player), 0
                )
            except Exception:  # noqa: BLE001
                ctx = None
        if ctx:
            ctx["match_id"] = self._int_or_zero(result.get("match_id"))
            ctx["source"] = str(result.get("source") or "active")
            ctx["detected_by"] = "active"
            self._overlay_active_misses = 0
            self._overlay_roster = ctx
            self._overlay_error = ""
            self._overlay_next_active = time.monotonic() + OVERLAY_ACTIVE_EVERY_S
            self._overlay_maybe_fetch_advice()
            self.overlayChanged.emit()
            return
        self._overlay_active_misses += 1
        if (
            self._overlay_active_misses >= 2
            and self._overlay_roster
            and self._overlay_roster.get("detected_by") == "active"
        ):
            self._overlay_clear_roster()
            self.overlayChanged.emit()

    def _overlay_active_failed(self, err: Any) -> None:
        self._overlay_live_busy = False
        if not self._overlay_enabled:
            return
        self._overlay_active_misses += 1
        if (
            self._overlay_active_misses >= 2
            and self._overlay_roster
            and self._overlay_roster.get("detected_by") == "active"
        ):
            self._overlay_clear_roster()
        self._overlay_next_active = time.monotonic() + OVERLAY_ACTIVE_EVERY_S
        self.overlayChanged.emit()

    def _overlay_tick(self) -> None:
        if not self._overlay_enabled:
            return
        if self._overlay_preview:
            self._overlay_maybe_fetch_advice()
            return
        now = time.monotonic()
        try:
            if self._overlay_tailer is None:
                self._overlay_tailer = live_match.ConsoleLogTailer()
            snap = self._overlay_tailer.poll()
        except Exception as err:  # noqa: BLE001 - el overlay nunca rompe la app
            log.info("no se pudo leer el registro del juego: %s", err)
            snap = live_match.LogSnapshot()
        available = self._overlay_tailer is not None and self._overlay_tailer.path is not None
        if available != self._overlay_log_available:
            self._overlay_log_available = available
            self.overlayChanged.emit()
        if snap != self._overlay_log:
            self._overlay_log = snap
            self.overlayChanged.emit()
        log_match = int(snap.match_id or 0)
        roster = self._overlay_roster
        if roster and roster.get("detected_by") != "preview":
            roster_match = self._int_or_zero(roster.get("match_id"))
            if log_match and roster_match != log_match:
                self._overlay_clear_roster()
            elif not log_match and roster.get("detected_by") == "log":
                self._overlay_clear_roster()
        if log_match > 0:
            if not self._overlay_live_busy and now >= self._overlay_next_live:
                self._overlay_live_busy = True
                self._overlay_next_live = now + OVERLAY_LIVE_EVERY_S
                account = self._int_or_zero(self._own_player)
                hero_fallback = live_match.hero_id_for_key(snap.hero_key) if snap.hero_key else 0
                prev_match = self._int_or_zero((self._overlay_roster or {}).get("match_id"))
                timeout = 25.0 if prev_match == log_match else 60.0
                self._runner.submit(
                    live_match.resolve_match,
                    log_match,
                    account,
                    hero_fallback,
                    timeout,
                    on_done=self._overlay_live_done,
                    on_error=self._overlay_live_failed,
                )
        else:
            account = self._int_or_zero(self._own_player)
            if account > 0 and not self._overlay_live_busy and now >= self._overlay_next_active:
                self._overlay_live_busy = True
                self._overlay_next_active = now + OVERLAY_ACTIVE_EVERY_S
                self._runner.submit(
                    live_match.find_active_match,
                    account,
                    on_done=self._overlay_active_done,
                    on_error=self._overlay_active_failed,
                )
        if log_match > 0 and self._overlay_log_match_seen != log_match:
            self._overlay_log_match_seen = log_match
            self._overlay_reset_screen()
            self.overlayChanged.emit()
        self._overlay_screen_tick(now)
        self._overlay_maybe_fetch_advice()
