"""Tarjeta compartible en PNG: resumen de partida o de sesion dibujado con QPainter."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from services.paths import exports_dir

WIDTH, HEIGHT = 900, 500
_BG = "#0A1011"
_PANEL = "#0F1819"
_ACCENT = "#6FBFA0"
_GOLD = "#D2A75C"
_TEXT = "#ECE5D4"
_DIM = "#A5A99C"


def _font(size: int, bold: bool = False):
    from PySide6.QtGui import QFont

    font = QFont("Barlow")
    if not font.exactMatch():
        font = QFont("Segoe UI")
    font.setPixelSize(size)
    font.setBold(bold)
    return font


def card_from_match(data: dict) -> dict:
    """Convierte un detalle de partida en el contenido de la tarjeta."""
    data = data if isinstance(data, dict) else {}
    won = bool(data.get("won"))
    return {
        "accent": "#67BE97" if won else "#B8483D",
        "kicker": "DEADLOCK TRACKER",
        "title": str(data.get("heroName") or "Deadlock"),
        "subtitle": " · ".join(
            str(x) for x in (data.get("resultText"), data.get("modeLabel"), data.get("dateText")) if x
        ),
        "stats": [
            {"label": "K / D / A", "value": f"{data.get('kills', 0)} / {data.get('deaths', 0)} / {data.get('assists', 0)}"},
            {"label": "KDA", "value": str(data.get("kdaText") or "—")},
            {"label": "SOULS", "value": str(data.get("netWorthText") or "—")},
            {"label": "DURACION", "value": str(data.get("durationText") or "—")},
        ],
        "footer": "Deadlock Tracker",
    }


def card_from_session(data: dict, player_name: str = "") -> dict:
    """Convierte el Resumen en el contenido de la tarjeta."""
    data = data if isinstance(data, dict) else {}
    heroes = data.get("topHeroes") if isinstance(data.get("topHeroes"), list) else []
    top = heroes[0] if heroes and isinstance(heroes[0], dict) else {}
    title = player_name or "Deadlock Tracker"
    stats = [
        {"label": "PARTIDAS", "value": str(data.get("matches", 0))},
        {"label": "WINRATE", "value": str(data.get("winRateText") or "—")},
        {"label": "KDA", "value": str(data.get("kdaText") or "—")},
        {"label": "MEJOR HEROE", "value": str(top.get("name") or "—")},
    ]
    return {
        "accent": _ACCENT,
        "kicker": "DEADLOCK TRACKER",
        "title": title,
        "subtitle": str(data.get("lastMatchText") or ""),
        "stats": stats,
        "footer": "Deadlock Tracker",
    }


def render_card(card: dict, target: str | Path | None = None, width: int = WIDTH, height: int = HEIGHT) -> str:
    """Dibuja la tarjeta y la guarda como PNG. Devuelve la ruta o '' si falla."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter

    card = card if isinstance(card, dict) else {}
    image = QImage(int(width), int(height), QImage.Format.Format_ARGB32)
    if image.isNull():
        return ""
    image.fill(QColor(_BG))
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        gradient = QLinearGradient(0, 0, width, height)
        gradient.setColorAt(0.0, QColor(_BG))
        gradient.setColorAt(1.0, QColor(_PANEL))
        painter.fillRect(0, 0, width, height, gradient)
        accent = QColor(str(card.get("accent") or _ACCENT))
        if not accent.isValid():
            accent = QColor(_ACCENT)
        painter.fillRect(0, 0, 14, height, accent)
        painter.fillRect(0, 0, width, 4, QColor(_GOLD))

        margin = 56
        painter.setPen(QColor(_ACCENT))
        painter.setFont(_font(16, True))
        painter.drawText(QRectF(margin, 36, width - margin * 2, 24),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         str(card.get("kicker") or "DEADLOCK TRACKER"))

        painter.setPen(QColor(_TEXT))
        painter.setFont(_font(52, True))
        painter.drawText(QRectF(margin, 76, width - margin * 2, 70),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         str(card.get("title") or "Deadlock")[:34])

        painter.setPen(QColor(_DIM))
        painter.setFont(_font(20))
        painter.drawText(QRectF(margin, 148, width - margin * 2, 30),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         str(card.get("subtitle") or "")[:90])

        stats = card.get("stats") if isinstance(card.get("stats"), list) else []
        stats = [s for s in stats if isinstance(s, dict)][:4]
        box_w = (width - margin * 2 - 3 * 16) / 4.0
        for i, stat in enumerate(stats):
            x = margin + i * (box_w + 16)
            painter.fillRect(QRectF(x, 214, box_w, 170), QColor(_PANEL))
            painter.fillRect(QRectF(x, 214, box_w, 3), accent)
            painter.setPen(QColor(_DIM))
            painter.setFont(_font(14, True))
            painter.drawText(QRectF(x + 16, 234, box_w - 32, 22),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                             str(stat.get("label") or "")[:18])
            value = str(stat.get("value") or "—")
            painter.setPen(QColor(_TEXT))
            size = 36 if len(value) <= 12 else 24
            painter.setFont(_font(size, True))
            painter.drawText(QRectF(x + 16, 268, box_w - 32, 100),
                             int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                             value[:24])

        painter.setPen(QColor(_DIM))
        painter.setFont(_font(16))
        painter.drawText(QRectF(margin, height - 58, width - margin * 2, 26),
                         int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                         str(card.get("footer") or "Deadlock Tracker"))
        stamp = datetime.now().strftime("%d/%m/%Y %H:%M")
        painter.drawText(QRectF(margin, height - 58, width - margin * 2, 26),
                         int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                         stamp)
    finally:
        painter.end()

    out = Path(target) if target else exports_dir() / f"card_{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    return str(out) if image.save(str(out), "PNG") else ""
