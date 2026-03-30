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
    assert "Valve Pulp" in ds.CSS and "Valve Occult" in ds.CSS
    assert "data:font/woff2;base64," in ds.CSS
    assert "cdn.deadlock.wiki" not in ds.CSS


def test_slug_del_nombre_de_archivo():
    assert ds.slug("Lady Geist") == "lady-geist"
    assert ds.slug("Mo & Krill") == "mo-krill"
    assert ds.slug("Haze") == "haze"


def test_heroe_sin_render_usa_salvia_e_inicial():
    assert ds.acento("Nadie") == ds.SALVIA
    assert ds.retrato("Nadie") is None
    assert '<span class="destacado-inicial"' in ds.destacado_html("Nadie", 1, None)


def test_heroes_sin_render_local_tienen_acento_de_su_arte():
    assert ds.acento("Bebop") != ds.SALVIA
    assert ds.acento("Rat King") != ds.SALVIA


def test_renders_preparados_son_webp_y_acentos_validos():
    for ruta in ds.CARPETA_HEROES.glob("*.webp"):
        cabecera = ruta.read_bytes()[:12]
        assert cabecera[:4] == b"RIFF" and cabecera[8:12] == b"WEBP", ruta.name
    for clave, info in ds._acentos().items():
        assert HEX.fullmatch(info["acento"]), clave


def test_selector_heroe_usa_wordmark_y_escapa_nombre():
    html_ = ds.selector_heroe_html(
        "<Haze>",
        58,
        "https://assets-bucket.deadlock-api.com/icons/hero_names/haze.svg",
    )
    assert 'alt="&lt;Haze&gt;"' in html_ and "58.0% de victorias" in html_
    assert "<Haze>" not in html_


def test_selector_heroe_retratos_muestran_estado_sin_etiqueta():
    url = "https://assets-bucket.deadlock-api.com/images/haze_gloat.webp"
    art = ds.selector_heroe_arte_html("Haze", url, True, "killstreak")
    assert 'class="selector-heroe-arte killstreak hero-haze"' in art
    assert f'src="{url}"' in art and "Killstreak art" not in art
    selected_art = ds.selector_heroe_arte_html(
        "Haze",
        url,
        True,
        "killstreak",
        selected=True,
    )
    assert 'class="selector-heroe-arte killstreak seleccionado hero-haze"' in selected_art
    missing_art = ds.selector_heroe_arte_html("Haze", None, False)
    assert 'class="selector-heroe-placeholder"' in missing_art
    assert "data:image" not in missing_art
    assert ".selector-heroe-arte{position:relative;aspect-ratio:4/5;width:100%" in ds.CSS
    assert "object-fit:cover;object-position:center;transform:none" in ds.CSS
    assert ".selector-heroe-arte.seleccionado{outline:2px solid var(--salvia)" in ds.CSS
    assert '[class*="st-key-hero-build-panel-"]{position:sticky' not in ds.CSS
    assert '[class*="st-key-hero-card-image-"] [class*="st-key-hero-select-"]{position:static;}' in ds.CSS
    assert '[class*="st-key-hero-card-image-"] [data-testid="stButton"]{position:absolute;inset:0' in ds.CSS
    assert '[data-testid="stButton"] [data-testid="stTooltipHoverTarget"]{display:block;width:100%;height:100%;}' in ds.CSS
    assert '[class*="st-key-hero-card-image-"] [data-testid="stButton"] button{width:100%;height:100%;padding:0;opacity:0' in ds.CSS
    assert '[class*="st-key-hero-build-panel-"] .objetos-comunes{grid-template-columns:repeat(2' in ds.CSS
    assert '[data-testid="stButton"] button{width:100%;}' in ds.CSS
    assert ".selector-heroe-arte.killstreak::before" in ds.CSS and "blue-flame-pulse" in ds.CSS


def test_hero_spotlight_uses_safe_art_and_escaped_copy():
    url = "https://assets-bucket.deadlock-api.com/images/test.webp"
    art = ds.hero_spotlight_art_html("TestHero", url, "killstreak")
    heading = ds.hero_spotlight_heading_html("<Haze>", "Top hero", "100 matches")
    assert f'src="{url}"' in art and "hero-spotlight-visual killstreak" in art
    assert f'style="--hero-accent:{ds.acento("TestHero")}"' in art
    assert "hero-art-in" in ds.CSS and "hero-aura" in ds.CSS and "hero-copy-in" in ds.CSS
    assert ".hero-spotlight-visual img{position:relative;z-index:1;display:block;width:auto;height:100%;" in ds.CSS
    assert ".hero-spotlight-visual::after" in ds.CSS
    assert "&lt;Haze&gt;" in heading and "<Haze>" not in heading


