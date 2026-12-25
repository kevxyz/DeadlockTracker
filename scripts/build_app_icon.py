"""Genera el icono nuevo de la app (Deadlock Ledger): diamante art deco partido
en ambar (Hidden King) y zafiro (Archmother), con ojo de cerradura en laton.

    python scripts/build_app_icon.py

Escribe assets/icons/app.ico (multi tamano) y assets/icons/ledger.svg.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ICONS = ROOT / "assets" / "icons"
S = 1024


def gradient(size: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    t = np.linspace(0.0, 1.0, size)[:, None, None]
    top_a = np.array(top, dtype=np.float32)[None, None, :]
    bottom_a = np.array(bottom, dtype=np.float32)[None, None, :]
    arr = (top_a * (1 - t) + bottom_a * t).astype(np.uint8)
    arr = np.repeat(arr, size, axis=1)
    return Image.fromarray(arr, "RGB").convert("RGBA")


def diamond_points(cx: float, cy: float, rx: float, ry: float):
    return [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]


def make_icon() -> Image.Image:
    canvas = gradient(S, (18, 26, 36), (6, 9, 13))

    # fondo redondeado con recorte
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((40, 40, S - 40, S - 40), radius=190, fill=255)
    canvas.putalpha(mask)

    # halo interior (vignette) y brillo superior
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((140, -260, S - 140, 520), fill=(255, 214, 140, 46))
    gd.ellipse((220, 620, S - 220, 1180), fill=(78, 144, 219, 46))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    canvas = Image.alpha_composite(canvas, Image.composite(glow, Image.new("RGBA", (S, S), (0, 0, 0, 0)), mask))

    draw = ImageDraw.Draw(canvas)

    # marco art deco en laton
    draw.rounded_rectangle((40, 40, S - 40, S - 40), radius=190, outline=(190, 152, 84, 255), width=18)
    draw.rounded_rectangle((78, 78, S - 78, S - 78), radius=160, outline=(120, 95, 56, 180), width=5)

    # diamante partido: mitad ambar (izquierda) y zafiro (derecha)
    cx, cy = S / 2, S / 2
    pts = diamond_points(cx, cy, 372, 438)
    left = [pts[0], (cx, pts[1][1]), pts[2], pts[3]]
    right = [pts[0], pts[1], pts[2], (cx, pts[3][1])]
    amber = gradient(S, (255, 205, 106), (176, 96, 24))
    sapphire = gradient(S, (150, 206, 255), (28, 86, 178))
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    for poly, fill in ((left, amber), (right, sapphire)):
        m = Image.new("L", (S, S), 0)
        ImageDraw.Draw(m).polygon(poly, fill=255)
        layer.paste(fill, (0, 0), m)
    canvas = Image.alpha_composite(canvas, layer)
    draw = ImageDraw.Draw(canvas)
    draw.line(pts + [pts[0]], fill=(255, 236, 196, 235), width=12, joint="curve")

    # diamante interior oscuro con filete
    inner = diamond_points(cx, cy, 232, 274)
    inner_mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(inner_mask).polygon(inner, fill=255)
    dark = gradient(S, (28, 36, 46), (9, 12, 16))
    canvas.paste(dark, (0, 0), inner_mask)
    draw = ImageDraw.Draw(canvas)
    draw.line(inner + [inner[0]], fill=(214, 172, 96, 230), width=9, joint="curve")

    # rayos art deco
    for i in range(-2, 3):
        if i == 0:
            continue
        y = cy + i * 52
        half = max(12, 116 - abs(i) * 34)
        draw.line((cx - half, y, cx + half, y), fill=(214, 172, 96, 70), width=4)

    # ojo de cerradura en laton claro
    draw.ellipse((cx - 86, cy - 128, cx + 86, cy + 44), fill=(255, 228, 166, 255))
    draw.polygon([(cx - 46, cy + 12), (cx + 46, cy + 12), (cx + 74, cy + 190), (cx - 74, cy + 190)],
                 fill=(255, 228, 166, 255))
    draw.ellipse((cx - 44, cy - 86, cx + 44, cy + 2), fill=(22, 18, 12, 255))
    draw.polygon([(cx - 24, cy - 24), (cx + 24, cy - 24), (cx + 42, cy + 140), (cx - 42, cy + 140)],
                 fill=(22, 18, 12, 255))

    # destello superior
    sparkle = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sparkle)
    sd.polygon(diamond_points(256, 232, 34, 62), fill=(255, 245, 220, 210))
    sd.polygon(diamond_points(256, 232, 14, 28), fill=(255, 255, 255, 255))
    sparkle = sparkle.filter(ImageFilter.GaussianBlur(1.2))
    canvas = Image.alpha_composite(canvas, sparkle)

    # re-aplicar mascara redondeada
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(canvas, (0, 0), mask)
    return out


SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24"
     fill="none" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">
  <path d="M12 2.5 21 12l-9 9.5L3 12Z"/>
  <path d="M12 2.5v19"/>
  <circle cx="12" cy="10.5" r="2.2"/>
  <path d="M10.8 12.4 10 17h4l-0.8-4.6"/>
</svg>
"""


def main() -> None:
    ICONS.mkdir(parents=True, exist_ok=True)
    icon = make_icon()
    icon.save(ICONS / "app.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
    icon.resize((512, 512), Image.LANCZOS).save(ICONS / "app.png")
    (ICONS / "ledger.svg").write_text(SVG, encoding="utf-8")
    print("icono:", ICONS / "app.ico")


if __name__ == "__main__":
    main()
