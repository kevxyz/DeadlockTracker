"""Diseño del dashboard: paleta, tipografía, CSS y piezas HTML.

No usa Streamlit ni Altair: solo arma strings y lee los renders listos
(assets/heroes), así que se puede probar sin instalar nada más.

Paleta de datos: pasa las comprobaciones de scripts/validate_palette.js en modo oscuro,
sobre los dos fondos (#222021 y #2f4442): luminosidad, croma, daltonismo, visión normal
y contraste 3:1. El dashboard usa la ranura 1 (cian, en las líneas); las otras dos son
para gráficos con varias series.
Los estados (bueno y malo) siempre van con texto, no solo con color.
"""
from __future__ import annotations

import base64
import html
import json
import math
import re
import unicodedata
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

# carpeta con los renders listos de cada héroe
CARPETA_HEROES = Path(__file__).resolve().parent / "assets" / "heroes"
CARPETA_FUENTES = Path(__file__).resolve().parent / "assets" / "fonts"
ENCABEZADO = (
    Path(__file__).resolve().parent / "assets" / "encabezado-sin-deadlock.webp"
)
TITULO = Path(__file__).resolve().parent / "assets" / "title.png"

# Tonos del juego (los cinco de la paleta de referencia).
FONDO = "#101311"        # página y gráficos
SUPERFICIE = "#1a2420"   # barra de controles y tarjetas
LINEA = "#34473d"        # separadores, rejilla y pistas
SALVIA = "#91b39a"       # acento de la interfaz
CREMA = "#f1e5cb"        # texto principal
CREMA_SUAVE = "#c7bea7"  # texto secundario

# Fondo de página: un resplandor salvia arriba a la izquierda, como el verde de la portada, y el carbón del juego
FONDO_PAGINA = (
    "radial-gradient(90rem 34rem at 12% -8%,rgba(145,179,154,.22),transparent 70%),"
    "radial-gradient(58rem 28rem at 92% 12%,rgba(61,80,72,.2),transparent 72%),"
    "linear-gradient(180deg,#17201c 0,#101311 34rem),#101311"
)

# Colores de datos, en orden fijo. Sacados de los renders.
DATO = "#17a2b0"         # ranura 1: cian (Kelvin, Dynamo)
DATO_2 = "#dc7433"       # ranura 2: naranja (Haze)
DATO_3 = "#a07be8"       # ranura 3: violeta (Mirage)

# Estados. Victoria, y win rate de 50 % o más, son buenos; derrota, y menos de 50 %, malos.
ESTADO_BUENO = SALVIA
ESTADO_MALO = "#ef6a5f"  # coral, tono rojo de los renders; 3.4:1 sobre superficie
RESULTADO_VICTORIA = "#9ce3b0"
RESULTADO_DERROTA = "#ff8f85"

FUENTE_TITULO = '"Valve Pulp", "Big Shoulders Display", "Source Sans 3", system-ui, sans-serif'
FUENTE_HEROE = '"Valve Occult", "Source Sans 3", system-ui, sans-serif'
FUENTE_TEXTO = '"Source Sans 3", system-ui, -apple-system, "Segoe UI", sans-serif'
_FACTION_WORDMARKS = {
    "hidden-king": "https://cdn.deadlock.wiki/Hidden_King_name.png",
    "archmother": "https://cdn.deadlock.wiki/Archmother_name.png",
}


@cache
def _encabezado_uri(ruta: Path = ENCABEZADO) -> str | None:
    """Portada de Deadlock como data URI (WebP), o None si el archivo no está."""
    if not ruta.is_file():
        return None
    return "data:image/webp;base64," + base64.b64encode(ruta.read_bytes()).decode("ascii")


@cache
def _fuente_uri(nombre: str) -> str | None:
    ruta = CARPETA_FUENTES / nombre
    if not ruta.is_file():
        return None
    return base64.b64encode(ruta.read_bytes()).decode("ascii")


def _font_face(family: str, filename: str, weight: int) -> str:
    uri = _fuente_uri(filename)
    if not uri:
        return ""
    return (
        f"@font-face{{font-family:'{family}';src:url('data:font/woff2;base64,{uri}') "
        f"format('woff2');font-style:normal;font-weight:{weight};font-display:swap;}}"
    )