def test_hero_spotlight_can_prefer_wiki_art_and_keeps_motion_accessible():
    url = "https://cdn.deadlock.wiki/images/Haze.jpg"
    art = ds.hero_spotlight_art_html("Haze", url, prefer_remote=True)
    assert f'src="{url}"' in art
    assert ".selector-heroe-arte{position:relative" in ds.CSS
    assert ".objeto-comun:hover{transform:translateY(-3px)" in ds.CSS
    assert "@media (max-width:760px)" in ds.CSS
    assert "@media (prefers-reduced-motion:reduce)" in ds.CSS


def test_fondo_de_portada_queda_atenuado_y_se_funde_al_fondo():
    assert "rgba(34,32,33,.82) 0%" in ds.CSS
    assert "rgba(34,32,33,.98) 80%" in ds.CSS
    assert "#222021 100%" in ds.CSS


def test_selector_heroe_y_objetos_admiten_ingles():
    selector = ds.selector_heroe_html("Haze", 58, language="en")
    items = ds.objetos_comunes_html([{"name": "Sprint Boots", "games": 1}], language="en")
    assert "58.0% win rate" in selector
    assert "1 match" in items and "1 partida" not in items


def test_objetos_comunes_html_escapes_text_and_uses_item_icons():
    html_ = ds.objetos_comunes_html([
        {
            "name": "<Sprint Boots>",
            "games": 4,
            "image_url": "https://assets-bucket.deadlock-api.com/items/boots.webp",
        }
    ])
    assert "&lt;Sprint Boots&gt;" in html_ and "<Sprint Boots>" not in html_
    assert 'src="https://assets-bucket.deadlock-api.com/items/boots.webp"' in html_


def test_objetos_comunes_accept_updated_wiki_thumbnails_only_from_trusted_host():
    icon = "https://cdn.deadlock.wiki/thumb/a/active_reload.png/128px-active_reload.png"
    html_ = ds.objetos_comunes_html([{"name": "Active Reload", "games": 2, "image_url": icon}])
    assert f'src="{icon}"' in html_
    untrusted = ds.objetos_comunes_html([
        {"name": "Active Reload", "games": 2, "image_url": "https://cdn.deadlock.wiki.attacker.test/icon.png"}
    ])
    assert "attacker.test" not in untrusted and "objeto-sin-imagen" in untrusted


def test_match_cards_escape_labels_and_use_rank_and_compact_stats():
    header = ds.match_header_html(
        "Victoria",
        "<Haze>",
        "Ranked",
        "2026-01-01 20:00",
        "30:00",
        "MVP · API",
        hero_image_url="https://assets-bucket.deadlock-api.com/images/haze.webp",
    )
    player = ds.match_player_row_html(
        {
            "placement": 4,
            "placement_source": "estimated",
            "kills_value": 5,
            "deaths_value": 2,
            "assists_value": 8,
            "net_worth_value": 25_000,
            "damage_value": 12_000,
            "is_subject": True,
        },
        "<Hero>",
    )
    assert "&lt;Haze&gt;" in header and "<Haze>" not in header
    assert "4.º" in player and "est." not in player and "es-jugador" in player
    assert "25k souls" in player and "12k DMG" in player
    assert "&lt;Hero&gt;" in player and "<Hero>" not in player
    assert 'src="https://assets-bucket.deadlock-api.com/images/haze.webp"' in header
    assert 'alt="&lt;Haze&gt;"' in header

    unsafe_header = ds.match_header_html(
        "Win",
        "Haze",
        "Ranked",
        "2026-01-01",
        "30:00",
        None,
        hero_image_url="https://attacker.test/haze.webp",
    )
    assert "attacker.test" not in unsafe_header
    assert "partida-cabecera-heroe-fallback" in unsafe_header


