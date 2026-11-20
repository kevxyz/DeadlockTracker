"""Genera los retratos de tema con bordes difuminados (alfa) a partir de assets/heroes.

Salida: assets/themes/heroes/<clave>.webp (RGBA, mismo tamano nativo 480 px de alto).
Los bordes izquierdo/superior/derecho/inferior se funden a transparente para que el
retrato se integre en el fondo del tema sin cortes rectangulares.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

try:
    import numpy as np
except Exception as exc:  # noqa: BLE001
    raise SystemExit(f"numpy es necesario para generar los retratos: {exc}")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "heroes"
DST = ROOT / "assets" / "themes" / "heroes"
KEYS = (
    "grey-talon", "rem", "infernus", "haze", "wraith", "seven",
    "yamato", "kelvin", "dynamo", "ivy", "lady-geist", "holliday",
    "abrams", "bebop", "calico",
)


def smooth(t: "np.ndarray") -> "np.ndarray":
    return t * t * (3.0 - 2.0 * t)


def feather(path: Path, out: Path) -> None:
    img = Image.open(path).convert("RGBA")
    data = np.array(img)
    h, w = data.shape[:2]
    xs = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    left = np.clip(xs / 0.24, 0.0, 1.0)
    right = np.clip((1.0 - xs) / 0.05, 0.0, 1.0)
    top = np.clip(ys / 0.15, 0.0, 1.0)
    bottom = np.clip((1.0 - ys) / 0.05, 0.0, 1.0)
    mask = smooth(left * right * top * bottom)
    alpha = (data[..., 3].astype(np.float32) * mask).astype(np.uint8)
    data[..., 3] = alpha
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(data, "RGBA").save(out, "WEBP", quality=88, method=6)


def main() -> int:
    done = 0
    for key in KEYS:
        src = SRC / f"{key}.webp"
        if not src.is_file():
            print("falta", src)
            continue
        out = DST / f"{key}.webp"
        feather(src, out)
        print(f"{key}: {out.stat().st_size} bytes")
        done += 1
    print("retratos de tema:", done)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
