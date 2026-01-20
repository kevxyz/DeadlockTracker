"""Diseño del dashboard: paleta, tipografía, CSS y piezas en HTML.

No importa Streamlit ni Altair: solo arma strings y lee los renders ya preparados
(assets/heroes), así que se puede probar sin instalar nada más.

Paleta de datos: pasa todas las comprobaciones de scripts/validate_palette.js en
modo oscuro, sobre los dos fondos (#222021 y #2f4442): banda de luminosidad,
croma, separación para daltonismo, visión normal y contraste 3:1. Hoy el dashboard
solo usa la ranura 1 (cian, en las líneas); las otras dos quedan para gráficos
con varias series.
Los estados (bueno y malo) son fijos y siempre van con texto, nunca solo con color.
"""
from __future__ import annotations

import base64
import html
import json
import math
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

CARPETA_HEROES = Path(__file__).resolve().parent / "assets" / "heroes"
ENCABEZADO = Path(__file__).resolve().parent / "assets" / "encabezado.webp"  # la portada de Deadlock, a todo el ancho

# Tonos del juego (los cinco de la paleta de referencia).
FONDO = "#222021"        # página y gráficos
SUPERFICIE = "#2f4442"   # barra de controles y tarjetas
LINEA = "#3f5d4d"        # separadores, rejilla y pistas
SALVIA = "#72947f"       # acento de la interfaz
CREMA = "#efdebf"        # texto principal
CREMA_SUAVE = "#bfb8a0"  # texto secundario: crema al 75 % sobre superficie

# Fondo de página: un resplandor salvia arriba a la izquierda, como el verde de la portada, y el carbón del juego
FONDO_PAGINA = (
    "radial-gradient(90rem 34rem at 12% -8%,rgba(114,148,127,.28),transparent 70%),"
    "linear-gradient(180deg,#2b3d3a 0,#222021 34rem),#222021"
)

# Colores de datos, en orden fijo. Sacados de los renders.
DATO = "#17a2b0"         # ranura 1: cian (Kelvin, Dynamo)
DATO_2 = "#dc7433"       # ranura 2: naranja (Haze)
DATO_3 = "#a07be8"       # ranura 3: violeta (Mirage)

# Estados. Victoria, y win rate de 50 % o más, son buenos; derrota, y menos de 50 %, malos.
ESTADO_BUENO = SALVIA
ESTADO_MALO = "#ef6a5f"  # coral, tono rojo de los renders; 3.4:1 sobre superficie

FUENTE_TITULO = '"Big Shoulders Display", "Source Sans 3", system-ui, sans-serif'
FUENTE_TEXTO = '"Source Sans 3", system-ui, -apple-system, "Segoe UI", sans-serif'

