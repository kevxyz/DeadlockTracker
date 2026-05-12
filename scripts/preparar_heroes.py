"""Prepara los renders de héroes para el dashboard.

Uso, desde la carpeta del proyecto:

    python scripts/preparar_heroes.py ruta/a/los/renders

Cada imagen se llama como el héroe: Haze.png, Lady Geist.jpg, Mo & Krill.webp...
Para cada una el script:
  1. saca el fondo: usa el canal alfa si el render ya es transparente; si no,
     quita el blanco o negro que toca el borde de la imagen,
  2. recorta al personaje y guarda assets/heroes/<slug>.webp con transparencia,
  3. calcula un color de acento y lo anota en assets/heroes/acentos.json.

Usa Pillow y numpy, que ya vienen con Streamlit.
"""
from __future__ import annotations

import colorsys
import json
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import diseno  # importa después de ajustar sys.path

# tamaño final de la tarjeta de héroe (px de alto)
ALTO_SALIDA = 480      # px de alto; las tarjetas muestran ~210 px (x2 en pantallas retina)
LADO_TRABAJO = 1200    # se reduce antes de recortar: más rápido, mismo resultado
EXTENSIONES = {".png", ".jpg", ".jpeg", ".webp"}
FONDO_CLARO_MIN = 230  # fondo blanco: R, G y B por encima de este valor
FONDO_OSCURO_MAX = 28  # fondo negro: R, G y B por debajo de este valor


def zona_del_borde(candidato: np.ndarray) -> np.ndarray:
    """Marca los píxeles candidatos que se alcanzan desde el borde (relleno por inundación)."""
    alto, ancho = candidato.shape
    libre = candidato.tolist()
    visto = [[False] * ancho for _ in range(alto)]
    cola: deque = deque()

    def encolar(y: int, x: int) -> None:
        if libre[y][x] and not visto[y][x]:
            visto[y][x] = True
            cola.append((y, x))

    for x in range(ancho):
        encolar(0, x)
        encolar(alto - 1, x)
    for y in range(alto):
        encolar(y, 0)
        encolar(y, ancho - 1)
    while cola:
        y, x = cola.popleft()
        if y > 0:
            encolar(y - 1, x)
        if y < alto - 1:
            encolar(y + 1, x)
        if x > 0:
            encolar(y, x - 1)
        if x < ancho - 1:
            encolar(y, x + 1)
    return np.array(visto, dtype=bool)


def es_fondo(rgb: np.ndarray) -> np.ndarray:
    """True donde hay fondo: un blanco o negro uniforme conectado con el borde."""
    borde = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(int)
    claro = np.median(borde.mean(axis=1)) > 127
    mx = rgb.max(axis=2).astype(int)
    mn = rgb.min(axis=2).astype(int)
    if claro:
        candidato = (mn >= FONDO_CLARO_MIN) & (mx - mn <= 26)
    else:
        candidato = mx <= FONDO_OSCURO_MAX
    return zona_del_borde(candidato)


def mascara_del_personaje(arr: np.ndarray) -> np.ndarray:
    """Alfa del personaje (0 a 255) a partir de un array RGBA."""
    alfa = arr[..., 3]
    if alfa.min() < 255:  # el render ya trae fondo transparente: se usa su alfa tal cual
        return alfa.copy()
    fondo = es_fondo(arr[..., :3])  # fondo opaco: blanco o negro conectado con el borde
    suave = Image.fromarray(np.where(fondo, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    return np.asarray(suave).copy()


def recortar(img: Image.Image) -> Image.Image:
    """RGBA del personaje, recortado a su contorno y con el alto de salida."""
    arr = np.asarray(img.convert("RGBA")).copy()
    mascara = Image.fromarray(mascara_del_personaje(arr))
    caja = mascara.getbbox()
    if caja is None:
        raise ValueError("no encontré el personaje: toda la imagen quedó como fondo")
    rgba = Image.fromarray(arr)
    rgba.putalpha(mascara)
    rgba = rgba.crop(caja)
    ancho = max(1, round(rgba.width * ALTO_SALIDA / rgba.height))
    # Redimensionar en RGBa (alfa premultiplicado) evita franjas oscuras en el borde.
    return rgba.convert("RGBa").resize((ancho, ALTO_SALIDA), Image.Resampling.LANCZOS).convert("RGBA")


def color_de_acento(rgba: Image.Image) -> str | None:
    """Color más frecuente entre los píxeles vivos del personaje (en hexadecimal)."""
    px = np.asarray(rgba).astype(np.float32)
    opacos = px[..., 3] > 230
    rgb = px[..., :3]
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
    sel = None
    for min_sat, min_brillo in ((0.45, 90), (0.2, 60)):
        sel = opacos & (sat > min_sat) & (mx > min_brillo)
        if sel.sum() >= 200:
            break
    else:
        return None
    colores = rgb[sel].astype(int)
    cubos = colores // 32  # 8 niveles por canal
    claves = cubos[:, 0] * 64 + cubos[:, 1] * 8 + cubos[:, 2]
    valores, cuentas = np.unique(claves, return_counts=True)
    grupo = colores[claves == valores[np.argmax(cuentas)]]
    r, g, b = (c / 255 for c in grupo.mean(axis=0))
    tono, saturacion, brillo = colorsys.rgb_to_hsv(r, g, b)
    # Sobre el fondo oscuro del juego, un acento oscuro no se ve: se sube el brillo y se conserva el tono.
    r, g, b = colorsys.hsv_to_rgb(tono, saturacion, max(brillo, 0.82))
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def main(origen: Path) -> int:
    destino = RAIZ / "assets" / "heroes"
    destino.mkdir(parents=True, exist_ok=True)
    archivos = sorted(p for p in origen.iterdir() if p.suffix.lower() in EXTENSIONES)
    if not archivos:
        print(f"No encontré imágenes en {origen}", file=sys.stderr)
        return 1
    ruta_acentos = destino / "acentos.json"
    # Se conservan los acentos de los héroes que no están en esta carpeta.
    acentos = json.loads(ruta_acentos.read_text(encoding="utf-8")) if ruta_acentos.exists() else {}
    fallos = 0
    for archivo in archivos:
        try:
            with Image.open(archivo) as original:
                # Reducir en RGBa: si no, los píxeles transparentes ensucian el borde.
                img = original.convert("RGBA").convert("RGBa")
                img.thumbnail((LADO_TRABAJO, LADO_TRABAJO), Image.Resampling.LANCZOS)
                rgba = recortar(img.convert("RGBA"))
        except ValueError as err:
            print(f"{archivo.name}: {err}", file=sys.stderr)
            fallos += 1
            continue
        clave = diseno.slug(archivo.stem)
        rgba.save(destino / f"{clave}.webp", "WEBP", quality=86, method=6)
        acentos[clave] = {"nombre": archivo.stem, "acento": color_de_acento(rgba) or diseno.SALVIA}
        print(f"{archivo.name}: {clave}.webp {rgba.size} acento {acentos[clave]['acento']}")
    ruta_acentos.write_text(json.dumps(acentos, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if fallos else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1])))
