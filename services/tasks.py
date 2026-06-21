"""Tareas en segundo plano (QThreadPool) con resultado por senales."""
from __future__ import annotations

from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class TaskError(Exception):
    """Error de una tarea con tipo: 'offline' (red) o 'error' (resto)."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


def classify_error(err: BaseException) -> TaskError:
    """Convierte una excepcion en TaskError legible para la UI."""
    if isinstance(err, TaskError):
        return err
    text = str(err) or err.__class__.__name__
    lowered = text.lower()
    offline_words = (
        "error de red", "network", "timed out", "timeout", "unreachable", "connection",
        "could not be reached", "temporarily unavailable",
    )
    if any(word in lowered for word in offline_words):
        return TaskError("offline", text)
    return TaskError("error", text)


class _Signals(QObject):
    finished = Signal(object)
    failed = Signal(object)


class _Task(QRunnable):
    def __init__(self, fn: Callable[..., Any], args: tuple, kwargs: dict):
        super().__init__()
        self.setAutoDelete(True)
        self._fn, self._args, self._kwargs = fn, args, kwargs
        self.signals = _Signals()

    @Slot()
    def run(self) -> None:  # pragma: no cover - se ejecuta en el pool
        try:
            result = self._fn(*self._args, **self._kwargs)
        except BaseException as err:  # noqa: BLE001 - se reporta a la UI
            try:
                self.signals.failed.emit(classify_error(err))
            except RuntimeError:
                pass  # la app ya se cerro
        else:
            try:
                self.signals.finished.emit(result)
            except RuntimeError:
                pass  # la app ya se cerro


class Runner(QObject):
    """Lanza funciones en el pool y entrega el resultado en el hilo de la UI."""

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._active: set[_Task] = set()

    def _release(self, task: "_Task") -> None:
        self._active.discard(task)

    def submit(
        self,
        fn: Callable[..., Any],
        *args: Any,
        on_done: Callable[[Any], None] | None = None,
        on_error: Callable[[TaskError], None] | None = None,
        **kwargs: Any,
    ) -> _Task:
        task = _Task(fn, args, kwargs)
        self._active.add(task)  # el pool no mantiene viva la referencia Python
        if on_done is not None:
            task.signals.finished.connect(on_done)
        if on_error is not None:
            task.signals.failed.connect(on_error)
        task.signals.finished.connect(lambda *_: self._release(task))
        task.signals.failed.connect(lambda *_: self._release(task))
        QThreadPool.globalInstance().start(task)
        return task
