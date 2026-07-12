"""Proveedor de imagenes para los iconos SVG: coloriza el trazo con el tinte pedido.

URL: image://dlicons/<nombre>/<hex>  (hex sin #). El resultado se cachea en memoria.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
import urllib.request

from PySide6.QtCore import QRectF, QSize, Qt, QUrl  # noqa: F401
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtSvg import QSvgRenderer

from services.paths import ASSETS_DIR

log = logging.getLogger("deadlock.icons")

ICON_SIZE = 72  # 24 px logicos x3 para 100-150 % de escala
_NAME_RE = re.compile(r"^[a-z0-9-]{1,40}$")
_HEX_RE = re.compile(r"^[0-9a-fA-F]{6}$")


class DLIconProvider(QQuickImageProvider):
    """Sirve iconos SVG teñidos desde assets/icons."""

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Pixmap)
        self._cache: dict[tuple[str, str, int], QPixmap] = {}
        self._dir = ASSETS_DIR / "icons"

    def requestPixmap(self, image_id: str, size: QSize, requested_size: QSize) -> QPixmap:
        name, _, hex_color = image_id.partition("/")
        if not _NAME_RE.match(name):
            return QPixmap(ICON_SIZE, ICON_SIZE)
        if not _HEX_RE.match(hex_color):
            hex_color = "a89f92"
        # Se rasteriza al tamano pedido (incluido DPR alto): los emblemas grandes
        # salen nitidos en vez de ampliar un pixmap fijo de 72 px.
        side = requested_size.width() or size.width() or ICON_SIZE
        side = max(16, min(1024, int(side)))
        key = (name, hex_color.lower(), side)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        pixmap = QPixmap(side, side)
        pixmap.fill(Qt.GlobalColor.transparent)
        svg = self._dir / f"{name}.svg"
        if svg.is_file():
            renderer = QSvgRenderer(str(svg))
            if renderer.isValid():
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                renderer.render(painter, QRectF(0, 0, side, side))
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                painter.fillRect(pixmap.rect(), QColor(f"#{hex_color}"))
                painter.end()
            else:
                log.warning("SVG invalido: %s", svg.name)
        self._cache[key] = pixmap
        return pixmap


_AVATAR_SIZE = 128


class DLAvatarProvider(QQuickImageProvider):
    """Sirve la foto de Steam recortada en circulo (archivo local o URL remota).

    URL: image://dlavatar/<url codificada>. Se cachea en memoria.
    """

    def __init__(self) -> None:
        super().__init__(QQuickImageProvider.ImageType.Pixmap)
        self._cache: dict[str, QPixmap] = {}

    def requestPixmap(self, image_id: str, size: QSize, requested_size: QSize) -> QPixmap:
        uri = urllib.parse.unquote(image_id or "")
        cached = self._cache.get(uri)
        if cached is not None:
            return cached
        data = b""
        try:
            if uri.startswith("file:"):
                with open(QUrl(uri).toLocalFile(), "rb") as fh:
                    data = fh.read(4_000_000)
            elif uri.startswith("http://") or uri.startswith("https://"):
                req = urllib.request.Request(uri, headers={"User-Agent": "deadlock-tracker/0.2"})
                with urllib.request.urlopen(req, timeout=5) as resp:
                    data = resp.read(4_000_000)
        except Exception as err:  # noqa: BLE001 - sin avatar queda el circulo vacio
            log.info("avatar no disponible: %s", err)
        pixmap = QPixmap(_AVATAR_SIZE, _AVATAR_SIZE)
        pixmap.fill(Qt.GlobalColor.transparent)
        if data:
            img = QImage()
            if img.loadFromData(data) and not img.isNull():
                img = img.scaled(
                    _AVATAR_SIZE, _AVATAR_SIZE,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
                x = max(0, (img.width() - _AVATAR_SIZE) // 2)
                y = max(0, (img.height() - _AVATAR_SIZE) // 2)
                img = img.copy(x, y, _AVATAR_SIZE, _AVATAR_SIZE)
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                clip = QPainterPath()
                clip.addEllipse(QRectF(0.5, 0.5, _AVATAR_SIZE - 1, _AVATAR_SIZE - 1))
                painter.setClipPath(clip)
                painter.drawImage(0, 0, img)
                painter.end()
        self._cache[uri] = pixmap
        return pixmap
