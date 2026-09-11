"""Descarga arte de heroes desde Deadlock Wiki: icono, pose Gloat y pose Critical (poca vida).

Uso, desde la carpeta del proyecto:

    python scripts/descargar_wiki.py            # solo lo que falta
    python scripts/descargar_wiki.py --force    # vuelve a descargar todo

Para cada heroe de assets/heroes/acentos.json busca en deadlock.wiki (misma API que
scripts/descargar_heroes.py) los archivos `<Hero>_icon_2025.png` / `_icon_v2.png` /
`_icon.png` / `_icon_old.png` / `_MM.png` (en ese orden), `<Hero>_Gloat.png` y
`<Hero>_Critical.png` / `_Critical_Health.png`
(variantes de nombre incluidas) y los guarda como WebP en:

    assets/heroes/icons/<clave>.webp      96x96   (icono de heroe)
    assets/heroes/gloat/<clave>.webp      280 px de alto (pose de victoria)
    assets/heroes/critical/<clave>.webp   280 px de alto (pose de poca vida)

Proyecto fan, no afiliado a Valve. El arte es de Valve Corporation y se toma de la wiki
comunitaria (deadlock.wiki), igual que los renders de assets/heroes/.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from data.game import hero_key  # noqa: E402

DESTINO = RAIZ / "assets" / "heroes"
ACENTOS = DESTINO / "acentos.json"
UA = {"User-Agent": "deadlock-tracker/0.2 (fan project)"}
TIPOS = ("icons", "gloat", "critical")
MAX_BYTES = 4_000_000

_RE_GLOAT = re.compile(r"_gloat_?\.png$", re.I)
_RE_CRITICAL = re.compile(r"_(?:critical(?:_health)?|ciritcal)_?\.png$", re.I)
# icono de heroe por prioridad: 2025 > v2 > base > antiguo > miniatura del minimapa
_ICON_PRIORITY = (
    re.compile(r"_icon_2025\.png$", re.I),
    re.compile(r"_icon_v2\.png$", re.I),
    re.compile(r"_icon\.png$", re.I),
    re.compile(r"_icon_old\.png$", re.I),
    re.compile(r"_mm\.png$", re.I),
)


def _api(params: dict) -> dict:
    params = dict(params, format="json")
    url = "https://deadlock.wiki/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.load(resp)


def _archivos_heroe(nombre: str) -> list[str]:
    """Nombres de archivo (File:...) del heroe que empiezan por su nombre."""
    prefijo = nombre.replace(" ", "_") + "_"
    data = _api({"action": "query", "list": "allimages", "aiprefix": prefijo, "ailimit": "500", "aifilter": "images"})
    return [i["name"] for i in data.get("query", {}).get("allimages", [])]


def clasificar(nombres: list[str]) -> dict[str, str]:
    """Lista de archivos del heroe -> {'icons': nombre, 'gloat': nombre, 'critical': nombre}."""
    out: dict[str, str] = {}
    for pattern in _ICON_PRIORITY:
        hit = sorted(n for n in nombres if pattern.search(n) and "temp" not in n.lower())
        if hit:
            out["icons"] = hit[0]
            break
    hit = sorted(n for n in nombres if _RE_GLOAT.search(n) and "old" not in n.lower())
    if hit:
        out["gloat"] = hit[-1]
    hit = sorted(n for n in nombres if _RE_CRITICAL.search(n) and "ver1" not in n.lower() and "_v1" not in n.lower())
    if hit:
        out["critical"] = hit[-1]
    return out


def _urls(titulos: list[str]) -> dict[str, str]:
    urls: dict[str, str] = {}
    for i in range(0, len(titulos), 40):
        lote = titulos[i : i + 40]
        data = _api({"action": "query", "titles": "|".join(lote), "prop": "imageinfo", "iiprop": "url|size"})
        for page in data.get("query", {}).get("pages", {}).values():
            if "missing" in page:
                continue
            info = (page.get("imageinfo") or [{}])[0]
            url = info.get("url")
            if url:
                # el titulo normalizado de la API usa espacios
                urls[str(page.get("title") or "").replace(" ", "_").split(":", 1)[-1]] = url
    return urls


def _descargar(url: str) -> Image.Image:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("imagen demasiado grande")
    return Image.open(io.BytesIO(raw)).convert("RGBA")


def _guardar(img: Image.Image, ruta: Path, tipo: str) -> None:
    if tipo == "icons":
        img.thumbnail((128, 128), Image.LANCZOS)
    elif img.height > 380:
        ratio = 380 / img.height
        img = img.resize((max(1, round(img.width * ratio)), 380), Image.LANCZOS)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    img.save(ruta, "WEBP", quality=86, method=6)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    acentos = json.loads(ACENTOS.read_text(encoding="utf-8"))
    heroes = sorted({(k, v.get("nombre")) for k, v in acentos.items() if v.get("nombre")})
    faltan = {
        k: [t for t in TIPOS if args.force or not (DESTINO / t / f"{k}.webp").is_file()]
        for k, _ in heroes
    }
    faltan = {k: v for k, v in faltan.items() if v}
    print(f"heroes: {len(heroes)} · con arte por descargar: {len(faltan)}", flush=True)
    if not faltan:
        return 0

    # 1) listar archivos por heroe (secuencial con pausa corta para no saturar la wiki)
    por_heroe: dict[str, dict[str, str]] = {}
    for clave, nombre in heroes:
        if clave not in faltan:
            continue
        try:
            nombres = _archivos_heroe(nombre)
        except Exception as err:  # noqa: BLE001
            print(f"ERROR listado {nombre}: {err}", flush=True)
            continue
        elegidos = clasificar(nombres)
        por_heroe[clave] = {t: elegidos[t] for t in faltan[clave] if t in elegidos}
        time.sleep(0.12)

    # 2) resolver URLs en lotes
    titulos = sorted({f"File:{n}" for d in por_heroe.values() for n in d.values()})
    urls = _urls(titulos)

    # 3) descargar y convertir en paralelo
    tareas = []
    for clave, d in por_heroe.items():
        for tipo, nombre in d.items():
            url = urls.get(nombre)
            if url:
                tareas.append((clave, tipo, nombre, url))
    print(f"descargas: {len(tareas)}", flush=True)

    def bajar(tarea):
        clave, tipo, nombre, url = tarea
        try:
            img = _descargar(url)
            _guardar(img, DESTINO / tipo / f"{clave}.webp", tipo)
            return clave, tipo, img.size, None
        except Exception as err:  # noqa: BLE001
            return clave, tipo, None, str(err)

    errores = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for clave, tipo, size, err in pool.map(bajar, tareas):
            if err:
                errores += 1
                print(f"ERROR {tipo} {clave}: {err}", flush=True)
            else:
                print(f"OK {tipo} {clave}: {size}", flush=True)

    for tipo in TIPOS:
        n = len(list((DESTINO / tipo).glob("*.webp"))) if (DESTINO / tipo).is_dir() else 0
        print(f"total {tipo}: {n}", flush=True)
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
