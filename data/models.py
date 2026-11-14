"""Modelos Qt: historial paginado (QAbstractListModel) y tabla de heroes."""
from __future__ import annotations

from datetime import datetime
from typing import Any

import deadlock_tracker as dt
from PySide6.QtCore import QAbstractListModel, QModelIndex, QObject, Qt, Signal

from data import database, insights
from data.game import hero_visual, match_mode_kind, queue_label
from data.roster import decorate_roster
from services.i18n import tr


def _thousands(value: Any) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.0f}".replace(",", ".")


def decorate_match(row: dict, players: list[dict] | None = None) -> dict:
    """Fila de SQLite -> dict listo para QML."""
    name = row.get("hero_name") or "?"
    visual = hero_visual(name)
    ts = row.get("start_time")
    when = datetime.fromtimestamp(ts) if ts else None
    won = row.get("won")
    k, d, a = row.get("kills"), row.get("deaths"), row.get("assists")
    kda = ((k or 0) + (a or 0)) / max(d or 0, 1)
    players = players or []
    rating = insights.match_rating(row)
    return {
        "matchId": int(row["match_id"]),
        "heroId": int(row["hero_id"]) if row.get("hero_id") is not None else -1,
        "heroName": name,
        "heroKey": visual["key"],
        "accent": visual["accent"],
        "art": visual["art"],
        "startTime": int(ts) if ts else 0,
        "dateText": when.strftime("%d/%m/%Y") if when else "—",
        "timeText": when.strftime("%H:%M") if when else "",
        "won": 1 if won else (0 if won is not None else -1),
        "resultText": tr("V", "W") if won else (tr("D", "L") if won is not None else "?"),
        "kills": int(k or 0),
        "deaths": int(d or 0),
        "assists": int(a or 0),
        "kdaText": dt.fmt(kda, ".2f"),
        "durationText": dt.fmt_dur(row.get("duration_s")),
        "netWorth": int(row.get("net_worth") or 0),
        "soulsText": _thousands(row.get("net_worth")),
        "modeLabel": queue_label(row.get("game_mode"), row.get("match_mode")),
        "modeKey": match_mode_kind(row.get("game_mode"), row.get("match_mode")),
        "level": int(row.get("hero_level") or 0),
        "abandoned": 1 if (row.get("abandoned_time_s") or 0) > 0 else 0,
        "players": players,
        "hasPlayers": 1 if players else 0,
        "ratingScore": rating["score"],
        "ratingGrade": rating["grade"],
        "ratingLabel": rating["label"],
    }