def test_player_encounter_card_shows_rank_picture_title_and_percentile():
    html_ = ds.player_encounter_html(
        {
            "account_id": 123,
            "name": "<Player>",
            "rank": "Mystic II",
            "rank_badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
            "rank_percentile": 12.5,
            "games": 4,
            "wins": 3,
            "losses": 1,
            "last_hero": "Haze",
            "side": "teammates",
        },
        "en",
    )
    assert "ranks/5/2/image?format=webp" in html_
    assert "Mystic II" in html_
    assert "Top 12.5%" in html_
    assert "&lt;Player&gt;" in html_ and "<Player>" not in html_
    assert "Latest recorded rank" not in html_
    assert "Steam account 123" not in html_
    without_percentile = ds.player_encounter_html(
        {"account_id": 124, "rank": "Gold", "games": 1},
        "es",
    )
    assert "Percentil no disponible" not in without_percentile
    assert "Percentile unavailable" not in without_percentile
    assert 'class="jugador-encontrado-rango-badge sin-percentil"' in without_percentile
    assert ".jugador-encontrado-rango-badge.sin-percentil img{width:4rem;height:4rem;}" in ds.CSS


def test_featured_hero_places_rank_badge_next_to_hero_with_percentile():
    html_ = ds.destacado_html(
        "Haze",
        12,
        58.3,
        rank="Mystic II",
        rank_badge_url="https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
        rank_percentile=12.5,
    )
    assert "destacado-rango" in html_
    assert "Mystic II" in html_ and "Top 12.5%" in html_
    assert "ranks/5/2/image?format=webp" in html_
    without_percentile = ds.destacado_html(
        "Haze",
        12,
        58.3,
        rank="Mystic II",
        rank_badge_url="https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
    )
    assert "Percentil no disponible" not in without_percentile
    assert "Percentile unavailable" not in without_percentile
    assert 'class="destacado-rango destacado-rango-sin-percentil"' in without_percentile
    assert ".destacado-rango-sin-percentil img{width:5rem;height:5rem;}" in ds.CSS


def test_match_player_rows_render_rank_and_best_player_awards():
    mvp = ds.match_player_row_html(
        {"account_id_value": 1, "placement": 1, "kills_value": 5, "deaths_value": 2, "assists_value": 8},
        "Haze",
        player_rank="Mystic II",
        rank_badge_url="https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
        award="MVP",
    )
    svp = ds.match_player_row_html(
        {"account_id_value": 2, "placement": 2, "kills_value": 3, "deaths_value": 4, "assists_value": 6},
        "Abrams",
        award="SVP",
    )
    assert "partida-jugador-rank" in mvp and "Mystic II" in mvp
    assert "es-mvp" in mvp and ">MVP</span>" in mvp
    assert "es-svp" in svp and ">SVP</span>" in svp
    assert (
        '[class*="st-key-match-player-row-"] [class*="st-key-match-player-switch-"]'
        '{position:absolute;inset:0;width:100%;height:100%;z-index:3;opacity:0;}'
    ) in ds.CSS


def test_english_match_cards_use_english_results_and_ordinal_placement():
    header = ds.match_header_html("Win", "Haze", "Ranked", "2026-01-01", "30:00", "4th · estimated")
    player = ds.match_player_row_html(
        {"placement": 4, "placement_source": "estimated", "kills_value": 1, "deaths_value": 2,
         "assists_value": 3},
        "Haze",
        language="en",
    )
    assert "partida-resultado victoria" in header and ">Win</span>" in header
    assert "4th" in player and "est." not in player


def test_match_player_rows_show_escaped_steam_and_hero_identity():
    player = ds.match_player_row_html(
        {
            "account_id_value": 123,
            "placement": 1,
            "placement_source": "official",
            "kills_value": 5,
            "deaths_value": 2,
            "assists_value": 8,
            "net_worth_value": 40_200,
            "damage_value": 54_000,
        },
        "<Haze>",
        profile={
            "name": "<Steam Player>",
            "avatar_url": "https://steamstatic.com/avatar.png",
        },
        hero_image_url="https://assets-bucket.deadlock-api.com/images/haze.webp",
    )
    assert "&lt;Steam Player&gt;" in player and "<Steam Player>" not in player
    assert "&lt;Haze&gt;" in player and "<Haze>" not in player
    assert 'src="https://steamstatic.com/avatar.png"' in player
    assert 'src="https://assets-bucket.deadlock-api.com/images/haze.webp"' in player
    assert "partida-jugador-identidad" in player and "partida-jugador-heroe" in player
    assert "MVP" in player and "API" not in player
    assert "40.2k souls" in player and "54k DMG" in player

    unsafe = ds.match_player_row_html(
        {"account_id_value": 123, "kills_value": 0, "deaths_value": 0, "assists_value": 0},
        "Haze",
        profile={"name": "Player", "avatar_url": "https://attacker.test/avatar.png"},
        hero_image_url="https://attacker.test/hero.png",
    )
    assert "attacker.test" not in unsafe
    assert "partida-avatar-fallback" in unsafe and "partida-heroe-icon-fallback" in unsafe