# ------------------------------------------------------------------------- CSS
# Una sola línea, sin saltos: st.markdown corta un bloque <style> en las líneas vacías.
_IMPORTACION = (
    "@import url('https://fonts.googleapis.com/css2?"
    "family=Big+Shoulders+Display:wght@600;700;800&"
    "family=Source+Sans+3:wght@400;600;700&display=swap');"
)
_VARIABLES = (
    f":root{{--fondo:{FONDO};--superficie:{SUPERFICIE};--linea:{LINEA};--salvia:{SALVIA};"
    f"--crema:{CREMA};--crema-suave:{CREMA_SUAVE};--dato:{DATO};"
    f"--bueno:{ESTADO_BUENO};--malo:{ESTADO_MALO};}}"
)
_REGLAS = [
    # Página y tipografía base
    f".stApp{{background:{FONDO_PAGINA};color:var(--crema);font-family:{FUENTE_TEXTO};}}",
    '[data-testid="stHeader"]{background:transparent;}',
    # Sin el ícono de enlace que Streamlit pone al lado de cada título
    '[data-testid="stHeaderActionElements"],h1 a[href^="#"],h2 a[href^="#"],h3 a[href^="#"],h4 a[href^="#"]{display:none!important;}',
    f"h1,h2,h3{{font-family:{FUENTE_TITULO};color:var(--crema);letter-spacing:.01em;}}",
    # Barra de controles: una franja sobre la superficie, con el borde del tema
    '[data-testid="stVerticalBlockBorderWrapper"]{background:var(--superficie);border-color:var(--linea)!important;border-radius:8px;}',
    # Indicadores: un divisor fino en vez de tarjetas
    '[data-testid="stMetric"]{border-left:1px solid var(--linea);padding-left:1rem;}',
    '[data-testid="stMetricLabel"] p{color:var(--crema-suave);font-size:.95rem;font-weight:600;}',
    f'[data-testid="stMetricValue"]{{font-family:{FUENTE_TITULO};font-size:2.7rem;font-weight:700;line-height:1;color:var(--crema);}}',
    '[data-testid="stMetricDelta"]{color:var(--crema-suave);}',
    # Pestañas
    'button[data-baseweb="tab"]{font-size:1rem;font-weight:600;color:var(--crema-suave);}',
    'button[data-baseweb="tab"][aria-selected="true"]{color:var(--crema);}',
    '[data-baseweb="tab-highlight"]{background-color:var(--salvia);}',
    '[data-baseweb="tab-border"]{background-color:var(--linea);}',
    # Botón principal (Sincronizar ahora)
    '[data-testid="stBaseButton-primary"],button[kind="primary"]{background:var(--salvia);color:var(--fondo);border:0;font-weight:700;}',
    '[data-testid="stBaseButton-primary"]:hover,button[kind="primary"]:hover{background:#86a893;color:var(--fondo);border:0;}',
    # Campos y selectores con fondo oscuro, sin depender del tema del navegador
    '[data-baseweb="input"],[data-baseweb="select"]>div{background-color:var(--fondo)!important;border-color:var(--linea)!important;}',
    'input{color:var(--crema)!important;}',
    '[data-baseweb="tag"]{background-color:var(--linea)!important;}',
    ':focus-visible{outline:2px solid var(--crema);outline-offset:2px;}',
    # Encabezado de la página
    # Portada de Deadlock a todo el ancho del encabezado y «Tracker de partidas»; si falta la imagen, el nombre escrito
    '.solo-lector{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;}',
    '.marca-imagen{display:block;width:100%;height:auto;aspect-ratio:5/2;object-fit:cover;object-position:50% 40%;border-radius:8px;}',
    f'.marca-tracker{{margin:1rem 0 0;font-family:{FUENTE_TITULO};font-size:2.1rem;font-weight:700;line-height:1;letter-spacing:.02em;color:var(--crema);}}',
    f'.marca-texto{{margin:0;font-family:{FUENTE_TITULO};font-size:clamp(3.6rem,9vw,7.4rem);font-weight:800;line-height:.84;}}',
    '.encabezado-detalle{margin:1.3rem 0 0;padding-left:.9rem;border-left:3px solid var(--salvia);color:var(--crema-suave);font-size:1.05rem;font-variant-numeric:tabular-nums;max-width:40ch;}',
    # Héroe más jugado, en grande
    '.destacado{margin:0;display:flex;flex-direction:column;align-items:flex-end;text-align:right;}',
    '.destacado-arte{height:250px;width:100%;display:flex;align-items:flex-end;justify-content:flex-end;border-bottom:3px solid var(--acento);}',
    '.destacado-arte img{height:100%;width:auto;max-width:100%;object-fit:contain;}',
    f'.destacado-nombre{{display:block;margin-top:.6rem;font-family:{FUENTE_TITULO};font-size:1.9rem;font-weight:700;line-height:1;color:var(--crema);}}',
    '.destacado-datos{display:block;color:var(--crema-suave);font-size:.95rem;font-variant-numeric:tabular-nums;}',
    f'.destacado-inicial{{font-family:{FUENTE_TITULO};font-size:6rem;font-weight:800;line-height:1;color:var(--crema-suave);}}',
    # Tarjetas de héroes
    '.tarjetas-heroes{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:.9rem;margin:.5rem 0 1.25rem;}',
    '.heroe{background:var(--superficie);border-radius:6px;overflow:hidden;box-shadow:inset 0 3px 0 var(--acento);}',
    '.heroe-arte{aspect-ratio:4/5;background:var(--fondo);display:flex;align-items:flex-end;justify-content:center;}',
    '.heroe-arte img{width:100%;height:100%;object-fit:cover;object-position:50% 14%;}',
    f'.heroe-inicial{{font-family:{FUENTE_TITULO};font-size:4.5rem;font-weight:800;line-height:1;color:var(--crema-suave);padding-bottom:1.25rem;}}',
    # Sin render todavía: una franja corta con la inicial, para no dejar cuadros vacíos
    '.heroe-arte.sin-render{aspect-ratio:auto;height:3.6rem;justify-content:flex-start;align-items:center;padding:0 .9rem;}',
    '.heroe-arte.sin-render .heroe-inicial{font-size:2.4rem;padding:0;line-height:1;}',
    '.heroe-cuerpo{padding:.8rem .9rem 1rem;}',
    f'.heroe-nombre{{margin:0;font-family:{FUENTE_TITULO};font-size:1.5rem;font-weight:700;line-height:1.05;color:var(--crema);}}',
    '.heroe-datos{margin:.2rem 0 .65rem;color:var(--crema-suave);font-size:.92rem;font-variant-numeric:tabular-nums;}',
    '.pista{position:relative;height:7px;border-radius:4px;background:var(--linea);}',
    '.pista>span{display:block;height:100%;border-radius:4px;background:var(--color);}',
    '.pista::after{content:"";position:absolute;left:50%;top:-3px;bottom:-3px;width:1px;background:var(--crema-suave);}',
    '.pista-etiqueta{margin:.45rem 0 0;color:var(--crema);font-size:.9rem;font-variant-numeric:tabular-nums;}',
    # Pantallas angostas
    '@media (max-width:760px){.destacado{align-items:flex-start;text-align:left;}.destacado-arte{height:190px;justify-content:flex-start;}.tarjetas-heroes{grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;}}',
    '@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important;}}',
]
CSS = _IMPORTACION + _VARIABLES + "".join(_REGLAS)