# ------------------------------------------------------------------------- CSS
# Una sola línea, sin saltos: st.markdown corta un bloque <style> en las líneas vacías.
_IMPORTACION = (
    "@import url('https://fonts.googleapis.com/css2?"
    "family=Big+Shoulders+Display:wght@600;700;800&"
    "family=Source+Sans+3:wght@400;600;700&display=swap');"
    + _font_face("Valve Pulp", "ValvePulp-Bold.woff2", 700)
    + _font_face("Valve Occult", "ValveOccult-SemiBold.woff2", 600)
)
_VARIABLES = (
    f":root{{--fondo:{FONDO};--superficie:{SUPERFICIE};--linea:{LINEA};--salvia:{SALVIA};"
    f"--crema:{CREMA};--crema-suave:{CREMA_SUAVE};--dato:{DATO};"
    f"--bueno:{ESTADO_BUENO};--malo:{ESTADO_MALO};}}"
)
_PORTADA = _encabezado_uri()
_FONDO_PORTADA = (
    f'.stApp{{background-image:linear-gradient(180deg,rgba(16,19,17,.32) 0%,rgba(16,19,17,.58) 35%,rgba(16,19,17,.92) 80%,#101311 100%),'
    f'url("{_PORTADA}"),{FONDO_PAGINA.rsplit(",", 1)[0]};'
    'background-size:100% 100%,100% auto,100% 100%,100% 100%,100% 100%;'
    'background-position:center top;background-repeat:no-repeat;}'
    if _PORTADA
    else ""
)
_REGLAS = [
    # Página y tipografía base
    f".stApp{{background:{FONDO_PAGINA};color:var(--crema);font-family:{FUENTE_TEXTO};}}",
    '[data-testid="stMain"]{position:relative;isolation:isolate;}',
    '[data-testid="stMainBlockContainer"]{position:relative;z-index:2;}',
    '[data-testid="stMainBlockContainer"]{max-width:1440px;padding-top:2rem;padding-bottom:6rem;}',
    '[data-testid="stHeader"]{background:transparent;}',
    # Sin el ícono de enlace que Streamlit pone al lado de cada título
    '[data-testid="stHeaderActionElements"],h1 a[href^="#"],h2 a[href^="#"],h3 a[href^="#"],h4 a[href^="#"]{display:none!important;}',
    f"h1,h2,h3{{font-family:{FUENTE_TITULO};color:var(--crema);letter-spacing:.01em;}}",
    'h2{margin-top:1.75rem;margin-bottom:.9rem;}',
    '[data-testid="stTabs"]{margin-top:1.35rem;}',
    # Barra de controles: una franja sobre la superficie, con el borde del tema
    '[data-testid="stVerticalBlockBorderWrapper"]{background:var(--superficie);border-color:var(--linea)!important;border-radius:8px;}',
    # Indicadores: un divisor fino en vez de tarjetas
    '[data-testid="stMetric"]{border-left:1px solid var(--linea);padding-left:1rem;}',
    '[data-testid="stMetricLabel"] p{color:var(--crema-suave);font-size:.95rem;font-weight:600;}',
    f'[data-testid="stMetricValue"]{{font-family:{FUENTE_TITULO};font-size:2.7rem;font-weight:700;line-height:1;color:var(--crema);}}',
    '[data-testid="stMetricDelta"]{color:var(--crema-suave);}',
    # Pestañas
    '[data-testid="stTabs"] [role="tablist"]{display:flex;gap:.55rem;padding:.55rem;background:linear-gradient(135deg,rgba(47,68,66,.96),rgba(34,32,33,.92));border:1px solid rgba(114,148,127,.48);border-radius:12px;box-shadow:0 .65rem 1.6rem rgba(0,0,0,.25);}',
    '[data-testid="stTabs"] [role="tab"]{display:flex;align-items:center;justify-content:center;min-height:3.6rem;min-width:7rem;flex:0 0 auto;padding:.8rem 1.35rem!important;border:1px solid rgba(239,222,191,.12);border-radius:9px;color:var(--crema-suave);font-family:"Source Sans 3",system-ui,sans-serif;font-weight:700;letter-spacing:.015em;white-space:nowrap;transition:background .18s ease,border-color .18s ease,color .18s ease,transform .18s ease;}',
    '[data-testid="stTabs"] [role="tab"] p{margin:0!important;color:inherit!important;font-size:clamp(1.3rem,1.65vw,1.5rem)!important;font-weight:inherit!important;line-height:1.2!important;}',
    '[data-testid="stTabs"] [role="tab"]:hover{background:rgba(239,222,191,.08);border-color:rgba(239,222,191,.24);color:var(--crema);transform:translateY(-1px);}',
    '[data-testid="stTabs"] [role="tab"][aria-selected="true"]{background:linear-gradient(135deg,rgba(114,148,127,.38),rgba(114,148,127,.16));border-color:rgba(156,227,176,.58);color:var(--crema);box-shadow:inset 0 1px 0 rgba(239,222,191,.1),0 .25rem .7rem rgba(0,0,0,.2);}',
    '[data-testid="stTabs"] .react-aria-SelectionIndicator{display:none!important;}',
    '@media (max-width:760px){[data-testid="stTabs"] [role="tablist"]{gap:.35rem;padding:.35rem;overflow-x:auto;}[data-testid="stTabs"] [role="tab"]{min-height:3.25rem;min-width:6.5rem;padding:.7rem 1rem!important;}[data-testid="stTabs"] [role="tab"] p{font-size:1.2rem!important;}}',
    '.st-key-streak-metric-win [data-testid="stMetricValue"]{color:#a7e8ba;}',
    '.st-key-streak-metric-loss [data-testid="stMetricValue"]{color:#ffaaa1;}',
    '.racha-resultados{display:flex;flex-wrap:wrap;gap:.24rem;margin-top:.4rem;}',
    '.racha-resultado{display:grid;place-items:center;min-width:1.45rem;height:1.45rem;padding:0 .25rem;border:1px solid;border-radius:4px;font-size:.82rem;font-weight:800;line-height:1;font-variant-numeric:tabular-nums;}',
    '.racha-resultado.victoria{background:#234e38;border-color:#70bd89;color:#d0f7d8;}',
    '.racha-resultado.derrota{background:#702e34;border-color:#e47a75;color:#ffe0dc;}',
    '.racha-resultado.desconocido{background:#343638;border-color:#8c8c88;color:#f1e8d8;}',
    '.st-key-player-browser [data-testid="stVerticalBlockBorderWrapper"]{background:radial-gradient(ellipse at 50% 0%,rgba(114,148,127,.22),transparent 65%),linear-gradient(135deg,rgba(47,68,66,.96),rgba(34,32,33,.98));border-color:rgba(156,227,176,.3)!important;border-radius:14px;box-shadow:0 1rem 2.8rem rgba(0,0,0,.26),inset 0 1px 0 rgba(239,222,191,.08);}',
    '.player-browser-heading{display:flex;flex-direction:column;gap:.22rem;margin:.1rem 0 1rem;}',
    f'.player-browser-heading strong{{font-family:{FUENTE_TITULO};font-size:1.55rem;line-height:1.2;color:var(--crema);}}',
    '.player-browser-heading span{color:var(--crema-suave);font-size:.98rem;}',
    '.st-key-matches-filters [data-testid="stVerticalBlockBorderWrapper"]{background:linear-gradient(120deg,rgba(47,68,66,.72),rgba(34,32,33,.92));border-color:rgba(114,148,127,.34)!important;border-radius:10px;}',
    '.st-key-language-choice [role="radiogroup"]{justify-content:flex-end;gap:.3rem;}',
    '.st-key-language-choice [role="radiogroup"] label{padding:.3rem .6rem;border:1px solid rgba(239,222,191,.18);border-radius:7px;background:rgba(34,32,33,.48);}',
    # Botón principal (Sincronizar ahora)
    '[data-testid="stBaseButton-primary"],button[kind="primary"]{background:var(--salvia);color:var(--fondo);border:0;font-weight:700;}',
    '[data-testid="stBaseButton-primary"]:hover,button[kind="primary"]:hover{background:#86a893;color:var(--fondo);border:0;}',
    # Campos y selectores con fondo oscuro, sin depender del tema del navegador
    '[data-baseweb="input"],[data-baseweb="select"]>div{background-color:var(--fondo)!important;border-color:var(--linea)!important;}',
    'input{color:var(--crema)!important;}',
    '[data-baseweb="tag"]{background-color:var(--linea)!important;}',
    ':focus-visible{outline:2px solid var(--crema);outline-offset:2px;}',
    # Encabezado de la página
    # La portada va en el fondo global; «Tracker de partidas» queda en el encabezado
    '.st-key-brand-title{width:min(52vw,620px);max-width:none;margin:.55rem 0 0;}',
    '.st-key-brand-title [data-testid="stImage"]{width:100%;margin:0;}',
    '.st-key-brand-title [data-testid="stImage"] img{display:block;width:100%!important;height:auto!important;border-radius:0;box-shadow:none;}',
    '@media(max-width:760px){.st-key-brand-title{width:min(90vw,440px);margin:.45rem 0 0;}}',
    '.solo-lector{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0;}',
    f'.marca-tracker{{margin:1rem 0 0;font-family:{FUENTE_TITULO};font-size:2.1rem;font-weight:700;line-height:1;letter-spacing:.02em;color:var(--crema);}}',
    '.encabezado-detalle{margin:1.3rem 0 0;padding-left:.9rem;border-left:3px solid var(--salvia);color:var(--crema-suave);font-size:1.05rem;font-variant-numeric:tabular-nums;max-width:40ch;}',
    '.perfil-jugador{display:flex;align-items:center;gap:.85rem;width:fit-content;max-width:100%;padding:.7rem .9rem;background:rgba(34,32,33,.58);border:1px solid rgba(239,222,191,.2);border-radius:8px;backdrop-filter:blur(8px);}',
    '.perfil-avatar,.perfil-avatar-placeholder{width:3.75rem;height:3.75rem;flex:0 0 3.75rem;border-radius:50%;border:2px solid var(--salvia);background:var(--superficie);box-shadow:0 0 .9rem rgba(114,148,127,.3);}',
    '.perfil-avatar{object-fit:cover;}',
    f'.perfil-avatar-placeholder{{display:grid;place-items:center;font-family:{FUENTE_TITULO};font-size:2rem;font-weight:700;color:var(--crema);}}',
    '.perfil-datos{min-width:0;display:flex;flex-direction:column;gap:.16rem;}',
    '.perfil-nombre-row{display:flex;align-items:center;gap:.9rem;}',
    f'.perfil-nombre{{flex:1;font-family:{FUENTE_TITULO};font-size:1.5rem;font-weight:700;line-height:1;color:var(--crema);overflow-wrap:anywhere;}}',
    '.perfil-horas{display:flex;flex-direction:column;align-items:flex-end;white-space:nowrap;}',
    f'.perfil-horas strong{{font-family:{FUENTE_TITULO};font-size:1.35rem;line-height:1;color:var(--crema);font-variant-numeric:tabular-nums;}}',
    '.perfil-horas span{margin-top:.15rem;color:var(--crema-suave);font-size:.68rem;line-height:1.1;}',
    '.perfil-meta,.perfil-estado{color:var(--crema-suave);font-size:.88rem;line-height:1.25;}',
    '.perfil-estado{color:var(--crema);}',
    # Héroe más jugado, en grande
    '.destacado{margin:0;display:flex;flex-direction:column;align-items:flex-end;text-align:right;}',
    '.destacado-arte{position:relative;height:250px;width:100%;display:flex;align-items:flex-end;justify-content:flex-end;border-bottom:3px solid var(--acento);}',
    '.destacado-arte::before{content:"";position:absolute;right:9%;bottom:10%;width:58%;height:65%;border-radius:50%;background:var(--acento);filter:blur(34px);opacity:.28;pointer-events:none;}',
    '.destacado-arte img{position:relative;z-index:1;height:100%;width:auto;max-width:100%;object-fit:contain;filter:drop-shadow(0 .8rem 1rem rgba(0,0,0,.7)) drop-shadow(0 0 .7rem rgba(239,222,191,.18));transform-origin:bottom center;animation:hero-float 5s ease-in-out infinite;}',
    '@keyframes hero-float{0%,100%{transform:translateY(0)}50%{transform:translateY(-8px)}}',
    f'.destacado-nombre{{display:block;margin-top:.6rem;font-family:{FUENTE_TITULO};font-size:1.9rem;font-weight:700;line-height:1;color:var(--crema);}}',
    '.destacado-logotipo{max-width:100%;max-height:2.4rem;width:auto;object-fit:contain;object-position:right center;}',
    '.destacado-datos{display:block;color:var(--crema-suave);font-size:.95rem;font-variant-numeric:tabular-nums;}',
    '.destacado figcaption{display:flex;align-items:center;justify-content:flex-end;gap:.8rem;width:100%;}',
    '.destacado-info{display:flex;flex:1;min-width:0;flex-direction:column;align-items:flex-end;}',
    '.destacado-rango{display:flex;flex:0 0 auto;align-items:center;justify-content:flex-end;gap:.45rem;margin:0 0 .45rem;color:var(--crema);text-align:right;}',
    '.destacado-rango img{width:4.25rem;height:4.25rem;object-fit:contain;filter:drop-shadow(0 .35rem .55rem rgba(0,0,0,.48));}',
    '.destacado-rango-sin-percentil img{width:5rem;height:5rem;}',
    '.destacado-rango span{display:flex;flex-direction:column;align-items:flex-end;white-space:nowrap;}',
    '.destacado-rango strong{font-family:Valve Pulp,Source Sans 3,sans-serif;font-size:1.3rem;line-height:1.1;}',
    '.destacado-rango small{margin-top:.15rem;color:var(--crema-suave);font-size:.86rem;}',
    f'.destacado-inicial{{font-family:{FUENTE_TITULO};font-size:6rem;font-weight:800;line-height:1;color:var(--crema-suave);}}',
    '.selector-heroe{min-height:3.1rem;margin-top:.7rem;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:.3rem;text-align:center;}',
    '.selector-heroe img{max-width:100%;max-height:1.8rem;width:auto;object-fit:contain;}',
    '.selector-heroe-arte{position:relative;aspect-ratio:4/5;width:100%;display:flex;align-items:center;justify-content:center;overflow:hidden;background:rgba(34,32,33,.45);border-radius:7px;transition:transform .28s cubic-bezier(.2,.8,.2,1),filter .28s ease,box-shadow .28s ease;}',
    '.selector-heroe-arte img{position:relative;z-index:1;display:block;width:100%;height:100%;padding:0;object-fit:cover;object-position:center;transform:none;}',
    '.selector-heroe-arte.seleccionado{outline:2px solid var(--salvia);outline-offset:2px;box-shadow:0 0 1rem rgba(114,148,127,.4);}',
    '[class*="st-key-hero-card-image-"]{position:relative;}',
    '[class*="st-key-hero-card-image-"] [class*="st-key-hero-select-"]{position:static;}',
    '[class*="st-key-hero-card-image-"] [data-testid="stButton"]{position:absolute;inset:0;z-index:3;}',
    '[class*="st-key-hero-card-image-"] [data-testid="stButton"]>div,[class*="st-key-hero-card-image-"] [data-testid="stButton"] [data-testid="stTooltipIcon"],[class*="st-key-hero-card-image-"] [data-testid="stButton"] [data-testid="stTooltipHoverTarget"]{display:block;width:100%;height:100%;}',
    '[class*="st-key-hero-card-image-"] [data-testid="stButton"] button{width:100%;height:100%;padding:0;opacity:0;cursor:pointer;}',
    '[class*="st-key-hero-card-image-"]:hover .selector-heroe-arte{filter:brightness(1.08);transform:translateY(-2px);}',
    '[class*="st-key-hero-card-image-"]:focus-within .selector-heroe-arte{outline:2px solid var(--crema);outline-offset:3px;}',
    '.selector-heroe-arte.killstreak{isolation:isolate;border:1px solid rgba(89,174,255,.55);box-shadow:0 0 1.2rem rgba(35,137,255,.35),inset 0 0 .8rem rgba(35,137,255,.18);}',
    '.selector-heroe-arte.killstreak::before,.selector-heroe-arte.killstreak::after{content:"";position:absolute;z-index:0;left:8%;right:8%;bottom:-22%;height:72%;border-radius:50%;background:radial-gradient(ellipse at 30% 90%,rgba(50,145,255,.88),transparent 55%),radial-gradient(ellipse at 70% 85%,rgba(72,92,255,.72),transparent 58%),radial-gradient(ellipse at 50% 100%,rgba(27,113,255,.82),transparent 62%);filter:blur(11px);animation:blue-flame-pulse 2.8s ease-in-out infinite alternate;}',
    '.selector-heroe-arte.killstreak::after{left:18%;right:18%;bottom:-12%;height:58%;opacity:.75;filter:blur(17px);animation-delay:-1.4s;}',
    '@keyframes blue-flame-pulse{from{transform:translateY(4px) scaleX(.9);opacity:.65}to{transform:translateY(-7px) scaleX(1.08);opacity:1}}',
    f'.selector-heroe-placeholder{{font-family:{FUENTE_TITULO};font-size:4rem;font-weight:800;line-height:1;color:var(--crema-suave);}}',
    '[data-testid="stButton"] button{width:100%;}',
    f'.selector-heroe-nombre{{color:var(--crema);font-family:{FUENTE_HEROE};font-size:1.08rem;font-weight:600;line-height:1.1;}}',
    '.selector-heroe-wr{color:var(--crema-suave);font-size:.86rem;line-height:1.2;}',
    '[class*="st-key-hero-build-panel-"] [data-testid="stMetricValue"]{font-size:1.7rem;white-space:normal;overflow:visible;text-overflow:clip;}',
    '.hero-spotlight-visual{position:relative;isolation:isolate;min-height:20rem;height:100%;overflow:hidden;display:flex;align-items:flex-end;justify-content:center;padding:.5rem;border-radius:8px;background:radial-gradient(ellipse at 50% 72%,color-mix(in srgb,var(--hero-accent) 40%,transparent),transparent 68%),linear-gradient(155deg,color-mix(in srgb,var(--hero-accent) 22%,#222021),#222021 88%);animation:hero-art-in .65s cubic-bezier(.2,.8,.2,1) both;}',
    '.hero-spotlight-visual::before{content:"";position:absolute;z-index:0;left:8%;right:8%;bottom:4%;height:72%;border-radius:50%;background:radial-gradient(ellipse at 50% 70%,color-mix(in srgb,var(--hero-accent) 34%,transparent),transparent 72%);filter:blur(20px);animation:hero-aura 5s ease-in-out infinite alternate;pointer-events:none;}',
    '.hero-spotlight-visual::after{content:"";position:absolute;z-index:0;left:20%;right:20%;bottom:.75rem;height:1.2rem;border-radius:50%;background:radial-gradient(ellipse,rgba(0,0,0,.62),transparent 72%);filter:blur(7px);pointer-events:none;}',
    '.hero-spotlight-visual img{position:relative;z-index:1;display:block;width:auto;height:100%;max-width:100%;max-height:24rem;object-fit:contain;object-position:center bottom;filter:drop-shadow(0 .8rem 1rem rgba(0,0,0,.65));transform-origin:bottom center;transition:transform .4s cubic-bezier(.2,.8,.2,1),filter .4s ease;}',
    '.hero-spotlight-visual:hover img{transform:scale(1.035);filter:drop-shadow(0 1rem 1.2rem rgba(0,0,0,.72));}',
    '.hero-spotlight-visual.killstreak::before{content:"";position:absolute;z-index:0;left:8%;right:8%;bottom:-12%;height:50%;border-radius:50%;background:radial-gradient(ellipse at 30% 90%,rgba(50,145,255,.82),transparent 55%),radial-gradient(ellipse at 70% 85%,rgba(72,92,255,.7),transparent 58%);filter:blur(16px);animation:blue-flame-pulse 2.8s ease-in-out infinite alternate;}',
    '.hero-spotlight-placeholder{position:relative;z-index:1;align-self:center;font-size:6rem;color:var(--crema-suave);}',
    '.hero-spotlight-heading{margin:.5rem 0 1rem;animation:hero-copy-in .5s ease-out .08s both;}',
    '.hero-spotlight-heading>span:first-child{color:var(--salvia);font-size:.85rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;}',
    f'.hero-spotlight-heading h2{{margin:.25rem 0 .65rem;font-family:{FUENTE_TITULO};font-size:clamp(2.6rem,4vw,4.2rem);font-weight:800;line-height:.95;color:var(--crema);}}',
    '.hero-spotlight-wordmark{display:block;width:fit-content;max-width:100%;max-height:6.5rem;object-fit:contain;object-position:left center;filter:drop-shadow(0 .3rem .6rem rgba(0,0,0,.4));animation:hero-type-breathe 4s ease-in-out infinite;transform-origin:left center;}',
    'img.hero-spotlight-wordmark{width:auto;height:clamp(4rem,6vw,5.5rem);}',
    f'.hero-spotlight-wordmark-text{{font-family:{FUENTE_HEROE};font-size:clamp(3.8rem,7vw,6.6rem);font-weight:800;letter-spacing:.035em;text-transform:uppercase;line-height:.9;color:var(--crema);}}',
    '.hero-spotlight-type-shadow .hero-spotlight-wordmark{animation:hero-type-shadow 3.8s ease-in-out infinite;}',
    '.hero-spotlight-type-ice .hero-spotlight-wordmark{animation:hero-type-ice 3.6s ease-in-out infinite;}',
    '.hero-spotlight-type-electric .hero-spotlight-wordmark{animation:hero-type-electric 2.7s ease-in-out infinite;}',
    '.hero-spotlight-type-fire .hero-spotlight-wordmark,.hero-spotlight-type-sun .hero-spotlight-wordmark,.hero-spotlight-type-light .hero-spotlight-wordmark{animation:hero-type-fire 3s ease-in-out infinite;}',
    '.hero-spotlight-type-nature .hero-spotlight-wordmark{animation:hero-type-nature 4.2s ease-in-out infinite;}',
    '.hero-spotlight-type-arcane .hero-spotlight-wordmark,.hero-spotlight-type-soul .hero-spotlight-wordmark,.hero-spotlight-type-star .hero-spotlight-wordmark,.hero-spotlight-type-dream .hero-spotlight-wordmark,.hero-spotlight-type-omen .hero-spotlight-wordmark,.hero-spotlight-type-psychic .hero-spotlight-wordmark,.hero-spotlight-type-portal .hero-spotlight-wordmark{animation:hero-type-arcane 3.5s ease-in-out infinite;}',
    '.hero-spotlight-type-time .hero-spotlight-wordmark{animation:hero-type-time 3.2s steps(2,end) infinite;}',
    '.hero-spotlight-type-tide .hero-spotlight-wordmark,.hero-spotlight-type-slime .hero-spotlight-wordmark{animation:hero-type-tide 4.5s ease-in-out infinite;}',
    '.hero-spotlight-type-steel .hero-spotlight-wordmark,.hero-spotlight-type-tech .hero-spotlight-wordmark,.hero-spotlight-type-shield .hero-spotlight-wordmark,.hero-spotlight-type-impact .hero-spotlight-wordmark,.hero-spotlight-type-earth .hero-spotlight-wordmark{animation:hero-type-steel 3.4s ease-in-out infinite;}',
    '.hero-spotlight-type-venom .hero-spotlight-wordmark{animation:hero-type-venom 3.9s ease-in-out infinite;}',
    '.hero-spotlight-type-blood .hero-spotlight-wordmark{animation:hero-type-blood 3.6s ease-in-out infinite;}',
    '.hero-spotlight-type-wind .hero-spotlight-wordmark,.hero-spotlight-type-western .hero-spotlight-wordmark,.hero-spotlight-type-trickster .hero-spotlight-wordmark{animation:hero-type-wind 3.5s ease-in-out infinite;}',
    '.hero-spotlight-type-sound .hero-spotlight-wordmark{animation:hero-type-sound 3.2s ease-in-out infinite;}',
    '.hero-spotlight-type-blade .hero-spotlight-wordmark,.hero-spotlight-type-moon .hero-spotlight-wordmark,.hero-spotlight-type-sand .hero-spotlight-wordmark{animation:hero-type-blade 3.8s ease-in-out infinite;}',
    '@keyframes hero-type-breathe{0%,100%{filter:drop-shadow(0 .25rem .4rem rgba(0,0,0,.4));}50%{filter:drop-shadow(0 0 .9rem color-mix(in srgb,var(--salvia) 52%,transparent));}}',
    '@keyframes hero-type-shadow{0%,100%{filter:drop-shadow(0 0 .35rem rgba(10,8,18,.95)) drop-shadow(0 .25rem .35rem rgba(0,0,0,.7));transform:translateX(0);}48%{filter:drop-shadow(0 0 1.15rem rgba(8,5,20,.96)) drop-shadow(.3rem 0 .45rem rgba(95,64,139,.55));transform:translateX(1px);}54%{transform:translateX(-1px);}}',
    '@keyframes hero-type-ice{0%,100%{filter:drop-shadow(0 0 .45rem rgba(83,177,255,.55)) brightness(1);}50%{filter:drop-shadow(0 0 .95rem rgba(167,237,255,.95)) drop-shadow(0 0 1.7rem rgba(64,147,255,.42)) brightness(1.16);}}',
    '@keyframes hero-type-electric{0%,100%{filter:drop-shadow(0 0 .4rem rgba(115,210,255,.65));}45%{filter:drop-shadow(0 0 1.1rem rgba(146,229,255,.95)) brightness(1.14);}50%{filter:drop-shadow(.15rem 0 .45rem rgba(255,244,154,.9));}56%{filter:drop-shadow(-.12rem 0 .55rem rgba(106,161,255,.85));}}',
    '@keyframes hero-type-fire{0%,100%{filter:drop-shadow(0 0 .4rem rgba(255,135,54,.58));}55%{filter:drop-shadow(0 0 1rem rgba(255,177,71,.94)) drop-shadow(0 .2rem .8rem rgba(235,65,31,.45)) brightness(1.12);}}',
    '@keyframes hero-type-nature{0%,100%{filter:drop-shadow(0 0 .35rem rgba(93,201,125,.52));transform:translateY(0);}50%{filter:drop-shadow(0 0 1rem rgba(151,237,168,.8));transform:translateY(-2px);}}',
    '@keyframes hero-type-arcane{0%,100%{filter:drop-shadow(0 0 .4rem rgba(138,109,255,.52));}50%{filter:drop-shadow(0 0 1.2rem rgba(194,157,255,.9)) drop-shadow(0 0 1.8rem rgba(82,64,213,.38)) brightness(1.1);}}',
    '@keyframes hero-type-time{0%,100%{filter:drop-shadow(0 0 .35rem rgba(94,147,255,.68));transform:translateX(0);}50%{filter:drop-shadow(.12rem 0 .85rem rgba(163,202,255,.9)) drop-shadow(-.12rem 0 .6rem rgba(125,94,255,.7));transform:translateX(1px);}}',
    '@keyframes hero-type-tide{0%,100%{filter:drop-shadow(0 0 .4rem rgba(54,190,197,.55));transform:translateY(0);}50%{filter:drop-shadow(0 0 1.15rem rgba(129,237,223,.88));transform:translateY(-1px);}}',
    '@keyframes hero-type-steel{0%,100%{filter:drop-shadow(0 0 .35rem rgba(174,199,214,.55));}50%{filter:drop-shadow(0 0 1rem rgba(228,240,246,.9)) drop-shadow(0 .25rem .5rem rgba(76,120,143,.55)) brightness(1.13);}}',
    '@keyframes hero-type-venom{0%,100%{filter:drop-shadow(0 0 .35rem rgba(123,202,81,.55));}50%{filter:drop-shadow(0 0 1.05rem rgba(190,239,99,.9)) drop-shadow(0 0 .5rem rgba(164,55,104,.45));}}',
    '@keyframes hero-type-blood{0%,100%{filter:drop-shadow(0 0 .4rem rgba(157,45,58,.65));}50%{filter:drop-shadow(0 0 1.15rem rgba(243,104,108,.88)) drop-shadow(0 .2rem .45rem rgba(89,13,35,.6));}}',
    '@keyframes hero-type-wind{0%,100%{filter:drop-shadow(0 0 .4rem rgba(112,196,234,.5));transform:translateX(0);}50%{filter:drop-shadow(.2rem 0 .85rem rgba(183,225,255,.82));transform:translateX(2px);}}',
    '@keyframes hero-type-sound{0%,100%{filter:drop-shadow(0 0 .4rem rgba(237,196,106,.55));}50%{filter:drop-shadow(0 0 1rem rgba(255,229,155,.9)) drop-shadow(0 0 1.6rem rgba(199,109,190,.4));}}',
    '@keyframes hero-type-blade{0%,100%{filter:drop-shadow(0 0 .4rem rgba(178,168,255,.58));transform:translateX(0);}50%{filter:drop-shadow(0 0 1rem rgba(222,221,255,.92));transform:translateX(1px);}}',
    '.hero-spotlight-heading p{margin:0;color:var(--crema-suave);font-size:1rem;font-variant-numeric:tabular-nums;}',
    '.hero-avg-kda{margin:.2rem 0 .75rem;color:var(--crema-suave);font-size:.9rem;font-variant-numeric:tabular-nums;}',
    '@keyframes hero-art-in{from{opacity:0;transform:translateY(14px) scale(.96);filter:blur(5px)}to{opacity:1;transform:translateY(0) scale(1);filter:blur(0)}}',
    '@keyframes hero-aura{from{transform:translateY(3px) scale(.93);opacity:.5}to{transform:translateY(-5px) scale(1.05);opacity:.9}}',
    '@keyframes hero-copy-in{from{opacity:0;transform:translateX(14px)}to{opacity:1;transform:translateX(0)}}',
    '[class*="st-key-hero-build-panel-"] .objetos-comunes{grid-template-columns:repeat(2,minmax(0,1fr));gap:.65rem;margin:.6rem 0;}',
    '[class*="st-key-hero-build-panel-"] .objeto-comun{display:grid;grid-template-columns:2.6rem minmax(0,1fr);grid-template-areas:"icon name" "icon frequency";align-items:center;justify-items:stretch;text-align:left;gap:.15rem .5rem;padding:.65rem;}',
    '[class*="st-key-hero-build-panel-"] .objeto-comun img,[class*="st-key-hero-build-panel-"] .objeto-sin-imagen{grid-area:icon;width:2.5rem;height:2.5rem;}',
    '[class*="st-key-hero-build-panel-"] .objeto-nombre{grid-area:name;font-size:.9rem;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;}',
    '[class*="st-key-hero-build-panel-"] .objeto-frecuencia{grid-area:frequency;font-size:.76rem;}',
    '.objetos-comunes{display:grid;grid-template-columns:repeat(auto-fill,minmax(90px,1fr));gap:.75rem;margin:.8rem 0 1.25rem;}',
    '.objeto-comun{min-width:0;padding:.8rem .55rem;background:var(--superficie);border:1px solid var(--linea);border-radius:7px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:.5rem;transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease;}',
    '.objeto-comun:hover{transform:translateY(-3px);border-color:var(--salvia);box-shadow:0 .6rem 1.2rem rgba(0,0,0,.2);}',
    '.objeto-comun img,.objeto-sin-imagen{width:2.8rem;height:2.8rem;object-fit:contain;border-radius:4px;background:var(--fondo);}',
    f'.objeto-sin-imagen{{display:grid;place-items:center;font-family:{FUENTE_TITULO};font-size:1.8rem;color:var(--crema-suave);}}',
    f'.objeto-nombre{{font-family:{FUENTE_HEROE};font-size:.95rem;font-weight:600;line-height:1.15;color:var(--crema);overflow-wrap:anywhere;}}',
    '.objeto-frecuencia{font-size:.82rem;color:var(--crema-suave);font-variant-numeric:tabular-nums;}',
    '.partida-cabecera{display:flex;align-items:center;gap:1rem;margin-bottom:.75rem;padding:.85rem 3.5rem .85rem .95rem;background:linear-gradient(105deg,rgba(114,148,127,.18),rgba(34,32,33,.12) 58%,transparent);border-bottom:1px solid rgba(239,222,191,.16);}',
    '.partida-cabecera-heroe{display:block;width:5rem;height:5rem;flex:0 0 5rem;object-fit:cover;object-position:center 25%;border:1px solid rgba(239,222,191,.28);border-radius:8px;background:radial-gradient(ellipse at 50% 35%,rgba(114,148,127,.34),var(--fondo));box-shadow:0 .45rem 1rem rgba(0,0,0,.3);transition:transform .24s ease,box-shadow .24s ease;}',
    '.partida-cabecera-heroe:hover{transform:translateY(-2px) scale(1.035);box-shadow:0 .6rem 1rem rgba(0,0,0,.36);}',
    f'.partida-cabecera-heroe-fallback{{display:grid;place-items:center;color:var(--crema);font-family:{FUENTE_TITULO};font-size:1.75rem;font-weight:700;}}',
    f'.partida-resultado{{min-width:5rem;padding:.5rem .7rem;border:1px solid transparent;border-radius:6px;text-align:center;font-family:{FUENTE_TITULO};font-size:1.05rem;font-weight:800;letter-spacing:.04em;}}',
    '.partida-resultado.victoria{background:#176c3d;border-color:#8ae3a3;color:#edfff1;box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 .3rem .85rem rgba(0,0,0,.32);}',
    '.partida-resultado.derrota{background:#a32f3b;border-color:#ffaaa3;color:#fff0f0;box-shadow:inset 0 1px 0 rgba(255,255,255,.14),0 .3rem .85rem rgba(0,0,0,.32);}',
    '.partida-resultado.desconocido{background:var(--linea);color:var(--crema-suave);}',
    '.partida-cabecera.resultado-victoria{background:linear-gradient(105deg,rgba(35,137,76,.46),rgba(24,92,53,.28) 48%,rgba(34,32,33,.08));border-bottom-color:rgba(138,227,163,.58);border-left:4px solid #70bd89;}',
    '.partida-cabecera.resultado-derrota{background:linear-gradient(105deg,rgba(169,45,57,.5),rgba(126,37,48,.3) 48%,rgba(34,32,33,.08));border-bottom-color:rgba(255,143,133,.55);border-left:4px solid #e47a75;}',
    '.partida-detalle{min-width:0;flex:1;}',
    f'.partida-detalle h3{{display:flex;align-items:center;min-height:2.6rem;margin:0;color:var(--crema);font-family:{FUENTE_TITULO};font-size:1.4rem;line-height:1.1;}}',
    '.partida-cabecera-wordmark{display:block;width:auto;height:clamp(2.1rem,3.6vw,3rem);max-width:min(100%,16rem);object-fit:contain;object-position:left center;filter:drop-shadow(0 .15rem .35rem rgba(0,0,0,.4));}',
    '.partida-meta{margin:.25rem 0 0;color:var(--crema-suave);font-size:.9rem;}',
    '.partida-puesto{padding:.35rem .65rem;border:1px solid var(--salvia);border-radius:999px;color:var(--crema);font-size:.82rem;white-space:nowrap;}',
    '[class*="st-key-match-summary-"]{position:relative;}',
    '[class*="st-key-match-toggle-position-"]{position:absolute!important;inset:0;z-index:5;width:auto;}',
    '[class*="st-key-match-toggle-position-"]>[data-testid="stElementContainer"]{position:absolute!important;inset:0;width:100%;height:100%;}',
    '[class*="st-key-match-toggle-position-"] [data-testid="stButton"],[class*="st-key-match-toggle-position-"] [data-testid="stButton"]>div{position:absolute;inset:0;width:100%!important;height:100%!important;}',
    '[class*="st-key-match-toggle-position-"] [data-testid="stButton"] button{position:relative;width:100%!important;height:100%!important;min-height:0;padding:0!important;border:0!important;border-radius:8px;background:transparent!important;color:transparent!important;font-size:0!important;box-shadow:none!important;cursor:pointer;}',
    '[class*="st-key-match-toggle-position-"] [data-testid="stButton"] button p{margin:0!important;color:transparent!important;font-size:0!important;}',
    '[class*="st-key-match-toggle-position-"] [data-testid="stButton"] button::after{content:"+";position:absolute;top:50%;right:.85rem;display:grid;place-items:center;width:2.15rem;height:2.15rem;transform:translateY(-50%);border:1px solid rgba(239,222,191,.4);border-radius:50%;background:rgba(34,32,33,.72);color:var(--crema);font-size:1.35rem;font-weight:600;line-height:1;transition:background .18s ease,transform .18s ease;}',
    '[class*="st-key-match-toggle-position-"] [data-testid="stButton"] button:hover::after{background:rgba(114,148,127,.5);transform:translateY(-50%) scale(1.06);}',
    '[class*="st-key-match-card-open-"] [class*="st-key-match-toggle-position-"] [data-testid="stButton"] button::after{content:"−";}',
    '[class*="st-key-match-toggle-position-"] [data-testid="stButton"] button:focus-visible{outline:2px solid var(--salvia);outline-offset:-3px;}',
    '[class*="st-key-match-card-open-"] [data-testid="stVerticalBlockBorderWrapper"]{border-color:rgba(156,227,176,.38)!important;background:linear-gradient(135deg,rgba(47,68,66,.28),rgba(34,32,33,.94));}',
    '.partida-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:.75rem;margin:1rem 0;}',
    '.partida-stat{min-width:0;padding:.45rem .6rem;background:rgba(34,32,33,.38);border-radius:4px;}',
    '.partida-stat-label{display:block;color:var(--crema-suave);font-size:.76rem;line-height:1.2;}',
    f'.partida-stat-value{{display:block;margin-top:.18rem;color:var(--crema);font-family:{FUENTE_TITULO};font-size:1.05rem;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}}',
    '.partida-insights{display:flex;flex-wrap:wrap;gap:.4rem;margin:.65rem 0;}',
    '.partida-insight{padding:.3rem .55rem;border-radius:999px;background:rgba(114,148,127,.17);color:var(--crema);font-size:.82rem;}',
    '.partida-equipos{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;margin-top:.7rem;}',
    '[class*="st-key-match-roster-"]{position:relative;isolation:isolate;padding:.65rem;background:linear-gradient(105deg,rgba(222,159,74,.17) 0%,rgba(222,159,74,.1) 40%,rgba(132,133,164,.08) 50%,rgba(82,142,218,.1) 60%,rgba(82,142,218,.17) 100%);border:1px solid rgba(239,222,191,.13);border-radius:8px;}',
    '.partida-equipo{min-width:0;}',
    f'.partida-equipo h4{{display:flex;align-items:center;justify-content:space-between;gap:.45rem;min-height:3rem;margin:.2rem 0 .55rem;padding:0 .2rem .4rem;color:var(--crema);font-family:{FUENTE_TITULO};border-bottom:1px solid rgba(239,222,191,.18);}}',
    '.partida-equipo-hidden-king h4{border-bottom-color:rgba(222,159,74,.5);}',
    '.partida-equipo-archmother h4{border-bottom-color:rgba(82,142,218,.55);}',
    '.partida-equipo-wordmark{display:block;width:auto;height:clamp(2rem,2.7vw,2.7rem);max-width:75%;object-fit:contain;object-position:left center;filter:drop-shadow(0 .15rem .35rem rgba(0,0,0,.4));}',
    '.partida-jugador{display:grid;grid-template-columns:2.5rem minmax(0,1.2fr) minmax(0,.9fr) minmax(7rem,1fr);grid-template-areas:"rank identidad heroe metricas";gap:.5rem;align-items:center;padding:.7rem .6rem;border-bottom:1px solid rgba(239,222,191,.16);color:var(--crema-suave);font-size:.9rem;transition:background-color .18s ease,color .18s ease;}',
    '.partida-jugador:not(.es-jugador):hover{background:rgba(239,222,191,.06);color:var(--crema);}',
    '.partida-jugador.es-jugador{background:rgba(114,148,127,.15);border-radius:4px;color:var(--crema);}',
    '.partida-jugador.es-mvp{background:linear-gradient(90deg,rgba(225,186,98,.18),rgba(114,148,127,.08));border-left:3px solid #e1ba62;}',
    '.partida-jugador.es-svp{background:linear-gradient(90deg,rgba(183,200,211,.15),rgba(114,148,127,.06));border-left:3px solid #b7c8d3;}',
    '.partida-jugador strong{color:var(--crema);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}',
    '.partida-puesto-mini{grid-area:rank;font-variant-numeric:tabular-nums;color:var(--crema);white-space:nowrap;}',
    '.partida-jugador-identidad,.partida-jugador-heroe{min-width:0;display:flex;align-items:center;gap:.35rem;}',
    '.partida-jugador-identidad{grid-area:identidad;}',
    '.partida-jugador-copy{min-width:0;flex:1;display:flex;flex-direction:column;gap:.12rem;}',
    '.partida-jugador-name-row{min-width:0;display:flex;align-items:center;gap:.2rem;}',
    '.partida-jugador-copy strong{min-width:0;flex:1 1 auto;}',
    '.partida-jugador-rank{min-width:0;display:inline-flex;align-items:center;gap:.18rem;color:var(--crema-suave);font-size:.72rem;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}',
    '.partida-jugador-rank img{width:1.5rem;height:1.5rem;flex:0 0 1.5rem;object-fit:contain;}',
    '.partida-jugador.es-mvp .partida-puesto-mini{color:#f1d38b;font-weight:700;}',
    '.partida-jugador.es-svp .partida-puesto-mini{color:#d5e0e7;font-weight:700;}',
    '.partida-jugador-heroe{grid-area:heroe;}',
    '.partida-avatar,.partida-heroe-icon{display:block;width:2.1rem;height:2.1rem;flex:0 0 2.1rem;object-fit:cover;border-radius:4px;background:var(--fondo);}',
    '.partida-avatar{border-radius:50%;border:1px solid var(--linea);}',
    '.partida-avatar-fallback,.partida-heroe-icon-fallback{display:grid;place-items:center;color:var(--crema);font-weight:700;}',
    '.partida-heroe-icon{object-position:center 25%;}',
    '.partida-jugador-metricas{grid-area:metricas;text-align:right;font-size:.84rem;line-height:1.25;overflow-wrap:anywhere;}',
    '.partida-equipo-ganador{display:inline-block;margin-left:.5rem;padding:.17rem .45rem;border-radius:999px;background:rgba(114,148,127,.22);color:#a7d1b3;font-family:inherit;font-size:.7rem;letter-spacing:.04em;text-transform:uppercase;vertical-align:middle;}',
    '@media (max-width:760px){[class*="st-key-match-roster-"]{padding:.35rem;}.partida-equipo h4{min-height:2.5rem;}.partida-equipo-wordmark{height:2.2rem;}}',
    '.jugadores-encontrados{display:grid;grid-template-columns:repeat(auto-fill,minmax(245px,1fr));gap:1rem;}',
    '.jugador-encontrado{min-width:0;display:grid;grid-template-columns:3.2rem minmax(0,1fr) auto;grid-template-areas:"avatar identidad rango" "avatar heroe heroe" "avatar partidas record";gap:.55rem .75rem;align-items:center;padding:1rem;background:var(--superficie);border:1px solid var(--linea);border-left:4px solid var(--salvia);border-radius:7px;transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease;}',
    '.jugador-encontrado:hover{transform:translateY(-2px);border-color:var(--salvia);box-shadow:0 .6rem 1.3rem rgba(0,0,0,.22);}',
    '.jugador-encontrado.rival{border-color:rgba(255,143,133,.48);border-left:6px solid #ff7b73;background:linear-gradient(110deg,rgba(163,47,59,.42),rgba(122,38,47,.28) 52%,var(--superficie));box-shadow:inset 0 0 0 1px rgba(255,143,133,.08);}',
    '.jugador-encontrado.rival:hover{border-color:#ffaaa3;background:linear-gradient(110deg,rgba(178,52,63,.5),rgba(132,41,49,.32) 52%,var(--superficie));box-shadow:0 .6rem 1.3rem rgba(128,28,37,.28);}',
    '.jugador-encontrado.rival .jugador-encontrado-identidad strong{color:#ffd4d0;}',
    '.st-key-players-side-heading-opponents h3{color:#ffaaa3!important;border-bottom:2px solid rgba(228,122,117,.5);padding-bottom:.25rem;}',
    '.jugador-encontrado-avatar{grid-area:avatar;width:3rem;height:3rem;border-radius:50%;object-fit:cover;border:1px solid var(--linea);background:var(--fondo);}',
    '.jugador-encontrado-avatar-fallback{display:grid;place-items:center;color:var(--crema);font-weight:700;font-size:1.2rem;}',
    '.jugador-encontrado-identidad{grid-area:identidad;min-width:0;display:flex;flex-direction:column;}',
    f'.jugador-encontrado-identidad strong{{font-family:{FUENTE_TITULO};font-size:1.05rem;color:var(--crema);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}}',
    '.jugador-encontrado-identidad strong{cursor:pointer;text-decoration:underline;text-decoration-color:rgba(114,148,127,.55);text-underline-offset:.18rem;}',
    '[class*="st-key-match-player-row-"]{position:relative;}',
    '[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"]{position:absolute;inset:0;width:100%;height:100%;z-index:3;opacity:0;}',
    '[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"] [data-testid="stButton"]{display:block;width:100%;height:100%;}',
    '[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"] [data-testid="stButton"]>div,[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"] [data-testid="stButton"] [data-testid="stTooltipIcon"],[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"] [data-testid="stButton"] [data-testid="stTooltipHoverTarget"]{display:block;width:100%;height:100%;}',
    '[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"] [data-testid="stButton"] button{width:100%;height:100%;min-height:0;padding:0;cursor:pointer;}',
    '[class*="st-key-match-player-row-"]:focus-within .partida-jugador-identidad strong{color:var(--salvia);text-decoration:underline;text-underline-offset:.15rem;}',
    '[class*="st-key-player-card-"]{position:relative;}',
    '[class*="st-key-player-card-"] [class*="st-key-player-switch-"]{position:static;}',
    '[class*="st-key-player-card-"] [data-testid="stButton"]{position:absolute;top:1.2rem;left:4.9rem;width:min(16rem,calc(100% - 10rem));z-index:3;}',
    '[class*="st-key-player-card-"] [data-testid="stButton"]>div,[class*="st-key-player-card-"] [data-testid="stButton"] [data-testid="stTooltipIcon"],[class*="st-key-player-card-"] [data-testid="stButton"] [data-testid="stTooltipHoverTarget"]{display:block;width:100%;height:100%;}',
    '[class*="st-key-player-card-"] [data-testid="stButton"] button{width:100%;height:1.5rem;min-height:1.5rem;padding:0;opacity:0;cursor:pointer;}',
    '[class*="st-key-player-card-"]:focus-within .jugador-encontrado-identidad strong{color:var(--salvia);text-decoration-color:var(--salvia);}',
    '.jugador-encontrado-identidad span,.jugador-encontrado-rango span,.jugador-encontrado-metrica span,.jugador-encontrado-heroe span{color:var(--crema-suave);font-size:.76rem;}',
    '.jugador-encontrado-rango{grid-area:rango;text-align:right;}',
    '.jugador-encontrado-rango strong,.jugador-encontrado-metrica strong{display:block;color:var(--crema);font-variant-numeric:tabular-nums;}',
    '.jugador-encontrado-rango-badge{display:inline-flex;align-items:center;justify-content:flex-end;gap:.45rem;margin-top:.15rem;}',
    '.jugador-encontrado-rango-badge img{width:3.5rem;height:3.5rem;object-fit:contain;filter:drop-shadow(0 .3rem .45rem rgba(0,0,0,.42));}',
    '.jugador-encontrado-rango-badge.sin-percentil img{width:4rem;height:4rem;}',
    '.jugador-encontrado-rango-badge-fallback{display:grid;place-items:center;width:3.5rem;height:3.5rem;border:1px solid var(--linea);border-radius:50%;background:var(--fondo);font-family:Valve Pulp,Source Sans 3,sans-serif;font-weight:700;color:var(--crema);}',
    '.jugador-encontrado-rango-badge.sin-percentil .jugador-encontrado-rango-badge-fallback{width:4rem;height:4rem;}',
    '.jugador-encontrado-rango-copy{display:flex;flex-direction:column;align-items:flex-end;max-width:8.5rem;}',
    '.jugador-encontrado-rango-copy strong{font-family:Valve Pulp,Source Sans 3,sans-serif;font-size:1rem;line-height:1.05;}',
    '.jugador-encontrado-rango-copy small{margin-top:.15rem;color:var(--crema-suave);font-size:.78rem;line-height:1.15;}',
    '.jugador-encontrado-heroe{grid-area:heroe;min-width:0;display:flex;align-items:center;gap:.4rem;}',
    '.jugador-encontrado-heroe img{width:1.8rem;height:1.8rem;object-fit:cover;object-position:center 25%;border-radius:3px;background:var(--fondo);}',
    '.jugador-encontrado-heroe strong{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--crema);font-size:.84rem;}',
    '.jugador-encontrado-metrica{min-width:0;}',
    '.jugador-encontrado-partidas{grid-area:partidas;}',
    '.jugador-encontrado-record{grid-area:record;text-align:right;}',
    '@media (max-width:760px){.hero-spotlight-visual{min-height:16rem;}.hero-spotlight-visual:hover img{transform:none;}.partida-cabecera{align-items:center;gap:.5rem;padding:.55rem 3rem .55rem .55rem;}.partida-cabecera-heroe{width:3.25rem;height:3.25rem;flex-basis:3.25rem;}.partida-cabecera .partida-resultado{min-width:3.8rem;padding:.38rem .4rem;font-size:.88rem;}.partida-cabecera .partida-puesto{font-size:.7rem;padding:.3rem .4rem;}.partida-cabecera .partida-detalle h3{min-height:2rem;font-size:1.1rem;}.partida-cabecera-wordmark{height:2rem;max-width:min(100%,11rem);}.partida-cabecera .partida-meta{font-size:.76rem;}.partida-equipos{grid-template-columns:1fr;}.partida-jugador{grid-template-columns:2.3rem minmax(0,1fr) minmax(0,1fr);grid-template-areas:"rank identidad heroe" "rank metricas metricas";gap:.35rem;font-size:.76rem;}.partida-avatar,.partida-heroe-icon{width:1.65rem;height:1.65rem;flex-basis:1.65rem;}.partida-jugador-metricas{text-align:left;}}',
    # Pantallas angostas
    '@media (max-width:760px){.destacado{align-items:flex-start;text-align:left;}.destacado-arte{height:190px;justify-content:flex-start;}.destacado-logotipo{object-position:left center;}.destacado figcaption{justify-content:flex-start;}.destacado-info{align-items:flex-start;}.destacado-rango{justify-content:flex-start;text-align:left;}.destacado-rango span{align-items:flex-start;}}',
    '@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important;}}',
    # Modern visual system — layered surfaces, crisp controls and restrained occult glow
    '.stApp{background:' + FONDO_PAGINA + ';background-attachment:fixed;color:var(--crema);}',
    '[data-testid="stHeader"]{background:rgba(16,19,17,.76)!important;backdrop-filter:blur(18px);border-bottom:1px solid rgba(145,179,154,.14);}',
    '[data-testid="stMainBlockContainer"]{max-width:1480px;padding-top:1.25rem;padding-bottom:5.5rem;}',
    '[data-testid="stMain"]::after{content:"";position:absolute;z-index:-1;inset:0;pointer-events:none;background-image:linear-gradient(rgba(145,179,154,.022) 1px,transparent 1px),linear-gradient(90deg,rgba(145,179,154,.022) 1px,transparent 1px);background-size:48px 48px;mask-image:linear-gradient(to bottom,#000,transparent 72%);}',
    'h1,h2,h3{letter-spacing:.015em;}',
    '[data-testid="stMetric"]{background:linear-gradient(145deg,rgba(26,36,32,.94),rgba(16,19,17,.88));border:1px solid rgba(145,179,154,.2)!important;border-left:3px solid rgba(145,179,154,.72)!important;border-radius:14px;padding:1rem 1.15rem;box-shadow:0 .7rem 1.8rem rgba(0,0,0,.22),inset 0 1px 0 rgba(241,229,203,.04);}',
    '[data-testid="stMetricLabel"] p{font-size:.78rem;text-transform:uppercase;letter-spacing:.08em;}',
    '[data-testid="stMetricValue"]{font-size:clamp(2.1rem,3vw,2.65rem);line-height:.95;}',
    '[data-testid="stVerticalBlockBorderWrapper"]{background:linear-gradient(145deg,rgba(26,36,32,.94),rgba(16,19,17,.94));border:1px solid rgba(145,179,154,.22)!important;border-radius:14px;box-shadow:0 .85rem 2.2rem rgba(0,0,0,.22),inset 0 1px 0 rgba(241,229,203,.035);}',
    '[data-testid="stTabs"] [role="tablist"]{gap:.32rem;padding:.38rem;background:rgba(16,19,17,.72);border:1px solid rgba(145,179,154,.18);border-radius:16px;box-shadow:0 .75rem 2.1rem rgba(0,0,0,.24);backdrop-filter:blur(14px);}',
    '[data-testid="stTabs"] [role="tab"]{min-height:3.15rem;min-width:6.8rem;padding:.72rem 1.15rem!important;border:1px solid transparent;border-radius:12px;color:var(--crema-suave);font-size:.95rem;letter-spacing:.035em;transition:all .2s ease;}',
    '[data-testid="stTabs"] [role="tab"] p{font-size:1.05rem!important;}',
    '[data-testid="stTabs"] [role="tab"]:hover{background:rgba(145,179,154,.09);border-color:rgba(145,179,154,.18);transform:none;}',
    '[data-testid="stTabs"] [role="tab"][aria-selected="true"]{background:linear-gradient(135deg,rgba(145,179,154,.26),rgba(145,179,154,.12));border-color:rgba(145,179,154,.42);color:var(--crema);box-shadow:inset 0 1px 0 rgba(241,229,203,.09),0 .28rem .8rem rgba(0,0,0,.18);}',
    '[data-baseweb="input"],[data-baseweb="select"]>div{background-color:#101311!important;border-color:rgba(145,179,154,.32)!important;border-radius:10px!important;}',
    '[data-baseweb="input"]:hover,[data-baseweb="select"]>div:hover{border-color:rgba(145,179,154,.55)!important;}',
    '[data-testid="stBaseButton-primary"],button[kind="primary"]{background:linear-gradient(135deg,#a3c2a9,#91b39a)!important;color:#101311!important;border:1px solid rgba(241,229,203,.18)!important;border-radius:10px!important;box-shadow:0 .45rem 1.15rem rgba(145,179,154,.18);font-weight:700;}',
    '[data-testid="stBaseButton-primary"]:hover,button[kind="primary"]:hover{background:linear-gradient(135deg,#b1d0b6,#9bbb9f)!important;transform:translateY(-1px);box-shadow:0 .65rem 1.45rem rgba(145,179,154,.24);}',
    '[data-testid="stBaseButton-secondary"],button[kind="secondary"]{border-radius:10px!important;border-color:rgba(145,179,154,.28)!important;background:rgba(16,19,17,.52)!important;}',
    '.st-key-player-browser [data-testid="stVerticalBlockBorderWrapper"]{background:radial-gradient(ellipse at 15% 0%,rgba(145,179,154,.19),transparent 58%),linear-gradient(145deg,rgba(26,36,32,.96),rgba(16,19,17,.96));border-color:rgba(145,179,154,.28)!important;border-radius:18px;box-shadow:0 1.1rem 3rem rgba(0,0,0,.28),inset 0 1px 0 rgba(241,229,203,.06);}',
    '.player-browser-heading{margin:.15rem 0 1.05rem;padding-bottom:.9rem;border-bottom:1px solid rgba(145,179,154,.16);}',
    '.player-browser-heading strong{font-size:1.7rem;letter-spacing:.025em;}',
    '.perfil-jugador{padding:.85rem 1rem;background:rgba(16,19,17,.68);border:1px solid rgba(145,179,154,.22);border-radius:14px;box-shadow:0 .55rem 1.6rem rgba(0,0,0,.22);backdrop-filter:blur(12px);}',
    '.perfil-avatar,.perfil-avatar-placeholder{border-color:#91b39a;box-shadow:0 0 1.1rem rgba(145,179,154,.28);}',
    '.destacado-arte{height:280px;border-bottom:1px solid rgba(145,179,154,.42);}',
    '.destacado-arte::before{background:#91b39a;filter:blur(42px);opacity:.24;}',
    '.destacado-arte img{filter:drop-shadow(0 .9rem 1.2rem rgba(0,0,0,.72)) drop-shadow(0 0 .85rem rgba(145,179,154,.22));}',
    '.hero-spotlight-visual{border:1px solid rgba(145,179,154,.22);border-radius:16px;box-shadow:0 .9rem 2.3rem rgba(0,0,0,.26);}',
    '.selector-heroe-arte{border:1px solid rgba(145,179,154,.16);border-radius:12px;background:linear-gradient(145deg,rgba(26,36,32,.7),rgba(16,19,17,.72));}',
    '.selector-heroe-arte.seleccionado{outline:2px solid #91b39a;outline-offset:2px;box-shadow:0 0 1.2rem rgba(145,179,154,.38);}',
    '[class*="st-key-match-card-"] [data-testid="stVerticalBlockBorderWrapper"]{border-radius:16px!important;overflow:hidden;}',
    '.partida-cabecera{margin-bottom:0;padding:.95rem 3.8rem .95rem 1.05rem;border-bottom:1px solid rgba(145,179,154,.16);}',
    '.partida-cabecera.resultado-victoria{background:linear-gradient(105deg,rgba(35,137,76,.42),rgba(16,19,17,.08));border-left:3px solid #70bd89;}',
    '.partida-cabecera.resultado-derrota{background:linear-gradient(105deg,rgba(169,45,57,.42),rgba(16,19,17,.08));border-left:3px solid #e47a75;}',
    '.partida-stats{gap:.65rem;}',
    '.partida-stat{background:rgba(16,19,17,.58);border:1px solid rgba(145,179,154,.13);border-radius:10px;}',
    '.jugador-encontrado{padding:1.05rem;background:linear-gradient(145deg,rgba(26,36,32,.95),rgba(16,19,17,.92));border:1px solid rgba(145,179,154,.18);border-left:3px solid #91b39a;border-radius:14px;box-shadow:0 .65rem 1.7rem rgba(0,0,0,.18);}',
    '.jugador-encontrado.rival{border-left:3px solid #ff7b73;border-color:rgba(255,143,133,.42);}',
    '@media (max-width:760px){[data-testid="stMainBlockContainer"]{padding-top:.8rem;padding-bottom:3.5rem;}[data-testid="stTabs"] [role="tablist"]{overflow-x:auto;}[data-testid="stTabs"] [role="tab"]{min-width:6.25rem;padding:.65rem .85rem!important;}[data-testid="stMetric"]{padding:.85rem .95rem;}[data-testid="stMetricValue"]{font-size:1.85rem;}.destacado-arte{height:210px;}}',
    # Rank tab — diseño profesional, halo animado y fila de progresion
    '.rank-halo{position:absolute;inset:-1.5rem;border-radius:50%;filter:blur(2rem);opacity:.35;animation:rankHaloPulse 4s ease-in-out infinite;pointer-events:none;z-index:0;}',
    '@keyframes rankHaloPulse{0%,100%{transform:scale(.95);opacity:.35;}50%{transform:scale(1.15);opacity:.55;}}',
    '.rank-contenedor{position:relative;display:flex;flex-direction:column;align-items:center;gap:1rem;padding:2rem 1.5rem;background:linear-gradient(145deg,rgba(26,36,32,.78),rgba(16,19,17,.78));border:1px solid rgba(145,179,154,.18);border-radius:20px;box-shadow:0 1rem 2.5rem rgba(0,0,0,.3),inset 0 1px 0 rgba(241,229,203,.04);z-index:1;animation:rankFadeIn .6s ease both;}',
    '@keyframes rankFadeIn{from{opacity:0;transform:translateY(1rem);}to{opacity:1;transform:translateY(0);}}',
    '.rank-imagen-grande{width:26rem;height:26rem;object-fit:contain;filter:drop-shadow(0 .5rem 1rem rgba(0,0,0,.5));z-index:2;transition:transform .3s ease,filter .3s ease;}',
    '.rank-imagen-grande:hover{transform:scale(1.03);filter:drop-shadow(0 .8rem 1.5rem var(--rank-halo-color,rgba(145,179,154,.4)));}',
    '.rank-imagen-fallback{width:26rem;height:26rem;display:grid;place-items:center;border:1px solid var(--linea);border-radius:50%;background:var(--fondo);color:var(--crema);font-family:Valve Pulp,Source Sans 3,sans-serif;font-weight:800;font-size:6rem;z-index:2;}',
    '.rank-nombre-grande{font-family:Valve Pulp,Source Sans 3,sans-serif;font-size:clamp(3rem,5vw,5rem);line-height:1.05;color:var(--crema);text-shadow:0 .2rem .4rem rgba(0,0,0,.5);z-index:2;letter-spacing:.02em;}',
    '.rank-percentil{color:var(--crema-suave);font-size:1.15rem;text-shadow:0 .1rem .2rem rgba(0,0,0,.3);z-index:2;}',
    '.rank-fila-progresion{display:flex;align-items:center;gap:.9rem;width:100%;max-width:46rem;padding:0 1rem;z-index:2;}',
    '.rank-progresion-paso{display:flex;flex-direction:column;align-items:center;gap:.45rem;flex:1;position:relative;}',
    '.rank-progresion-paso.activo{background:rgba(239,222,191,.08);border-radius:8px;}',
    '.rank-progresion-badge{width:5.5rem;height:5.5rem;border-radius:50%;object-fit:contain;filter:drop-shadow(0 .4rem .7rem rgba(0,0,0,.45));border:2px solid rgba(239,222,191,.18);background:var(--fondo);transition:transform .25s ease,border-color .25s ease;}',
    '.rank-progresion-badge:hover{transform:translateY(-4px) scale(1.05);border-color:var(--rank-halo-color,rgba(145,179,154,.5));}',
    '.rank-progresion-badge.activo{border-color:var(--rank-halo-color,rgba(145,179,154,.7));box-shadow:0 0 1rem var(--rank-halo-color,rgba(145,179,154,.35));}',
    '.rank-progresion-badge-fallback{width:5.5rem;height:5.5rem;border-radius:50%;border:2px solid rgba(239,222,191,.18);background:var(--fondo);display:grid;place-items:center;color:var(--crema);font-family:Valve Pulp,Source Sans 3,sans-serif;font-weight:800;font-size:2rem;transition:transform .25s ease,border-color .25s ease;}',
    '.rank-progresion-badge-fallback:hover{transform:translateY(-4px) scale(1.05);border-color:var(--rank-halo-color,rgba(145,179,154,.5));}',
    '.rank-progresion-badge-fallback.activo{border-color:var(--rank-halo-color,rgba(145,179,154,.7));box-shadow:0 0 1rem var(--rank-halo-color,rgba(145,179,154,.35));}',
    '.rank-progresion-texto{color:var(--crema-suave);font-size:.78rem;text-align:center;line-height:1.2;white-space:normal;}',
    '.rank-progresion-texto.activo{color:var(--crema);font-weight:700;}',
    '.rank-info{color:var(--crema-suave);font-size:.9rem;margin-top:.5rem;text-shadow:0 .1rem .2rem rgba(0,0,0,.3);z-index:2;}',
    '.rank-vacio{display:flex;flex-direction:column;align-items:center;justify-content:center;padding:4rem 2rem;background:rgba(16,19,17,.6);border:1px dashed rgba(145,179,154,.25);border-radius:20px;color:var(--crema-suave);text-align:center;animation:rankFadeIn .6s ease both;}',
    '.rank-vacio strong{color:var(--crema);font-size:1.4rem;margin-bottom:.5rem;}',
    '.rank-vacio span{font-size:1rem;line-height:1.5;}',
    '@media (max-width:760px){.rank-contenedor{padding:1.5rem 1rem;}.rank-imagen-grande,.rank-imagen-fallback{width:18rem;height:18rem;}.rank-nombre-grande{font-size:2.6rem;}.rank-fila-progresion{gap:.5rem;padding:0 .5rem;}.rank-progresion-badge,.rank-progresion-badge-fallback{width:4rem;height:4rem;font-size:1.5rem;}}',
]
CSS = _IMPORTACION + _VARIABLES + "".join(_REGLAS) + _FONDO_PORTADA


