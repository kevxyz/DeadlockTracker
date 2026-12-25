"""Sonidos de interfaz: efectos oficiales de Deadlock con volumen bajo por defecto.

- Un sonido por clave (hover, click, page...) con un pequeno intervalo para no repetirse.
- Pool de reproductores: nunca se cortan ni se solapan; si todos estan ocupados se omite.
- Volumen y silencio se guardan en settings.ini.
- En segundo plano o al minimizar se silencia todo (setSuspended(true)).
"""
from __future__ import annotations

import logging
import time
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from services.paths import ASSETS_DIR
from services.settings import AppSettings

log = logging.getLogger("deadlock.audio")

SOUND_DIR = ASSETS_DIR / "sounds"

# Clave -> archivo en assets/sounds (curados desde /v1/assets/sounds).
SOUND_FILES: dict[str, str] = {
    "hover": "hover.mp3",
    "hover_card": "hover_card.mp3",
    "click": "click.mp3",
    "click_press": "click_press.mp3",
    "back": "back.mp3",
    "page": "page.mp3",
    "swoop": "swoop.mp3",
    "swoop_theme": "swoop_theme.mp3",
    "whoosh": "whoosh.mp3",
    "loading": "loading.mp3",
    "spin": "spin.mp3",
    "victory": "victory.mp3",
    "defeat": "defeat.mp3",
    "hero_select": "hero_select.mp3",
    "hero_select_play": "hero_select_play.mp3",
    "hero_enter": "hero_enter.mp3",
    "rank_up": "rank_up.mp3",
    "rank_down": "rank_down.mp3",
    "notify": "notify.mp3",
    "match_start": "match_start.mp3",
    "match_end": "match_end.mp3",
}

# Separacion minima entre repeticiones del mismo sonido (segundos).
DEBOUNCE: dict[str, float] = {
    "hover": 0.10,
    "hover_card": 0.10,
    "hero_select": 0.12,
    "click": 0.04,
    "click_press": 0.04,
    "page": 0.15,
    "notify": 1.5,
    "loading": 1.0,
    "victory": 0.5,
    "defeat": 0.5,
}

DEFAULT_VOLUME = 35
MAX_PLAYERS = 6


class AudioPlayer(QObject):
    """Motor de sonido unico de la app; se expone a QML como singleton `Audio`."""

    volumeChanged = Signal()
    mutedChanged = Signal()
    suspendedChanged = Signal()

    def __init__(self, settings: AppSettings | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._settings = settings
        self._volume = self._load_volume()
        self._muted = bool(settings.get_bool("sound_muted", False)) if settings else False
        self._suspended = False
        self._players: list[Any] = []
        self._outputs: list[Any] = []
        self._last_play: dict[str, float] = {}
        self._missing: set[str] = set()
        self._closed = False

    def _load_volume(self) -> int:
        if not self._settings:
            return DEFAULT_VOLUME
        return max(0, min(100, self._settings.get_int("sound_volume", DEFAULT_VOLUME)))

    # ------------------------------------------------------------ propiedades
    @Property(int, notify=volumeChanged)
    def volume(self) -> int:
        return self._volume

    @Property(bool, notify=mutedChanged)
    def muted(self) -> bool:
        return self._muted

    @Property(bool, notify=suspendedChanged)
    def suspended(self) -> bool:
        return self._suspended

    # --------------------------------------------------------------- acciones
    @Slot(int)
    def setVolume(self, value: int) -> None:
        try:
            value = int(value)
        except (TypeError, ValueError):
            return
        value = max(0, min(100, value))
        if value == self._volume:
            return
        self._volume = value
        if self._settings:
            self._settings.set("sound_volume", value)
            self._sync_settings()
        self._apply_output_volume()
        self.volumeChanged.emit()

    @Slot(bool)
    def setMuted(self, value: bool) -> None:
        value = bool(value)
        if value == self._muted:
            return
        self._muted = value
        if self._settings:
            self._settings.set("sound_muted", value)
            self._sync_settings()
        if value:
            self.stopAll()
        self.mutedChanged.emit()

    @Slot()
    def toggleMuted(self) -> None:
        self.setMuted(not self._muted)

    @Slot(bool)
    def setSuspended(self, value: bool) -> None:
        """Silencio total en segundo plano o durante una partida."""
        value = bool(value)
        if value == self._suspended:
            return
        self._suspended = value
        if value:
            self.stopAll()
        self.suspendedChanged.emit()

    @Slot()
    def preview(self) -> None:
        """Reproduce una muestra con el volumen actual (boton Probar)."""
        self._last_play.pop("click", None)
        self.play("click")

    @Slot(str)
    def play(self, key: str) -> None:
        name = str(key or "").strip().lower()
        if name not in SOUND_FILES or self._closed:
            return
        if self._muted or self._suspended or self._volume <= 0:
            return
        now = time.monotonic()
        gap = DEBOUNCE.get(name, 0.05)
        if now - self._last_play.get(name, 0.0) < gap:
            return
        path = SOUND_DIR / SOUND_FILES[name]
        if not path.is_file():
            if name not in self._missing:
                self._missing.add(name)
                log.warning("sonido no encontrado: %s", path)
            return
        if not self._ensure_players():
            return
        slot = self._free_slot()
        if slot is None:
            return
        self._last_play[name] = now
        player = self._players[slot]
        if name in ("victory", "defeat"):
            self.stopAll()
        player.stop()
        player.setSource(QUrl.fromLocalFile(str(path)))
        player.play()

    @Slot()
    def stopAll(self) -> None:
        for player in self._players:
            try:
                player.stop()
            except Exception:  # noqa: BLE001 - un reproductor ya destruido no bloquea
                pass

    def shutdown(self) -> None:
        self._closed = True
        self.stopAll()
        self._players.clear()
        self._outputs.clear()

    # --------------------------------------------------------------- internos
    def _sync_settings(self) -> None:
        try:
            if self._settings:
                self._settings.sync()
        except Exception as err:  # noqa: BLE001
            log.warning("no se pudieron guardar ajustes de sonido: %s", err)

    def _ensure_players(self) -> bool:
        if self._players:
            return True
        try:
            from PySide6.QtCore import QCoreApplication
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except Exception as err:  # noqa: BLE001 - sin QtMultimedia la app sigue sin sonido
            log.warning("QtMultimedia no disponible: %s", err)
            return False
        if QCoreApplication.instance() is None:
            return False
        try:
            for _ in range(MAX_PLAYERS):
                output = QAudioOutput(self)
                player = QMediaPlayer(self)
                player.setAudioOutput(output)
                self._outputs.append(output)
                self._players.append(player)
        except Exception as err:  # noqa: BLE001
            log.warning("no se pudo iniciar el audio: %s", err)
            self._players.clear()
            self._outputs.clear()
            return False
        self._apply_output_volume()
        return True

    def _apply_output_volume(self) -> None:
        # curva cuadratica: el 35 % por defecto suena suave
        level = (self._volume / 100.0) ** 2
        for output in self._outputs:
            try:
                output.setVolume(level)
            except Exception:  # noqa: BLE001
                pass

    def _free_slot(self) -> int | None:
        from PySide6.QtMultimedia import QMediaPlayer

        playing = QMediaPlayer.PlaybackState.PlayingState
        for index, player in enumerate(self._players):
            try:
                if player.playbackState() != playing:
                    return index
            except Exception:  # noqa: BLE001
                continue
        return None