# ---------------------------------------------------------------- héroes (datos)
def slug(nombre: str) -> str:
    """'Lady Geist' -> 'lady-geist'. Es el nombre de archivo de cada render."""
    base = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")


def _num(valor):
    """Número, o None si el valor falta o es NaN."""
    if valor is None:
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(numero) else numero


@lru_cache(maxsize=None)
def _acentos() -> dict:
    try:
        return json.loads((CARPETA_HEROES / "acentos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def acento(nombre: str) -> str:
    """Color de acento del héroe, sacado de su render. Sin render: salvia."""
    valor = str(_acentos().get(slug(nombre), {}).get("acento", ""))
    return valor if re.fullmatch(r"#[0-9a-fA-F]{6}", valor) else SALVIA


@lru_cache(maxsize=None)
def retrato(nombre: str) -> str | None:
    """Render del héroe como data URI (WebP con transparencia), o None si no existe."""
    ruta = CARPETA_HEROES / f"{slug(nombre)}.webp"
    if not ruta.is_file():
        return None
    return "data:image/webp;base64," + base64.b64encode(ruta.read_bytes()).decode("ascii")


# ------------------------------------------------------------ piezas en HTML
def _e(texto) -> str:
    return html.escape(str(texto), quote=True)


def _arte(nombre: str, clase: str, alternativo: str) -> str:
    """Render del héroe, o su inicial sobre fondo liso si todavía no hay render."""
    uri = retrato(nombre)
    if uri:
        return f'<img src="{uri}" alt="{_e(alternativo)}">'
    return f'<span class="{clase}" aria-hidden="true">{_e(str(nombre)[:1].upper())}</span>'


@lru_cache(maxsize=None)
def _encabezado_uri() -> str | None:
    """Portada de Deadlock como data URI (WebP), o None si el archivo no está."""
    if not ENCABEZADO.is_file():
        return None
    return "data:image/webp;base64," + base64.b64encode(ENCABEZADO.read_bytes()).decode("ascii")


def titulo_html(detalle: str | None = None) -> str:
    """Portada de Deadlock, «Tracker de partidas» debajo y, si hay, el detalle (cuenta y período)."""
    uri = _encabezado_uri()
    if uri:
        marca = f'<h1 class="solo-lector">Deadlock tracker</h1><img class="marca-imagen" src="{uri}" alt="Deadlock">'
    else:
        marca = '<h1 class="marca-texto">Deadlock tracker</h1>'
    parrafo = f'<p class="encabezado-detalle">{_e(detalle)}</p>' if detalle else ""
    return f'<div class="encabezado-titulo">{marca}<p class="marca-tracker">Tracker de partidas</p>{parrafo}</div>'


def destacado_html(nombre: str, partidas, win_rate) -> str:
    """Héroe más jugado, en grande, con su render y su color de acento."""
    wr = _num(win_rate)
    datos = f"{_e(partidas)} partidas" + ("" if wr is None else f", {wr:.1f}% de victorias")
    return (
        f'<figure class="destacado" style="--acento:{acento(nombre)}">'
        f'<div class="destacado-arte">{_arte(nombre, "destacado-inicial", nombre)}</div>'
        f'<figcaption><span class="destacado-nombre">{_e(nombre)}</span>'
        f'<span class="destacado-datos">{datos}</span></figcaption></figure>'
    )


def tarjeta_heroe_html(nombre: str, partidas, win_rate, kda) -> str:
    """Tarjeta de un héroe: render, partidas, KDA y una pista de win rate con marca al 50 %."""
    wr, k = _num(win_rate), _num(kda)
    if wr is None:
        pista = '<div class="pista"></div>'
        etiqueta = "Sin partidas con resultado"
    else:
        color = ESTADO_BUENO if wr >= 50 else ESTADO_MALO
        ancho = min(max(wr, 0.0), 100.0)
        pista = f'<div class="pista" style="--color:{color}"><span style="width:{ancho:.1f}%"></span></div>'
        etiqueta = f"{wr:.1f}% de victorias"
    datos = f"{_e(partidas)} partidas" + ("" if k is None else f", KDA {k:.2f}")
    arte_clase = "heroe-arte" if retrato(nombre) else "heroe-arte sin-render"
    return (
        f'<article class="heroe" style="--acento:{acento(nombre)}">'
        f'<div class="{arte_clase}">{_arte(nombre, "heroe-inicial", "")}</div>'
        f'<div class="heroe-cuerpo"><h3 class="heroe-nombre">{_e(nombre)}</h3>'
        f'<p class="heroe-datos">{datos}</p>{pista}'
        f'<p class="pista-etiqueta">{etiqueta}</p></div></article>'
    )


def tarjetas_heroes_html(tarjetas: list[str]) -> str:
    return '<section class="tarjetas-heroes">' + "".join(tarjetas) + "</section>"