# ---------------------------------------------------------------- héroes (datos)
def slug(nombre: str) -> str:
    """'Lady Geist' -> 'lady-geist'. Es el nombre de archivo de cada render."""
    base = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")


_TIPOGRAFIA_POR_HEROE = {
    "abrams": "impact",
    "apollo": "sun",
    "baba": "arcane",
    "bebop": "steel",
    "billy": "impact",
    "boho": "nature",
    "cadence": "sound",
    "calico": "shadow",
    "celeste": "star",
    "deadman-danny": "western",
    "doorman": "portal",
    "drifter": "shadow",
    "druid": "nature",
    "dynamo": "electric",
    "fathom": "tide",
    "fortuna": "arcane",
    "graf": "venom",
    "grey-talon": "wind",
    "graves": "shadow",
    "gunslinger": "western",
    "haze": "shadow",
    "holliday": "western",
    "infernus": "fire",
    "ivy": "nature",
    "kali": "blade",
    "kelvin": "ice",
    "lady-geist": "soul",
    "lash": "wind",
    "mcginnis": "tech",
    "mina": "blood",
    "mirage": "sand",
    "mo-krill": "sand",
    "nurse-harrow": "blood",
    "opera": "sound",
    "paige": "arcane",
    "paradox": "time",
    "pocket": "arcane",
    "rat-king": "venom",
    "raven": "omen",
    "rem": "dream",
    "rutger": "earth",
    "seven": "electric",
    "shield-guy": "shield",
    "shiv": "blood",
    "silver": "moon",
    "sinclair": "arcane",
    "skyrunner": "wind",
    "solomon": "sun",
    "swan": "tide",
    "the-boss": "impact",
    "the-doorman": "portal",
    "thumper": "impact",
    "trapper": "venom",
    "vandal": "western",
    "venator": "light",
    "victor": "psychic",
    "violet": "shadow",
    "viscous": "slime",
    "vindicta": "wind",
    "vyper": "venom",
    "warden": "arcane",
    "wraith": "trickster",
    "wrecker": "steel",
    "yamato": "blade",
}


