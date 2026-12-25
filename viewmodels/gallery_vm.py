"""Viewmodel de la galeria: heroes oficiales e items con sus iconos locales."""
from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot

from services import gallery
from viewmodels.app_vm import AppVM

TAB_HEROES = 0
TAB_ITEMS = 1


class GalleryVM(QObject):
    changed = Signal()

    def __init__(self, app: AppVM | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self._app = app
        self._tab = TAB_HEROES
        self._search = ""
        self._heroes = list(gallery.heroes())
        self._items = list(gallery.items())

    # ------------------------------------------------------------- propiedades
    @Property(int, notify=changed)
    def tab(self) -> int:
        return self._tab

    @Property(str, notify=changed)
    def searchText(self) -> str:
        return self._search

    @Property(int, notify=changed)
    def heroTotal(self) -> int:
        return len(self._heroes)

    @Property(int, notify=changed)
    def itemTotal(self) -> int:
        return len(self._items)

    @Property("QVariantList", notify=changed)
    def heroes(self) -> list[dict]:
        needle = self._search.strip().casefold()
        if not needle:
            return self._heroes
        return [h for h in self._heroes if needle in str(h.get("name", "")).casefold()]

    @Property("QVariantList", notify=changed)
    def items(self) -> list[dict]:
        needle = self._search.strip().casefold()
        if not needle:
            return self._items
        return [i for i in self._items if needle in str(i.get("name", "")).casefold()]

    # ------------------------------------------------------------------ acciones
    @Slot(int)
    def setTab(self, index: int) -> None:
        index = TAB_HEROES if int(index or 0) == TAB_HEROES else TAB_ITEMS
        if index != self._tab:
            self._tab = index
            self.changed.emit()

    @Slot(str)
    def setSearchText(self, text: str) -> None:
        text = str(text or "")[:48]
        if text != self._search:
            self._search = text
            self.changed.emit()

    @Slot()
    def refresh(self) -> None:
        self._heroes = list(gallery.heroes())
        self._items = list(gallery.items())
        self.changed.emit()

    @Slot(result="QVariantMap")
    def stats(self) -> dict:
        return gallery.stats()
