"""Viewmodel de Parches: ultimos 5 parches oficiales con heroes mejorados y nerfeados."""
from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from services import patches_service
from services.i18n import tr
from services.tasks import Runner
from viewmodels.app_vm import AppVM


class PatchesVM(QObject):
    changed = Signal()

    def __init__(
        self,
        app: AppVM,
        runner: Runner | None = None,
        loader: Callable[..., Any] | None = None,
        parent: QObject | None = None,
    ):
        super().__init__(parent)
        self._app = app
        self._runner = runner or app.runner()
        self._loader = loader or patches_service.load_patches
        self._patches: list[dict] = []
        self._state = "idle"
        self._error = ""
        self._selected = 0
        self._busy = False

    # ------------------------------------------------------------- propiedades
    @Property(str, notify=changed)
    def state(self) -> str:
        return self._state

    @Property(str, notify=changed)
    def errorText(self) -> str:
        return self._error

    @Property("QVariantList", notify=changed)
    def patches(self) -> list[dict]:
        return self._patches

    @Property(int, notify=changed)
    def selectedIndex(self) -> int:
        return self._selected

    @Property("QVariantMap", notify=changed)
    def selected(self) -> dict:
        if 0 <= self._selected < len(self._patches):
            return self._patches[self._selected]
        return {}

    @Property(bool, notify=changed)
    def busy(self) -> bool:
        return self._busy

    # ------------------------------------------------------------------ acciones
    @Slot()
    def enter(self) -> None:
        if self._state == "ready" and self._patches:
            self.changed.emit()
            return
        self._load(False)

    @Slot()
    def reload(self) -> None:
        self._load(False)

    @Slot()
    def refresh(self) -> None:
        self._load(True)

    @Slot(int)
    def selectPatch(self, index: int) -> None:
        if not self._patches:
            return
        value = max(0, min(len(self._patches) - 1, int(index)))
        if value == self._selected:
            return
        self._selected = value
        self.changed.emit()

    @Slot(str)
    def openLink(self, link: str) -> None:
        url = QUrl(str(link or "").strip())
        if url.isValid() and url.scheme() in ("http", "https"):
            QDesktopServices.openUrl(url)

    @Slot()
    def openSelected(self) -> None:
        self.openLink(str(self.selected.get("link") or ""))

    # ------------------------------------------------------------------ interno
    def _load(self, force: bool) -> None:
        if self._busy:
            return
        self._busy = True
        if not self._patches:
            self._state = "loading"
        self.changed.emit()
        self._runner.submit(
            self._loader, force=force, on_done=self._done, on_error=self._fail
        )

    def _done(self, result: Any) -> None:
        self._busy = False
        rows = [p for p in result if isinstance(p, dict)] if isinstance(result, list) else []
        self._patches = rows
        self._selected = 0
        self._error = ""
        self._state = "ready" if rows else "empty"
        self.changed.emit()

    def _fail(self, err: Any) -> None:
        self._busy = False
        kind = getattr(err, "kind", "error")
        self._error = str(getattr(err, "message", err) or "")
        if self._patches:
            self._state = "ready"
            self._app.toastRequested.emit(
                tr(f"No se pudieron actualizar los parches: {self._error}",
                   f"Could not refresh patches: {self._error}"),
                "error",
            )
        else:
            self._state = "offline" if kind == "offline" else "error"
        self.changed.emit()
