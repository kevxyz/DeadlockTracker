"""Tests del diseño y del preparado de renders. No necesitan Streamlit: python -m pytest -q"""
import ast
import importlib.util
import json
import re
from pathlib import Path

import pytest

import diseno as ds

RAIZ = Path(__file__).resolve().parent
HEX = re.compile(r"#[0-9a-fA-F]{6}")


def luminancia(color: str) -> float:
    def canal(v: int) -> float:
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(a: str, b: str) -> float:
    """Relación de contraste WCAG 2 entre dos colores hexadecimales."""
    claro, oscuro = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (claro + 0.05) / (oscuro + 0.05)


def cargar_preparar():
    pytest.importorskip("numpy")
    pytest.importorskip("PIL")
    spec = importlib.util.spec_from_file_location("preparar_heroes", RAIZ / "scripts" / "preparar_heroes.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# ----------------------------------------------------------------- paleta
@pytest.mark.parametrize("color", [
    ds.FONDO, ds.SUPERFICIE, ds.LINEA, ds.SALVIA, ds.CREMA, ds.CREMA_SUAVE,
    ds.DATO, ds.DATO_2, ds.DATO_3, ds.ESTADO_BUENO, ds.ESTADO_MALO,
])
def test_colores_son_hex(color):
    assert HEX.fullmatch(color)


@pytest.mark.parametrize("color", [ds.DATO, ds.DATO_2, ds.DATO_3, ds.ESTADO_BUENO, ds.ESTADO_MALO])
def test_colores_legibles_sobre_fondo_y_superficie(color):
    assert contraste(color, ds.SUPERFICIE) >= 3
    assert contraste(color, ds.FONDO) >= 3


def test_texto_cumple_aa():
    assert contraste(ds.CREMA, ds.FONDO) >= 4.5
    assert contraste(ds.CREMA_SUAVE, ds.SUPERFICIE) >= 4.5


# ------------------------------------------------------------ CSS y HTML
def test_css_es_una_sola_linea():
    # st.markdown corta un bloque <style> en las líneas vacías
    assert "\n" not in ds.CSS and "\r" not in ds.CSS


def test_css_declara_las_variables_del_tema():
    for variable in ("--fondo", "--superficie", "--crema", "--salvia", "--bueno", "--malo", "--dato"):
        assert f"{variable}:" in ds.CSS


def test_slug_del_nombre_de_archivo():
    assert ds.slug("Lady Geist") == "lady-geist"
    assert ds.slug("Mo & Krill") == "mo-krill"
    assert ds.slug("Haze") == "haze"


def test_heroe_sin_render_usa_salvia_e_inicial():
    assert ds.acento("Nadie") == ds.SALVIA
    assert ds.retrato("Nadie") is None
    assert '<span class="destacado-inicial"' in ds.destacado_html("Nadie", 1, None)


def test_renders_preparados_son_webp_y_acentos_validos():
    for ruta in ds.CARPETA_HEROES.glob("*.webp"):
        cabecera = ruta.read_bytes()[:12]
        assert cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WEBP", ruta.name
    for clave, info in ds._acentos().items():
        assert HEX.fullmatch(info["acento"]), clave


def test_tarjeta_con_resultados_muestra_pista_y_estado():
    buena = ds.tarjeta_heroe_html("Haze", 4, 75.0, 2.5)
    assert "4 partidas, KDA 2.50" in buena and "75.0% de victorias" in buena
    assert f"--color:{ds.ESTADO_BUENO}" in buena
    mala = ds.tarjeta_heroe_html("Haze", 2, 25.0, 1.0)
    assert f"--color:{ds.ESTADO_MALO}" in mala


def test_tarjeta_sin_resultados():
    sin = ds.tarjeta_heroe_html("Haze", 1, None, None)
    assert "Sin partidas con resultado" in sin and "--color" not in sin


def test_nombres_se_escapan():
    assert "<img src=x" not in ds.tarjeta_heroe_html("<img src=x onerror=1>", 1, 50, 1)
    assert "<img src=x" not in ds.titulo_html("<img src=x>")


def test_destacado_lleva_acento_y_datos():
    html_ = ds.destacado_html("Haze", 12, 58.333)
    assert "--acento:" in html_ and "12 partidas, 58.3% de victorias" in html_


def test_titulo_lleva_portada_tracker_y_detalle_opcional():
    titulo = ds.titulo_html("Jugador 1, todo el historial")
    assert "Tracker de partidas" in titulo and "Jugador 1, todo el historial" in titulo
    assert "encabezado-detalle" not in ds.titulo_html()
    assert ds.ENCABEZADO.is_file() and ds.ENCABEZADO.read_bytes()[8:12] == b"WEBP"
    assert 'class="marca-imagen"' in titulo


def test_fondo_con_degrade_y_texto_legible():
    assert "radial-gradient" in ds.FONDO_PAGINA and "linear-gradient" in ds.FONDO_PAGINA
    assert contraste(ds.CREMA_SUAVE, "#2b3d3a") >= 4.5 and contraste(ds.CREMA, "#2b3d3a") >= 4.5


def test_dashboard_compila_sin_streamlit():
    ast.parse((RAIZ / "dashboard.py").read_text(encoding="utf-8"))


# ---------------------------------------------------- preparado de renders
def test_recorte_usa_el_alfa_del_render():
    from PIL import Image, ImageDraw
    prep = cargar_preparar()
    img = Image.new("RGBA", (300, 400), (240, 245, 247, 0))  # fondo transparente con color basura
    ImageDraw.Draw(img).rectangle([100, 80, 199, 319], fill=(200, 40, 40, 255))
    rgba = prep.recortar(img)
    assert rgba.size == (200, prep.ALTO_SALIDA)
    assert rgba.getpixel((rgba.width // 2, rgba.height // 2))[3] == 255


def test_recorte_quita_el_fondo_blanco_opaco():
    from PIL import Image, ImageDraw
    prep = cargar_preparar()
    img = Image.new("RGB", (300, 400), (255, 255, 255))
    ImageDraw.Draw(img).rectangle([100, 80, 199, 319], fill=(200, 40, 40))
    rgba = prep.recortar(img)
    assert rgba.height == prep.ALTO_SALIDA
    assert rgba.getpixel((0, 0))[3] < 128
    assert rgba.getpixel((rgba.width // 2, rgba.height // 2))[3] == 255


def test_recorte_quita_el_fondo_negro_opaco():
    from PIL import Image, ImageDraw
    prep = cargar_preparar()
    img = Image.new("RGB", (300, 400), (0, 0, 0))
    ImageDraw.Draw(img).rectangle([100, 80, 199, 319], fill=(60, 180, 90))
    assert prep.recortar(img).getpixel((0, 0))[3] < 128


def test_imagen_sin_personaje_avisa():
    from PIL import Image
    prep = cargar_preparar()
    with pytest.raises(ValueError):
        prep.recortar(Image.new("RGB", (50, 50), (255, 255, 255)))


def test_zona_del_borde_solo_toca_lo_conectado_al_borde():
    np = pytest.importorskip("numpy")
    prep = cargar_preparar()
    candidato = np.zeros((5, 5), dtype=bool)
    candidato[0, :] = True  # borde superior
    candidato[2, 2] = True  # isla en el centro, sin conexión con el borde
    marcado = prep.zona_del_borde(candidato)
    assert marcado[0].all() and not marcado[2, 2]


def test_acento_sale_del_color_vivo():
    from PIL import Image, ImageDraw
    prep = cargar_preparar()
    img = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([10, 10, 49, 49], fill=(30, 160, 220, 255))
    assert prep.color_de_acento(img) == "#1ea0dc"


def test_acento_oscuro_se_aclara():
    from PIL import Image, ImageDraw
    prep = cargar_preparar()
    img = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([10, 10, 49, 49], fill=(40, 20, 90, 255))  # violeta oscuro
    acento = prep.color_de_acento(img)
    assert acento is not None
    assert max(int(acento[i:i + 2], 16) for i in (1, 3, 5)) >= round(0.82 * 255)


def test_sin_color_no_hay_acento():
    from PIL import Image
    prep = cargar_preparar()
    assert prep.color_de_acento(Image.new("RGBA", (60, 60), (128, 128, 128, 255))) is None


def test_main_escribe_webp_acentos_y_avisa_de_fallos(tmp_path, monkeypatch, capsys):
    from PIL import Image, ImageDraw
    prep = cargar_preparar()
    origen = tmp_path / "renders"
    origen.mkdir()
    bueno = Image.new("RGB", (300, 400), (255, 255, 255))
    ImageDraw.Draw(bueno).rectangle([100, 80, 199, 319], fill=(30, 160, 220))
    bueno.save(origen / "Lady Geist.png")
    Image.new("RGB", (50, 50), (255, 255, 255)).save(origen / "Vacio.png")
    proyecto = tmp_path / "proyecto"
    monkeypatch.setattr(prep, "RAIZ", proyecto)
    destino = proyecto / "assets" / "heroes"
    destino.mkdir(parents=True)
    (destino / "acentos.json").write_text(
        json.dumps({"otro-heroe": {"nombre": "Otro", "acento": "#112233"}}), encoding="utf-8"
    )
    assert prep.main(origen) == 1
    assert (destino / "lady-geist.webp").is_file()
    datos = json.loads((destino / "acentos.json").read_text(encoding="utf-8"))
    assert set(datos) == {"lady-geist", "otro-heroe"} and datos["lady-geist"]["nombre"] == "Lady Geist"
    assert datos["otro-heroe"]["acento"] == "#112233"  # el acento de un héroe anterior no se pierde
    assert "Vacio.png" in capsys.readouterr().err