def _hero_typography_effect(nombre: str) -> str:
    return _TIPOGRAFIA_POR_HEROE.get(slug(nombre), "arcane")


def _num(valor):
    """Número, o None si el valor falta o es NaN."""
    if valor is None:
        return None
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(numero) else numero


@cache
def _acentos() -> dict:
    try:
        return json.loads((CARPETA_HEROES / "acentos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def acento(nombre: str) -> str:
    """Color de acento del héroe, sacado de su render. Sin render: salvia."""
    valor = str(_acentos().get(slug(nombre), {}).get("acento", ""))
    return valor if re.fullmatch(r"#[0-9a-fA-F]{6}", valor) else SALVIA


@cache
def retrato(nombre: str) -> str | None:
    """Render del héroe como data URI (WebP con transparencia), o None si no existe."""
    ruta = CARPETA_HEROES / f"{slug(nombre)}.webp"
    if not ruta.is_file():
        return None
    return "data:image/webp;base64," + base64.b64encode(ruta.read_bytes()).decode("ascii")


# ------------------------------------------------------------ piezas en HTML
def _e(texto) -> str:
    return html.escape(str(texto), quote=True)


def _partidas_texto(partidas, language: str = "es") -> str:
    singular = _num(partidas) == 1
    unidad = ("match" if language == "en" else "partida") if singular else (
        "matches" if language == "en" else "partidas"
    )
    return f"{_e(partidas)} {unidad}"


def _url_asset_segura(url) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (
        hostname == "deadlock-api.com"
        or hostname.endswith(".deadlock-api.com")
        or hostname == "cdn.deadlock.wiki"
    )


def _url_avatar_steam_segura(url) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(
        hostname == domain or hostname.endswith("." + domain)
        for domain in ("steamstatic.com", "steamcommunity.com", "akamaihd.net")
    )


def _arte(
    nombre: str,
    clase: str,
    alternativo: str,
    fallback_url: str | None = None,
    prefer_remote: bool = False,
    allow_local: bool = True,
) -> str:
    """Render del héroe, o su inicial sobre fondo liso si todavía no hay render."""
    if prefer_remote and _url_asset_segura(fallback_url):
        return (
            f'<img src="{_e(fallback_url)}" alt="{_e(alternativo)}" '
            'loading="lazy" decoding="async">'
        )
    uri = retrato(nombre) if allow_local else None
    if uri:
        return f'<img src="{uri}" alt="{_e(alternativo)}" loading="lazy" decoding="async">'
    if _url_asset_segura(fallback_url):
        return (
            f'<img src="{_e(fallback_url)}" alt="{_e(alternativo)}" '
            'loading="lazy" decoding="async">'
        )
    return f'<span class="{clase}" aria-hidden="true">{_e(str(nombre)[:1].upper())}</span>'


def perfil_jugador_html(
    profile: dict | None,
    unavailable: bool,
    language: str = "es",
    hours_played: float | None = None,
    playing_since: str | None = None,
) -> str:
    """Tarjeta compacta de perfil, con inicial y aviso si el perfil público no carga."""
    nombre = str(profile.get("name") or "") if profile else ""
    nombre = nombre or ("Steam profile" if language == "en" else "Perfil de Steam")
    avatar_url = profile.get("avatar_url") if profile else None
    if avatar_url:
        avatar = f'<img class="perfil-avatar" src="{_e(avatar_url)}" alt="">'
    else:
        inicial = next((char for char in nombre if char.isalnum()), "S").upper()
        avatar = f'<span class="perfil-avatar-placeholder" aria-hidden="true">{_e(inicial)}</span>'
    unavailable_text = "Profile private or unavailable" if language == "en" else "Perfil privado o no disponible"
    estado = f'<span class="perfil-estado">{unavailable_text}</span>' if unavailable else ""
    hours_label = "Hours played" if language == "en" else "Horas jugadas"
    hours_note = (
        "Estimated from saved matches; this is not Steam's lifetime playtime."
        if language == "en"
        else "Estimadas de las partidas guardadas; no son las horas totales de Steam."
    )
    hours = (
        f'<span class="perfil-horas" title="{_e(hours_note)}">'
        f'<strong>{hours_played:.1f} h</strong><span>{_e(hours_label)}</span></span>'
        if hours_played is not None
        else ""
    )
    playing_since_label = "Playing since" if language == "en" else "Jugando desde"
    playing_since_html = (
        f'<span class="perfil-meta">{playing_since_label} {_e(playing_since)}</span>'
        if playing_since
        else ""
    )
    return (
        f'<section class="perfil-jugador">{avatar}<div class="perfil-datos">'
        f'<div class="perfil-nombre-row"><strong class="perfil-nombre">{_e(nombre)}</strong>{hours}</div>'
        f'{playing_since_html}{estado}'
        f'</div></section>'
    )


def titulo_html(
    detalle: str | None = None,
    account_id: int | None = None,
    profile: dict | None = None,
    unavailable: bool = False,
    language: str = "es",
    hours_played: float | None = None,
) -> str:
    """Título del dashboard y, para un jugador válido, su tarjeta de perfil."""
    marca = '<h1 class="solo-lector">Deadlock tracker</h1>'
    if account_id is None:
        title = "Match tracker" if language == "en" else "Tracker de partidas"
        marca += f'<p class="marca-tracker">{title}</p>'
        parrafo = f'<p class="encabezado-detalle">{_e(detalle)}</p>' if detalle else ""
    else:
        marca += perfil_jugador_html(
            profile,
            unavailable,
            language,
            hours_played,
            detalle,
        )
        parrafo = ""
    return f'<div class="encabezado-titulo">{marca}{parrafo}</div>'


def destacado_html(
    nombre: str,
    partidas,
    win_rate,
    portrait_url: str | None = None,
    name_image_url: str | None = None,
    language: str = "es",
    rank: str | None = None,
    rank_badge_url: str | None = None,
    rank_percentile: float | None = None,
) -> str:
    """Héroe más jugado, en grande, con su render y su color de acento."""
    wr = _num(win_rate)
    wins = "wins" if language == "en" else "de victorias"
    datos = _partidas_texto(partidas, language) + ("" if wr is None else f", {wr:.1f}% {wins}")
    logo = (
        f'<img class="destacado-logotipo" src="{_e(name_image_url)}" alt="{_e(nombre)}" loading="lazy">'
        if _url_asset_segura(name_image_url)
        else f'<span class="destacado-nombre">{_e(nombre)}</span>'
    )
    rank_badge = ""
    if rank:
        image = (
            f'<img src="{_e(rank_badge_url)}" alt="{_e(rank)}" loading="lazy" decoding="async">'
            if _url_asset_segura(rank_badge_url)
            else ""
        )
        percentile_available = (
            isinstance(rank_percentile, (int, float)) and 0 <= rank_percentile <= 100
        )
        percentile = f'<small>Top {rank_percentile:.1f}%</small>' if percentile_available else ""
        rank_class = "" if percentile_available else " destacado-rango-sin-percentil"
        rank_badge = (
            f'<div class="destacado-rango{rank_class}">{image}<span><strong>{_e(rank)}</strong>'
            f'{percentile}</span></div>'
        )
    return (
        f'<figure class="destacado" style="--acento:{acento(nombre)}">'
        f'<div class="destacado-arte">{_arte(nombre, "destacado-inicial", nombre, portrait_url)}</div>'
        f'<figcaption><div class="destacado-info">{logo}'
        f'<span class="destacado-datos">{datos}</span></div>{rank_badge}</figcaption></figure>'
    )


def selector_heroe_html(
    nombre: str,
    win_rate,
    name_image_url: str | None = None,
    language: str = "es",
) -> str:
    if _url_asset_segura(name_image_url):
        logo = f'<img src="{_e(name_image_url)}" alt="{_e(nombre)}">'
    else:
        logo = f'<strong class="selector-heroe-nombre">{_e(nombre)}</strong>'
    rate = _num(win_rate)
    win_rate_label = "-" if rate is None else f"{rate:.1f}%"
    win_rate_text = "win rate" if language == "en" else "de victorias"
    return (
        f'<div class="selector-heroe">{logo}'
        f'<span class="selector-heroe-wr">{win_rate_label} {win_rate_text}</span></div>'
    )


def selector_heroe_arte_html(
    nombre: str,
    portrait_url: str | None = None,
    prefer_remote_portrait: bool = False,
    art_state: str | None = None,
    selected: bool = False,
) -> str:
    """Render a hero portrait card with optional selected-state styling."""
    art = _arte(
        nombre,
        "selector-heroe-placeholder",
        nombre,
        portrait_url,
        prefer_remote_portrait,
        allow_local=False,
    )
    variant = " killstreak" if art_state == "killstreak" else ""
    selected_class = " seleccionado" if selected else ""
    return f'<div class="selector-heroe-arte{variant}{selected_class} hero-{slug(nombre)}">{art}</div>'


def hero_spotlight_art_html(
    nombre: str,
    portrait_url: str | None,
    art_state: str | None = None,
    prefer_remote: bool = False,
) -> str:
    art = _arte(
        nombre,
        "hero-spotlight-placeholder",
        nombre,
        portrait_url,
        prefer_remote=prefer_remote,
    )
    variant = " killstreak" if art_state == "killstreak" else ""
    return (
        f'<div class="hero-spotlight-visual{variant}" '
        f'style="--hero-accent:{_e(acento(nombre))}" aria-hidden="true">{art}</div>'
    )


def hero_spotlight_heading_html(
    nombre: str,
    eyebrow: str,
    summary: str,
    name_image_url: str | None = None,
) -> str:
    if _url_asset_segura(name_image_url):
        wordmark = (
            f'<img class="hero-spotlight-wordmark" src="{_e(name_image_url)}" '
            f'alt="{_e(nombre)}" decoding="async">'
        )
    else:
        wordmark = f'<span class="hero-spotlight-wordmark">{_e(nombre)}</span>'
    return (
        f'<header class="hero-spotlight-heading hero-spotlight-type-{_hero_typography_effect(nombre)}">'
        f'<span>{_e(eyebrow)}</span><h2>{wordmark}</h2><p>{_e(summary)}</p></header>'
    )


def objetos_comunes_html(items: list[dict], language: str = "es") -> str:
    """Cuadrícula accesible de los objetos más frecuentes, con su icono si está disponible."""
    cards = []
    for item in items:
        nombre = item.get("name", "Item" if language == "en" else "Objeto")
        image_url = item.get("image_url")
        if _url_asset_segura(image_url):
            icon = f'<img src="{_e(image_url)}" alt="" loading="lazy">'
        else:
            inicial = next((char for char in str(nombre) if char.isalnum()), "?").upper()
            icon = f'<span class="objeto-sin-imagen" aria-hidden="true">{_e(inicial)}</span>'
        partidas = item.get("games", 0)
        singular = _num(partidas) == 1
        unidad = ("match" if language == "en" else "partida") if singular else (
            "matches" if language == "en" else "partidas"
        )
        cards.append(
            f'<article class="objeto-comun">{icon}<strong class="objeto-nombre">{_e(nombre)}</strong>'
            f'<span class="objeto-frecuencia">{_e(partidas)} {unidad}</span></article>'
        )
    return '<section class="objetos-comunes">' + "".join(cards) + "</section>"


def match_header_html(
    result: str,
    hero_name: str,
    queue: str,
    started_at: str,
    duration: str,
    placement: str | None,
    hero_image_url: str | None = None,
    expanded: bool = False,
    hero_name_image_url: str | None = None,
) -> str:
    """Escaped heading for an individual match card."""
    result_class = "victoria" if result in ("Victoria", "Win") else (
        "derrota" if result in ("Derrota", "Loss") else "desconocido"
    )
    if _url_asset_segura(hero_image_url):
        hero_art = (
            f'<img class="partida-cabecera-heroe" src="{_e(hero_image_url)}" '
            f'alt="{_e(hero_name)}" loading="lazy" decoding="async">'
        )
    else:
        initial = next((char for char in str(hero_name) if char.isalnum()), "?").upper()
        hero_art = (
            f'<span class="partida-cabecera-heroe partida-cabecera-heroe-fallback" '
            f'aria-hidden="true">{_e(initial)}</span>'
        )
    rank = f'<span class="partida-puesto">{_e(placement)}</span>' if placement else ""
    hero_title = (
        f'<h3><img class="partida-cabecera-wordmark" src="{_e(hero_name_image_url)}" '
        f'alt="{_e(hero_name)}" loading="lazy" decoding="async"></h3>'
        if _url_asset_segura(hero_name_image_url)
        else f'<h3>{_e(hero_name)}</h3>'
    )
    expanded_class = " expandida" if expanded else ""
    return (
        f'<header class="partida-cabecera{expanded_class} resultado-{result_class}" '
        f'aria-expanded="{str(expanded).lower()}">'
        f'<span class="partida-resultado {result_class}">{_e(result)}</span>'
        f'{hero_art}'
        f'<div class="partida-detalle">{hero_title}'
        f'<p class="partida-meta">{_e(queue)} &middot; {_e(started_at)} &middot; {_e(duration)}</p></div>'
        f'{rank}</header>'
    )


def match_insights_html(insights: list[str]) -> str:
    badges = "".join(
        f'<span class="partida-insight">{_e(insight)}</span>'
        for insight in insights
    )
    return f'<div class="partida-insights">{badges}</div>' if badges else ""


def match_form_html(form: str, language: str = "es") -> str:
    """Render recent results as high-contrast, accessible win/loss chips."""
    recent_label = "Recent match results" if language == "en" else "Resultados recientes"
    win_label = "Win" if language == "en" else "Victoria"
    loss_label = "Loss" if language == "en" else "Derrota"
    chips = []
    for result in form:
        if result == "W":
            state, label = "victoria", win_label
        elif result == "L":
            state, label = "derrota", loss_label
        else:
            state, label = "desconocido", result
        chips.append(
            f'<span class="racha-resultado {state}" role="listitem" '
            f'aria-label="{_e(label)}">{_e(result)}</span>'
        )
    return (
        f'<div class="racha-resultados" role="list" aria-label="{_e(recent_label)}">'
        f'{"".join(chips)}</div>'
    )


def match_stats_html(stats: list[tuple[str, str]]) -> str:
    cards = "".join(
        f'<div class="partida-stat"><span class="partida-stat-label">{_e(label)}</span>'
        f'<strong class="partida-stat-value">{_e(value)}</strong></div>'
        for label, value in stats
    )
    return f'<div class="partida-stats">{cards}</div>'


def _placement_text(placement: int, language: str) -> str:
    if language != "en":
        return f"{placement}.º"
    if 10 <= placement % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(placement % 10, "th")
    return f"{placement}{suffix}"


def _compact_match_stat(value) -> str:
    number = int(value)
    if abs(number) < 1_000:
        return f"{number:,}"
    compact = f"{number / 1_000:.1f}".rstrip("0").rstrip(".")
    return f"{compact}k"


def match_player_row_html(
    player: dict,
    hero_name: str,
    language: str = "es",
    profile: dict | None = None,
    hero_image_url: str | None = None,
    player_rank: str | None = None,
    rank_badge_url: str | None = None,
    award: str | None = None,
) -> str:
    placement = player.get("placement")
    if award in ("MVP", "SVP"):
        rank_text = award
    elif placement is None:
        rank_text = "—"
    else:
        rank_text = "MVP" if placement == 1 else _placement_text(placement, language)
    kda = "/".join(
        str(int(player[key] or 0))
        for key in ("kills_value", "deaths_value", "assists_value")
    )
    stats = []
    if player.get("net_worth_value") is not None:
        stats.append(f"{_compact_match_stat(player['net_worth_value'])} souls")
    if player.get("damage_value") is not None:
        stats.append(f"{_compact_match_stat(player['damage_value'])} DMG")
    metrics = f"K/D/A {kda}" + (f" · {' · '.join(stats)}" if stats else "")
    own = " es-jugador" if player.get("is_subject") else ""
    if award == "MVP":
        own += " es-mvp"
    elif award == "SVP":
        own += " es-svp"
    account_id = _num(player.get("account_id_value"))
    profile_name = str((profile or {}).get("name") or "").strip()
    if not profile_name:
        profile_name = (
            f"Player {int(account_id)}" if language == "en" else f"Jugador {int(account_id)}"
        ) if account_id is not None and account_id > 0 else (
            "Player" if language == "en" else "Jugador"
        )
    avatar_url = (profile or {}).get("avatar_url")
    if _url_avatar_steam_segura(avatar_url):
        avatar = (
            f'<img class="partida-avatar" src="{_e(avatar_url)}" '
            f'alt="{_e(profile_name)}" loading="lazy" decoding="async">'
        )
    else:
        initial = next((char for char in profile_name if char.isalnum()), "?").upper()
        avatar = (
            f'<span class="partida-avatar partida-avatar-fallback" '
            f'aria-label="{_e(profile_name)}">{_e(initial)}</span>'
        )
    if _url_asset_segura(hero_image_url):
        hero_art = (
            f'<img class="partida-heroe-icon" src="{_e(hero_image_url)}" '
            f'alt="{_e(hero_name)}" loading="lazy" decoding="async">'
        )
    else:
        initial = next((char for char in str(hero_name) if char.isalnum()), "?").upper()
        hero_art = f'<span class="partida-heroe-icon partida-heroe-icon-fallback" aria-hidden="true">{_e(initial)}</span>'
    rank_art = ""
    if player_rank:
        rank_image = (
            f'<img src="{_e(rank_badge_url)}" alt="" loading="lazy" decoding="async">'
            if _url_asset_segura(rank_badge_url)
            else ""
        )
        rank_art = (
            f'<span class="partida-jugador-rank">{rank_image}{_e(player_rank)}</span>'
        )
    return (
        f'<div class="partida-jugador{own}"><span class="partida-puesto-mini">{_e(rank_text)}</span>'
        f'<div class="partida-jugador-identidad">{avatar}<div class="partida-jugador-copy">'
        f'<div class="partida-jugador-name-row"><strong>{_e(profile_name)}</strong></div>'
        f'{rank_art}</div></div>'
        f'<div class="partida-jugador-heroe">{hero_art}<strong>{_e(hero_name)}</strong></div>'
        f'<span class="partida-jugador-metricas">{_e(metrics)}</span></div>'
    )


def match_team_html(
    title: str,
    player_rows: list[str],
    winner_label: str | None = None,
    *,
    team_key: str | None = None,
) -> str:
    rows = "".join(player_rows)
    winner = (
        f'<span class="partida-equipo-ganador">{_e(winner_label)}</span>'
        if winner_label
        else ""
    )
    wordmark_url = _FACTION_WORDMARKS.get(team_key or "")
    if _url_asset_segura(wordmark_url):
        heading = (
            f'<img class="partida-equipo-wordmark" src="{_e(wordmark_url)}" '
            f'alt="{_e(title)}" loading="lazy" decoding="async">'
        )
    else:
        heading = _e(title)
    team_class = f" partida-equipo-{team_key}" if team_key in _FACTION_WORDMARKS else ""
    return (
        f'<section class="partida-equipo{team_class}"><h4>{heading}{winner}</h4>{rows}</section>'
    )


def player_encounter_html(player: dict, language: str = "es") -> str:
    """Escaped summary card for an encountered player."""
    account_id = player["account_id"]
    name = player.get("name") or (
        f"Player {account_id}" if language == "en" else f"Jugador {account_id}"
    )
    rank = player.get("rank") or ("Unavailable" if language == "en" else "No disponible")
    games = int(player.get("games", 0))
    wins, losses = int(player.get("wins", 0)), int(player.get("losses", 0))
    decided = wins + losses
    win_rate = f"{wins / decided * 100:.1f}%" if decided else "—"
    games_label = "matches" if language == "en" else "partidas"
    record_label = "W–L · win rate" if language == "en" else "V–D · % de victorias"
    hero_label = "Last hero" if language == "en" else "Último héroe"
    game_relation = (
        ("Matches against" if language == "en" else "Partidas en contra")
        if player.get("side") == "opponents"
        else ("Matches together" if language == "en" else "Partidas en equipo")
    )
    hero_name = player.get("last_hero") or ("Unavailable" if language == "en" else "No disponible")
    avatar_url = player.get("avatar_url")
    if _url_avatar_steam_segura(avatar_url):
        avatar = (
            f'<img class="jugador-encontrado-avatar" src="{_e(avatar_url)}" '
            f'alt="{_e(name)}" loading="lazy" decoding="async">'
        )
    else:
        initial = next((char for char in str(name) if char.isalnum()), "?").upper()
        avatar = (
            f'<span class="jugador-encontrado-avatar jugador-encontrado-avatar-fallback" '
            f'aria-label="{_e(name)}">{_e(initial)}</span>'
        )
    rank_badge_url = player.get("rank_badge_url")
    if _url_asset_segura(rank_badge_url):
        rank_badge = (
            f'<img src="{_e(rank_badge_url)}" alt="{_e(rank)}" '
            'loading="lazy" decoding="async">'
        )
    else:
        rank_initial = next((char for char in str(rank) if char.isalnum()), "?").upper()
        rank_badge = (
            f'<span class="jugador-encontrado-rango-badge-fallback" '
            f'aria-label="{_e(rank)}">{_e(rank_initial)}</span>'
        )
    percentile = player.get("rank_percentile")
    percentile_available = isinstance(percentile, (int, float)) and 0 <= percentile <= 100
    percentile_text = f"Top {percentile:.1f}%" if percentile_available else ""
    rank_class = "" if percentile_available else " sin-percentil"
    rank_copy = (
        f'<div class="jugador-encontrado-rango-copy"><strong>{_e(rank)}</strong>'
        f'{f"<small>{_e(percentile_text)}</small>" if percentile_text else ""}</div>'
    )
    hero_url = player.get("last_hero_image_url")
    hero_art = (
        f'<img src="{_e(hero_url)}" alt="" loading="lazy" decoding="async">'
        if _url_asset_segura(hero_url)
        else ""
    )
    side = " rival" if player.get("side") == "opponents" else ""
    return (
        f'<article class="jugador-encontrado{side}">{avatar}'
        f'<div class="jugador-encontrado-identidad"><strong>{_e(name)}</strong></div>'
        f'<div class="jugador-encontrado-rango">'
        f'<div class="jugador-encontrado-rango-badge{rank_class}">{rank_badge}{rank_copy}</div></div>'
        f'<div class="jugador-encontrado-heroe">{hero_art}<span>{_e(hero_label)}</span>'
        f'<strong>{_e(hero_name)}</strong></div>'
        f'<div class="jugador-encontrado-metrica jugador-encontrado-partidas"><strong>{games} {_e(games_label)}</strong>'
        f'<span>{_e(game_relation)}</span></div>'
        f'<div class="jugador-encontrado-metrica jugador-encontrado-record"><strong>{wins}–{losses} · {win_rate}</strong>'
        f'<span>{_e(record_label)}</span></div></article>'
    )


def player_encounters_html(players: list[dict], language: str = "es") -> str:
    cards = "".join(player_encounter_html(player, language) for player in players)
    return f'<section class="jugadores-encontrados">{cards}</section>'

def _rank_halo_color(display_rank: int | None) -> str:
    """Color de halo animado segun el tier del rango."""
    if display_rank is None:
        return "rgba(145,179,154,.55)"
    if display_rank == 0:
        return "rgba(160,160,170,.55)"
    tier, _subrank = divmod(display_rank, 10)
    colores_tier = {
        1: "rgba(255,180,90,.55)",
        2: "rgba(255,215,100,.55)",
        3: "rgba(160,220,160,.55)",
        4: "rgba(100,200,255,.55)",
        5: "rgba(180,160,255,.55)",
        6: "rgba(255,120,180,.55)",
        7: "rgba(255,90,90,.55)",
        8: "rgba(150,200,255,.55)",
        9: "rgba(200,150,255,.55)",
        10: "rgba(255,255,200,.55)",
        11: "rgba(255,255,255,.75)",
    }
    return colores_tier.get(tier, "rgba(145,179,154,.55)")


def rank_tab_html(rank_data: dict | None, language: str = "es") -> str:
    """HTML del tab de Rango: imagen enorme del rango actual con halo animado,
    nombre grande, percentil y fila de progresion anterior -> actual -> siguiente.
    Estilo profesional, cohesivo con el diseno del resto del dashboard."""
    rank_unknown = "Rango no disponible" if language == "es" else "Rank unavailable"
    rank_sin_datos = "Aun no se ha registrado un rango para este jugador." if language == "es" else "No rank has been recorded for this player yet."
    rank_anterior_txt = "Anterior" if language == "es" else "Previous"
    rank_actual_txt = "Actual" if language == "es" else "Current"
    rank_siguiente_txt = "Siguiente" if language == "es" else "Next"
    rank_partida_txt = "Desde la partida" if language == "es" else "From match"
    rank_percentil_txt = "Top {percentile:.1f}%" if language == "es" else "Top {percentile:.1f}%"

    if not rank_data:
        return (
            '<section class="rank-vacio">'
            f'<strong>{_e(rank_unknown)}</strong><br>'
            f'<span>{_e(rank_sin_datos)}</span>'
            '</section>'
        )

    rank = rank_data.get("rank") or (rank_unknown)
    badge_url = rank_data.get("rank_badge_url")
    percentile = rank_data.get("rank_percentile")
    match_id = rank_data.get("match_id")
    neighbors = rank_data.get("neighbors") or {}
    display_rank = rank_data.get("display_rank")

    halo_color = _rank_halo_color(display_rank)

    percentile_text = ""
    if isinstance(percentile, (int, float)) and 0 <= percentile <= 100:
        percentile_text = rank_percentil_txt.format(percentile=percentile)

    match_info = ""
    if match_id is not None:
        match_info = f'<span>{_e(rank_partida_txt)} #{_e(match_id)}</span>'

    if badge_url and _url_asset_segura(badge_url):
        badge_html = f'<img class="rank-imagen-grande" src="{_e(badge_url)}" alt="{_e(rank)}" loading="lazy" decoding="async">'
    else:
        initial = next((c for c in str(rank) if c.isalnum()), "?").upper()
        badge_html = f'<span class="rank-imagen-fallback" aria-label="{_e(rank)}">{_e(initial)}</span>'

    pasos = []
    for clave, es_actual in (
        ("anterior", False),
        ("actual", True),
        ("siguiente", False),
    ):
        vecino = neighbors.get(clave) or {}
        label = vecino.get("label") or (rank if es_actual else "—")
        url = vecino.get("badge_url")
        if es_actual:
            img_src = badge_url if (badge_url and _url_asset_segura(badge_url)) else None
        else:
            img_src = url if _url_asset_segura(url) else None
        if img_src:
            img_html = f'<img class="rank-progresion-badge{" activo" if es_actual else ""}" src="{_e(img_src)}" alt="{_e(label)}" loading="lazy" decoding="async">'
        else:
            initial = next((c for c in str(label) if c.isalnum()), "?").upper()
            img_html = f'<span class="rank-progresion-badge-fallback{" activo" if es_actual else ""}" aria-label="{_e(label)}">{_e(initial)}</span>'
        pasos.append(
            '<div class="rank-progresion-paso">'
            f'{img_html}'
            f'<div class="rank-progresion-texto{" activo" if es_actual else ""}">{_e(label)}</div>'
            '</div>'
        )
    fila_progresion = '<div class="rank-fila-progresion">' + "".join(pasos) + '</div>'

    percentile_html = f'<div class="rank-percentil">{percentile_text}</div>' if percentile_text else ''

    return (
        f'<div class="rank-halo" style="--rank-halo-color:{halo_color};"></div>'
        '<section class="rank-contenedor">'
        f'{badge_html}'
        f'<div class="rank-nombre-grande">{_e(rank)}</div>'
        f'{percentile_html}'
        f'{fila_progresion}'
        f'<div class="rank-info">{match_info}</div>'
        '</section>'
    )
