"""Descarga los renders que faltan de Deadlock Wiki (mismo origen que los ya incluidos).

Uso, desde la carpeta del proyecto:

    python scripts/descargar_heroes.py

Para cada heroe de assets/heroes/acentos.json (y de la tabla heroes de la base local)
busca "File:<Nombre> Render.png" (o "<Nombre>.png") en deadlock.wiki, recorta el
personaje con la misma tuberia que scripts/preparar_heroes.py, guarda
assets/heroes/<slug>.webp (alto 480 px, transparencia) y anade su acento si falta.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))
import diseno  # noqa: E402
from preparar_heroes import color_de_acento, recortar  # noqa: E402
from PIL import Image  # noqa: E402
from io import BytesIO  # noqa: E402

from data.game import hero_key  # noqa: E402
from services.cache import cache_dir  # noqa: E402

DESTINO = RAIZ / "assets" / "heroes"
CACHE = cache_dir() / "wiki-heroes"
UA = {"User-Agent": "deadlock-tracker/0.2 (fan project)"}
SUFIJOS = (" Render.png", ".png")


def _wiki(params: dict) -> dict:
    url = "https://deadlock.wiki/api.php?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.load(resp)


def _urls_por_nombre(nombres: list[str]) -> dict[str, str]:
    """Nombre de heroe -> URL de su render (prefiere Render.png sobre el icono .png)."""
    urls: dict[str, str] = {}
    for sufijo in SUFIJOS:
        titulos = [f"File:{n}{sufijo}" for n in nombres if n not in urls]
        for i in range(0, len(titulos), 40):
            lote = titulos[i : i + 40]
            data = _wiki({
                "action": "query",
                "titles": "|".join(lote),
                "prop": "imageinfo",
                "iiprop": "url|size",
                "format": "json",
            })
            paginas = data.get("query", {}).get("pages", {})
            for page in paginas.values():
                if "missing" in page:
                    continue
                info = (page.get("imageinfo") or [{}])[0]
                url = info.get("url")
                if not url:
                    continue
                # el titulo normalizado puede llevar guiones bajos o entidades
                for n in nombres:
                    if page.get("title") in (f"File:{n}{sufijo}", f"File:{n}{sufijo}".replace(" ", "_")):
                        urls[n] = url
                        break
                else:
                    # comparacion laxa por nombre de archivo
                    base = urllib.parse.unquote(url.rsplit("/", 1)[-1])
                    for n in nombres:
                        if base in (f"{n}{sufijo}".replace(" ", "_"), f"{n}{sufijo}"):
                            urls.setdefault(n, url)
                            break
    return urls


def _descargar(url: str) -> Image.Image:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read(6_000_001)
    if len(raw) > 6_000_000:
        raise ValueError("imagen demasiado grande")
    return Image.open(BytesIO(raw)).convert("RGBA")


def _nombres() -> list[str]:
    acentos = json.loads((DESTINO / "acentos.json").read_text(encoding="utf-8"))
    nombres = {v.get("nombre") for v in acentos.values() if v.get("nombre")}
    db = RAIZ / "deadlock.db"
    if db.is_file():
        try:
            conn = sqlite3.connect(db)
            try:
                nombres.update(r[0] for r in conn.execute("SELECT name FROM heroes") if r[0])
            finally:
                conn.close()
        except sqlite3.Error:
            pass
    return sorted(n for n in nombres if n and n != "hero_testhero")


def main() -> int:
    DESTINO.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    ruta_acentos = DESTINO / "acentos.json"
    acentos = json.loads(ruta_acentos.read_text(encoding="utf-8"))
    nombres = _nombres()
    faltan = [n for n in nombres if not (DESTINO / f"{hero_key(n)}.webp").is_file()]
    print(f"heroes: {len(nombres)} · sin render local: {len(faltan)}", flush=True)
    if not faltan:
        return 0
    urls = _urls_por_nombre(faltan)
    errores = 0
    for nombre in faltan:
        url = urls.get(nombre)
        if not url:
            print(f"SIN FUENTE {nombre}", flush=True)
            errores += 1
            continue
        try:
            rgba = recortar(_descargar(url))
        except Exception as err:  # noqa: BLE001
            print(f"ERROR {nombre}: {err}", flush=True)
            errores += 1
            continue
        clave = hero_key(nombre)
        rgba.save(DESTINO / f"{clave}.webp", "WEBP", quality=86, method=6)
        previo = (acentos.get(clave) or {}).get("acento")
        acento = color_de_acento(rgba) or previo or diseno.SALVIA
        acentos[clave] = {"nombre": nombre, "acento": acento}
        print(f"OK {nombre}: {clave}.webp {rgba.size} acento {acento}", flush=True)
    ruta_acentos.write_text(json.dumps(acentos, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