class MatchListModel(QAbstractListModel):
    """Partidas del historial: paginas de SQLite con carga incremental."""

    ROLE_KEYS = (
        "matchId", "heroId", "heroName", "heroKey", "accent", "art", "startTime",
        "dateText", "timeText", "won", "resultText", "kills", "deaths", "assists",
        "kdaText", "durationText", "netWorth", "soulsText", "modeLabel", "modeKey", "level", "abandoned",
        "players", "hasPlayers", "ratingScore", "ratingGrade", "ratingLabel",
    )
    totalChanged = Signal()
    rostersNeeded = Signal(object)  # lista de match_id sin plantilla local

    def __init__(self, db_path: Any = None, parent: QObject | None = None):
        super().__init__(parent)
        self._db_path = db_path
        self._conn = None
        self._account_id: int | None = None
        self._filter = database.MatchFilter()
        self._rows: list[dict] = []
        self._total = 0
        self._now: float | None = None  # inyectable en tests

    # -- configuracion -----------------------------------------------------
    def _connection(self):
        if self._conn is None:
            self._conn = database.connect(self._db_path)
        return self._conn

    def set_account(self, account_id: int | None) -> None:
        if account_id == self._account_id:
            return
        self._account_id = account_id
        self.reload()

    def set_filter(self, f: database.MatchFilter) -> None:
        self._filter = f.normalized()
        self.reload()

    def current_filter(self) -> database.MatchFilter:
        return self._filter

    def reload(self) -> None:
        self.beginResetModel()
        self._rows = []
        self._total = 0
        if self._account_id is not None:
            try:
                self._total = database.count_matches(
                    self._connection(), self._account_id, self._filter, now=self._now
                )
            except Exception:  # noqa: BLE001 - la UI muestra el estado de error
                self._total = 0
        self.endResetModel()
        self.totalChanged.emit()
        if self._total and self.canFetchMore(QModelIndex()):
            self.fetchMore(QModelIndex())

    def close(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            finally:
                self._conn = None

    # -- Qt model API -------------------------------------------------------
    def total(self) -> int:
        return self._total

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def canFetchMore(self, parent: QModelIndex = QModelIndex()) -> bool:  # noqa: N802
        return not parent.isValid() and len(self._rows) < self._total

    def fetchMore(self, parent: QModelIndex = QModelIndex()) -> None:  # noqa: N802
        if parent.isValid() or self._account_id is None or not self.canFetchMore(parent):
            return
        offset = len(self._rows)
        try:
            page = database.page_matches(
                self._connection(), self._account_id, self._filter,
                offset, database.PAGE_SIZE, now=self._now,
            )
        except Exception:  # noqa: BLE001
            page = []
        if not page:
            self._total = len(self._rows)
            self.totalChanged.emit()
            return
        rows = self._decorate(page)
        self.beginInsertRows(QModelIndex(), offset, offset + len(rows) - 1)
        self._rows.extend(rows)
        self.endInsertRows()
        missing = [r["matchId"] for r in rows if not r["hasPlayers"]]
        if missing:
            self.rostersNeeded.emit(missing)

    def roleNames(self):  # noqa: N802
        return {
            Qt.ItemDataRole.UserRole + i + 1: key.encode("utf-8")
            for i, key in enumerate(self.ROLE_KEYS)
        }

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):  # noqa: D401
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        role = int(role)
        pos = role - (Qt.ItemDataRole.UserRole + 1)
        if 0 <= pos < len(self.ROLE_KEYS):
            return self._rows[index.row()].get(self.ROLE_KEYS[pos])
        return None

    def row_at(self, row: int) -> dict | None:
        return self._rows[row] if 0 <= row < len(self._rows) else None

    def _decorate(self, page: list[dict]) -> list[dict]:
        """Filas de la pagina + plantillas guardadas (si existen)."""
        ids = [int(r["match_id"]) for r in page]
        try:
            conn = self._connection()
            raw = database.match_players_rows(conn, ids)
            profiles = database.player_profiles(
                conn, [p["account_id"] for rows in raw.values() for p in rows]
            )
            heroes = database.heroes_map(conn)
        except Exception:  # noqa: BLE001 - sin plantillas la fila sigue siendo valida
            raw, profiles, heroes = {}, {}, {}
        out = []
        for r in page:
            roster = raw.get(int(r["match_id"])) or []
            players = decorate_roster(roster, profiles, heroes, self._account_id) if roster else []
            out.append(decorate_match(r, players))
        return out

    def apply_rosters(self, mapping: dict) -> None:
        """Actualiza las filas con plantillas recien cargadas y avisa a la vista."""
        if not mapping:
            return
        roles = [Qt.ItemDataRole.UserRole + i + 1 for i in range(len(self.ROLE_KEYS))]
        for i, row in enumerate(self._rows):
            players = mapping.get(row["matchId"])
            if players:
                row["players"] = players
                row["hasPlayers"] = 1
                idx = self.index(i, 0)
                self.dataChanged.emit(idx, idx, roles)


class HeroListModel(QAbstractListModel):
    """Tabla de heroes (pocas filas): se reemplaza completa al recargar."""

    ROLE_KEYS = (
        "heroId", "name", "key", "accent", "art", "games", "wins", "losses", "winRate",
        "winRateText", "kda", "kdaText", "kText", "dText", "aText", "soulsText", "form",
    )

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._rows: list[dict] = []

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def roleNames(self):  # noqa: N802
        return {
            Qt.ItemDataRole.UserRole + i + 1: key.encode("utf-8")
            for i, key in enumerate(self.ROLE_KEYS)
        }

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        pos = int(role) - (Qt.ItemDataRole.UserRole + 1)
        if 0 <= pos < len(self.ROLE_KEYS):
            return self._rows[index.row()].get(self.ROLE_KEYS[pos])
        return None
