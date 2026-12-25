"""Genera los recursos graficos propios del escritorio: textura de grano e iconos SVG.

    python scripts/build_desktop_assets.py

Todo es propio (sin assets de Valve): tesela de grano e iconos SVG de trazo uniforme.
Los iconos se tiñen en tiempo de ejecucion con `DLIconProvider`.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "assets" / "textures"
ICONS = ROOT / "assets" / "icons"


def grain() -> None:
    rng = np.random.default_rng(7)
    size = 128
    noise = rng.integers(0, 2, (size, size), dtype=np.uint8)
    alpha = (rng.random((size, size)) ** 3 * 34).astype(np.uint8) + noise * 6
    tones = rng.choice([255, 0], (size, size)).astype(np.uint8)
    # grano 2x2 para que se vea con suavidad al repetir
    arr = np.dstack([tones, tones, tones, np.clip(alpha, 0, 60).astype(np.uint8)])
    img = Image.fromarray(arr, "RGBA")
    img.save(TEX / "grain.png")


ICON_HEAD = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" '
    'fill="none" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">'
)

ICONS_SRC: dict[str, str] = {
    "dashboard": '<path d="M12 2.5 21.5 12 12 21.5 2.5 12Z"/><path d="M12 7.5 16.5 12 12 16.5 7.5 12Z"/><circle cx="12" cy="12" r="1"/>',
    "history": '<path d="M6 3.5h12v17H6z"/><path d="M6 7h12M6 17h12"/><path d="M9 10.5h6M9 13.5h6"/><circle cx="12" cy="5.2" r="0.6" fill="#FFFFFF"/>',
    "detail": '<path d="M19.5 4.5v4L9 19l-4-4L15.5 4.5Z"/><path d="M5 15l-1.5 5.5L9 19"/><path d="M14.5 9.5l3 3"/>',
    "heroes": '<path d="M12 3c-4.6 0-6.8 3.6-6.8 8.4V16l2.9 4h7.8l2.9-4v-4.6C18.8 6.6 16.6 3 12 3Z"/><path d="M8 11.5h2.6M13.4 11.5H16"/><path d="M12 12v3.4"/>',
    "trends": '<path d="M4 20V4M4 20h16"/><path d="M7.5 15.5 11 10.5l3.5 3L19.5 6.5"/><path d="M16 6.5h3.5V10"/>',
    "settings": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3M5.5 5.5l2.1 2.1M16.4 16.4l2.1 2.1M18.5 5.5l-2.1 2.1M7.6 16.4l-2.1 2.1"/>',
    "refresh": '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.8 4.2v4.4h-4.4"/>',
    "sync": '<path d="M12 3.5v10M12 13.5l-3.8-3.8M12 13.5l3.8-3.8"/><path d="M4.5 15.5v2.5a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-2.5"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6"/><path d="M15 15l5 5"/><path d="M10.5 7.5v6M7.5 10.5h6" opacity="0.55"/>',
    "close": '<path d="M5.5 5.5l13 13M18.5 5.5l-13 13"/>',
    "minimize": '<path d="M5 12h14"/>',
    "maximize": '<rect x="5" y="5" width="14" height="14"/>',
    "restore": '<rect x="4" y="8" width="12" height="12"/><path d="M8 8V4h12v12h-4"/>',
    "chevron-down": '<path d="M5.5 9l6.5 6.5L18.5 9"/>',
    "chevron-left": '<path d="M15 5.5 8.5 12 15 18.5"/>',
    "chevron-right": '<path d="M9 5.5 15.5 12 9 18.5"/>',
    "download": '<path d="M12 3.5v10M12 13.5l-3.8-3.8M12 13.5l3.8-3.8"/><path d="M5 18.5h14"/>',
    "trash": '<path d="M4 7h16M9.5 7V4h5v3"/><path d="M6.5 7l1 13h9l1-13"/><path d="M10.2 11v5.5M13.8 11v5.5"/>',
    "check": '<path d="M5 12.5l4.2 4.2L19 7"/>',
    "alert": '<path d="M12 3.5 21.5 20h-19Z"/><path d="M12 9.5v5"/><circle cx="12" cy="17" r="0.7" fill="#FFFFFF"/>',
    "wifi-off": '<path d="M3.5 3.5l17 17"/><path d="M5 12.2a10 10 0 0 1 3.6-2.2M8.8 15.4a5.6 5.6 0 0 1 6.4 0M19 12.2a10 10 0 0 0-3.4-2.1"/><circle cx="12" cy="19" r="0.8" fill="#FFFFFF"/>',
    "soul": '<path d="M12 3 19 12 12 21 5 12Z"/><path d="M12 8.2 15 12l-3 3.8L9 12Z"/><path d="M12 1.5v1.5M12 21v1.5"/>',
    "clock": '<circle cx="12" cy="12" r="8.2"/><path d="M12 7v5.2l3.2 2"/>',
    "burst": '<path d="M12 2.5v4M12 17.5v4M2.5 12h4M17.5 12h4M5.3 5.3l2.8 2.8M15.9 15.9l2.8 2.8M18.7 5.3l-2.8 2.8M8.1 15.9l-2.8 2.8"/><circle cx="12" cy="12" r="2"/>',
    "heart": '<path d="M12 20.5C4.5 15 3.2 9 7 6.7c3-1.7 5 0.6 5 2.9 0-2.3 2-4.6 5-2.9 3.8 2.3 2.5 8.3-5 13.8Z"/>',
    "shield": '<path d="M12 3 20 6v6c0 5-4 8-8 9-4-1-8-4-8-9V6Z"/><path d="M12 7v10" opacity="0.6"/>',
    "spark": '<path d="M12 2.5 14 10l7.5 2-7.5 2-2 7.5L10 14l-7.5-2L10 10Z"/>',
    "target": '<circle cx="12" cy="12" r="7.5"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
    "play": '<path d="M7.5 4.5 19 12 7.5 19.5Z"/>',
    "diamond": '<path d="M12 3 21 12 12 21 3 12Z"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5"/><circle cx="12" cy="7.8" r="0.8" fill="#FFFFFF"/>',
    "globe": '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c3 2.4 3 14.2 0 17M12 3.5c-3 2.4-3 14.2 0 17"/>',
    "folder": '<path d="M3.5 6.5h6l2 2h9v10.5h-17Z"/>',
    "user": '<circle cx="12" cy="8.2" r="4"/><path d="M4.5 20.5c0-4 3.4-6.5 7.5-6.5s7.5 2.5 7.5 6.5"/>',
    "bolt": '<path d="M13.5 2.5 5 13.5h6l-1 8L19 10.5h-6Z"/>',
    "motion": '<path d="M3 8h11a2.5 2.5 0 1 0-2.5-2.5"/><path d="M3 12.5h16a2.5 2.5 0 1 1-2.5 2.5"/><path d="M3 17h8"/>',
    "swords": '<path d="M4 4.5h3.5L18.5 15.5l-3 3L4.5 7.5Z"/><path d="M18 4.5h-3.5L9.5 9.5"/><path d="M4 4.5v3M20 4.5v3"/><path d="M5 19.5l3-3M19 19.5l-3-3"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z"/><circle cx="12" cy="12" r="3"/>',
    "weapon": '<path d="M3 7.5h17.5v4.5h-5.2l-1.6 4.5h-4.4l1.1-4.5H3Z"/><path d="M16.5 12v3.5"/><circle cx="6" cy="14.5" r="0.6" fill="#FFFFFF"/>',
    "vitality": '<path d="M12 21c-4.2-2.2-7.5-6-7.5-10.2A4.2 4.2 0 0 1 12 8a4.2 4.2 0 0 1 7.5 2.8C19.5 15 16.2 18.8 12 21Z"/><path d="M12 9.5v6M9 12.5h6"/>',
    "spirit": '<path d="M12 2.8c3.2 3.6 5.8 6.3 5.8 10a5.8 5.8 0 0 1-11.6 0c0-3.7 2.6-6.4 5.8-10Z"/><path d="M12 11c1.6 1.7 2.6 3 2.6 4.5a2.6 2.6 0 0 1-5.2 0c0-1.5 1-2.8 2.6-4.5Z"/>',
    "flame": '<path d="M12 2.8c3.2 3.6 5.8 6.3 5.8 10a5.8 5.8 0 0 1-11.6 0c0-3.7 2.6-6.4 5.8-10Z"/><path d="M12 11c1.6 1.7 2.6 3 2.6 4.5a2.6 2.6 0 0 1-5.2 0c0-1.5 1-2.8 2.6-4.5Z"/>',
    "trophy": '<path d="M8 4h8v4.5a4 4 0 0 1-8 0Z"/><path d="M8 5.5H5v1.8A3 3 0 0 0 8 10.2M16 5.5h3v1.8a3 3 0 0 1-3 2.9"/><path d="M12 12.5v3.5M8.5 20h7M10 16h4"/>',
    "medal": '<circle cx="12" cy="14.5" r="4.5"/><path d="M8.8 10.2 6.8 4h3.8L12 8.8M15.2 10.2 17.2 4h-3.8L12 8.8"/><path d="M12 12.5v2.4l1.6 1"/>',
    "tag": '<path d="M3.5 12.2V4.5h7.7l9 9-7.7 7.7Z"/><circle cx="8" cy="8" r="1.3"/>',
    "database": '<ellipse cx="12" cy="6" rx="7" ry="2.8"/><path d="M5 6v6c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6"/><path d="M5 12v6c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8v-6"/>',
    "gauge": '<path d="M4 17a8.5 8.5 0 1 1 16 0"/><path d="M12 17l4.2-5"/><circle cx="12" cy="17" r="1.2"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/>',
    "arrow-up": '<path d="M12 19V5M12 5l-5 5M12 5l5 5"/>',
    "arrow-down": '<path d="M12 5v14M12 19l-5-5M12 19l5-5"/>',
    "layers": '<path d="M12 3.5 21 8l-9 4.5L3 8Z"/><path d="M3 12l9 4.5L21 12M3 16l9 4.5L21 16"/>',
    "patches": '<path d="M5 4.5h11a3 3 0 0 1 3 3v12H7a2 2 0 0 1-2-2Z"/><path d="M8.5 9h7M8.5 12.5h7M8.5 16h4"/>',
    "swap": '<path d="M4 8h15M16 5l3 3-3 3M20 16H5M8 13l-3 3 3 3"/>',
    "volume": '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4Z"/><path d="M15.5 9a4.2 4.2 0 0 1 0 6M18 6.5a7.6 7.6 0 0 1 0 11"/>',
    "volume-off": '<path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4Z"/><path d="M15.5 9.5l5 5M20.5 9.5l-5 5"/>',
}


def icons() -> None:
    ICONS.mkdir(parents=True, exist_ok=True)
    for name, body in ICONS_SRC.items():
        (ICONS / f"{name}.svg").write_text(ICON_HEAD + body + "</svg>\n", encoding="utf-8")


def textures() -> None:
    TEX.mkdir(parents=True, exist_ok=True)
    grain()


if __name__ == "__main__":
    textures()
    icons()
    print("texturas:", sorted(p.name for p in TEX.glob("*.png")))
    print("iconos:", len(list(ICONS.glob("*.svg"))))