def test_match_team_html_marks_the_winning_faction():
    team = ds.match_team_html("The Hidden King", [], "Won")
    assert "<h4>The Hidden King<span class=\"partida-equipo-ganador\">Won</span></h4>" in team


def test_match_stats_html_escapes_values():
    stats = ds.match_stats_html([("Souls", "<500>")])
    assert "class=\"partida-stats\"" in stats
    assert "&lt;500&gt;" in stats and "<500>" not in stats


def test_nombres_se_escapan():
    assert "<img src=x" not in ds.titulo_html("<img src=x>")


def test_destacado_lleva_acento_y_datos():
    html_ = ds.destacado_html("Haze", 12, 58.333)
    assert "--acento:" in html_ and "12 partidas, 58.3% de victorias" in html_
    assert ".destacado-arte::before{" in ds.CSS and "animation:hero-float" in ds.CSS


def test_una_partida_usa_el_singular_y_puede_usar_retrato_remoto():
    url = "https://assets-bucket.deadlock-api.com/images/nadie.webp"
    logo = "https://assets-bucket.deadlock-api.com/icons/nadie.svg"
    destacado = ds.destacado_html("Nadie", 1, None, url, logo)
    objetos = ds.objetos_comunes_html([{"name": "Sprint Boots", "games": 1}])
    assert "1 partida" in destacado and "1 partidas" not in destacado
    assert f'src="{url}"' in destacado
    assert f'src="{logo}"' in destacado and 'alt="Nadie"' in destacado
    assert "1 partida" in objetos and "1 partidas" not in objetos


def test_tarjeta_perfil_escapa_nombre_y_muestra_avatar():
    perfil = ds.perfil_jugador_html(
        22202,
        "todo el historial",
        {"name": "<Test Player>", "avatar_url": "https://avatars.steamstatic.com/test.jpg"},
        False,
    )
    assert "<img class=\"perfil-avatar\"" in perfil and "Steam ID 22202" in perfil
    assert "&lt;Test Player&gt;" in perfil and "<Test Player>" not in perfil


def test_tarjeta_perfil_muestra_fallback_si_steam_no_responde():
    perfil = ds.perfil_jugador_html(22202, "últimos 7 días", None, True)
    assert "perfil-avatar-placeholder" in perfil and "Perfil privado o no disponible" in perfil
    assert "Steam ID 22202" in perfil


def test_tarjeta_perfil_muestra_horas_de_partidas_guardadas_con_aviso():
    perfil = ds.perfil_jugador_html(
        22202,
        "todo el historial",
        None,
        False,
        hours_played=12.5,
    )
    assert "12.5 h" in perfil and "Horas jugadas" in perfil
    assert "no son las horas totales de Steam" in perfil


def test_player_encounter_cards_escape_names_and_show_record():
    cards = ds.player_encounters_html(
        [{
            "account_id": 123,
            "name": "<Player>",
            "avatar_url": "https://avatars.steamstatic.com/player.jpg",
            "rank": "Gold",
            "games": 4,
            "wins": 3,
            "losses": 1,
            "last_hero": "Haze",
            "last_hero_image_url": "https://assets-bucket.deadlock-api.com/images/haze.webp",
            "side": "opponents",
        }]
    )
    assert "&lt;Player&gt;" in cards and "<Player>" not in cards
    assert "Gold" in cards and "3–1 · 75.0%" in cards and "4 partidas" in cards
    assert "jugador-encontrado rival" in cards and "Último héroe" in cards and "Haze" in cards
    assert "avatars.steamstatic.com/player.jpg" in cards and "images/haze.webp" in cards
    unsafe = ds.player_encounter_html({
        "account_id": 124,
        "avatar_url": "https://attacker.example/avatar.png",
        "games": 0,
    })
    assert "attacker.example" not in unsafe and "jugador-encontrado-avatar-fallback" in unsafe


def test_titulo_lleva_tracker_y_detalle_opcional():
    titulo = ds.titulo_html("Jugador 1, todo el historial")
    assert "Tracker de partidas" in titulo and "Jugador 1, todo el historial" in titulo
    assert "encabezado-detalle" not in ds.titulo_html()
    assert ds.ENCABEZADO.is_file() and ds.ENCABEZADO.read_bytes()[8:12] == b"WEBP"
    assert '<h1 class="solo-lector">Deadlock tracker</h1>' in titulo
    assert "<img" not in titulo
    assert '[data-testid="stMain"]::before{' in ds.CSS and "mask-image:linear-gradient" in ds.CSS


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
