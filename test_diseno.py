"""Tests de diseno y renders. No necesitan Streamlit: python -m pytest -q"""
import ast
import importlib.util
import json
import re
from pathlib import Path

import pytest

import diseno as ds  # modulo de diseno bajo prueba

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


def test_pestanas_tienen_mas_tamano_y_estados_visuales():
    assert (
        '[data-testid="stTabs"] [role="tablist"]{display:flex;gap:.55rem;'
        in ds.CSS
    )
    assert (
        '[data-testid="stTabs"] [role="tab"]{display:flex;align-items:center;'
        'justify-content:center;min-height:3.6rem;'
        'min-width:7rem;'
        'flex:0 0 auto;'
        'padding:.8rem 1.35rem!important;'
        'border:1px solid rgba(239,222,191,.12);'
        'border-radius:9px;'
        'color:var(--crema-suave);'
        'font-family:"Source Sans 3",system-ui,sans-serif;'
        in ds.CSS
    )
    assert (
        '[data-testid="stTabs"] [role="tab"] p{margin:0!important;'
        'color:inherit!important;'
        'font-size:clamp(1.3rem,1.65vw,1.5rem)!important;'
        in ds.CSS
    )
    assert (
        '[data-testid="stTabs"] [role="tab"][aria-selected="true"]'
        '{background:linear-gradient('
        in ds.CSS
    )
    assert '[data-testid="stTabs"] .react-aria-SelectionIndicator{display:none!important;}' in ds.CSS
    assert "@media (max-width:760px)" in ds.CSS


def test_busqueda_y_filtros_tienen_estilos_propios():
    assert ".st-key-player-browser [data-testid=\"stVerticalBlockBorderWrapper\"]" in ds.CSS
    assert ".player-browser-heading" in ds.CSS
    assert ".st-key-matches-filters [data-testid=\"stVerticalBlockBorderWrapper\"]" in ds.CSS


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


def test_hero_spotlight_uses_wordmark_and_character_typography_effects():
    url = "https://assets-bucket.deadlock-api.com/icons/kelvin.svg"
    haze = ds.hero_spotlight_heading_html("Haze", "Top hero", "111 matches")
    kelvin = ds.hero_spotlight_heading_html("Kelvin", "Top hero", "90 matches", url)

    assert 'class="hero-spotlight-heading hero-spotlight-type-shadow"' in haze
    assert 'class="hero-spotlight-wordmark">Haze</span>' in haze
    assert 'hero-spotlight-type-ice"' in kelvin
    assert f'class="hero-spotlight-wordmark" src="{url}" alt="Kelvin"' in kelvin
    assert ".hero-spotlight-type-shadow .hero-spotlight-wordmark" in ds.CSS
    assert ".hero-spotlight-type-ice .hero-spotlight-wordmark" in ds.CSS
    assert "@keyframes hero-type-shadow" in ds.CSS and "@keyframes hero-type-ice" in ds.CSS
    assert set(ds._acentos()).issubset(ds._TIPOGRAFIA_POR_HEROE)


def test_fondo_incrusta_la_portada_sin_el_texto_deadlock():
    assert ds.ENCABEZADO.is_file()
    assert "data:image/webp;base64" in ds.CSS
    assert '.stApp{background-image:' in ds.CSS
    assert "rgba(16,19,17,.32) 0%" in ds.CSS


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
        hero_name_image_url="https://assets-bucket.deadlock-api.com/images/haze_name.svg",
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
    assert 'src="https://assets-bucket.deadlock-api.com/images/haze_name.svg"' in header
    assert 'class="partida-cabecera-wordmark" src="https://assets-bucket.deadlock-api.com/images/haze_name.svg"' in header
    assert 'alt="&lt;Haze&gt;" loading="lazy" decoding="async"></h3>' in header
    assert 'alt="&lt;Haze&gt;"' in header
    assert "partida-cabecera resultado-victoria" in header
    assert ".partida-cabecera-heroe{display:block;width:5rem;height:5rem;flex:0 0 5rem;" in ds.CSS
    assert ".partida-cabecera-wordmark{display:block;width:auto;height:clamp(2.1rem,3.6vw,3rem);" in ds.CSS
    assert ".partida-resultado.victoria{background:#176c3d" in ds.CSS
    assert ".partida-resultado.derrota{background:#a32f3b" in ds.CSS
    assert ".partida-cabecera.resultado-victoria{background:linear-gradient(" in ds.CSS
    assert ".partida-cabecera.resultado-derrota{background:linear-gradient(" in ds.CSS
    assert 'aria-expanded="false"' in header
    assert "partida-toggle-icon" not in header

    expanded_header = ds.match_header_html(
        "Loss", "Haze", "Ranked", "2026-01-01", "30:00", None, expanded=True,
    )
    assert 'aria-expanded="true"' in expanded_header
    assert "partida-cabecera expandida" in expanded_header
    assert "partida-toggle-icon" not in expanded_header
    assert "resultado-derrota" in expanded_header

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


def test_forma_de_partidas_usa_chips_wl_con_alta_contraste_y_texto_accesible():
    html_ = ds.match_form_html("WLX", language="en")

    assert 'aria-label="Recent match results"' in html_
    assert 'class="racha-resultado victoria" role="listitem" aria-label="Win">W</span>' in html_
    assert 'class="racha-resultado derrota" role="listitem" aria-label="Loss">L</span>' in html_
    assert 'class="racha-resultado desconocido" role="listitem" aria-label="X">X</span>' in html_
    assert ".racha-resultado.victoria{background:#234e38" in ds.CSS
    assert ".racha-resultado.derrota{background:#702e34" in ds.CSS
    assert ".st-key-streak-metric-win [data-testid=\"stMetricValue\"]{color:#a7e8ba;}" in ds.CSS
    assert ".st-key-streak-metric-loss [data-testid=\"stMetricValue\"]{color:#ffaaa1;}" in ds.CSS
    assert '[class*="st-key-match-toggle-position-"]{position:absolute!important;inset:0;' in ds.CSS
    assert (
        '[class*="st-key-match-toggle-position-"]>[data-testid="stElementContainer"]'
        '{position:absolute!important;inset:0;width:100%;height:100%;}'
    ) in ds.CSS
    assert (
        '[class*="st-key-match-toggle-position-"] [data-testid="stButton"] button::after'
        '{content:"+";position:absolute;top:50%;'
    ) in ds.CSS
    assert (
        '[class*="st-key-match-card-open-"] [class*="st-key-match-toggle-position-"]'
        ' [data-testid="stButton"] button::after{content:"−";}'
    ) in ds.CSS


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
    assert ".partida-resultado.derrota{background:#a32f3b" in ds.CSS
    assert ".partida-resultado.victoria{background:#176c3d" in ds.CSS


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
    team = ds.match_team_html(
        "The Hidden King", [], "Won", team_key="hidden-king"
    )
    assert 'class="partida-equipo partida-equipo-hidden-king"' in team
    assert 'src="https://cdn.deadlock.wiki/Hidden_King_name.png"' in team
    assert 'alt="The Hidden King"' in team
    assert '<span class="partida-equipo-ganador">Won</span>' in team

    archmother = ds.match_team_html(
        "The Archmother", [], team_key="archmother"
    )
    assert 'class="partida-equipo partida-equipo-archmother"' in archmother
    assert 'src="https://cdn.deadlock.wiki/Archmother_name.png"' in archmother

    fallback = ds.match_team_html("Unknown team", [], team_key="unknown")
    assert "<h4>Unknown team</h4>" in fallback
    assert "partida-equipo-unknown" not in fallback
    assert "[class*=\"st-key-match-roster-\"]" in ds.CSS
    assert "rgba(222,159,74,.17)" in ds.CSS and "rgba(82,142,218,.17)" in ds.CSS
    assert "font-size:.9rem;transition:background-color" in ds.CSS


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
        {"name": "<Test Player>", "avatar_url": "https://avatars.steamstatic.com/test.jpg"},
        False,
        playing_since="enero de 2026",
    )
    assert "<img class=\"perfil-avatar\"" in perfil
    assert "Jugando desde enero de 2026" in perfil
    assert "Steam ID" not in perfil and "todo el historial" not in perfil
    assert "&lt;Test Player&gt;" in perfil and "<Test Player>" not in perfil


def test_tarjeta_perfil_muestra_fallback_si_steam_no_responde():
    perfil = ds.perfil_jugador_html(None, True)
    assert "perfil-avatar-placeholder" in perfil and "Perfil privado o no disponible" in perfil
    assert "perfil-meta" not in perfil


def test_tarjeta_perfil_muestra_horas_de_partidas_guardadas_con_aviso():
    perfil = ds.perfil_jugador_html(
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
    assert (
        ".jugador-encontrado.rival{border-color:rgba(255,143,133,.48);"
        "border-left:6px solid #ff7b73;"
    ) in ds.CSS
    assert ".jugador-encontrado.rival .jugador-encontrado-identidad strong{color:#ffd4d0;}" in ds.CSS
    assert ".st-key-players-side-heading-opponents h3{color:#ffaaa3!important;" in ds.CSS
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
    assert ds.TITULO.is_file() and ds.TITULO.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert '<h1 class="solo-lector">Deadlock tracker</h1>' in titulo
    assert "<img" not in titulo
    assert '.stApp{background-image:' in ds.CSS
    assert ".st-key-brand-title{width:min(52vw,620px);max-width:none;margin:.55rem 0 0;}" in ds.CSS
    assert "border-radius:0;box-shadow:none;" in ds.CSS
    assert "@media(max-width:760px){.st-key-brand-title{width:min(90vw,440px);margin:.45rem 0 0;}}" in ds.CSS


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

# ============================================================
# Tests para rank_tab_html
# ============================================================
def test_rank_tab_html_none_es():
    """Sin datos: muestra 'Rango no disponible' en espanol."""
    html = ds.rank_tab_html(None, "es")
    assert "Rango no disponible" in html
    assert 'class="rank-vacio"' in html


def test_rank_tab_html_none_en():
    """Sin datos: muestra 'Rank unavailable' en ingles."""
    html = ds.rank_tab_html(None, "en")
    assert "Rank unavailable" in html
    assert 'class="rank-vacio"' in html


def test_rank_tab_html_con_rango_completo():
    """Con rango: imagen grande, nombre grande, fila progresion, percentil."""
    rank_data = {
        "rank": "Mystic II",
        "rank_badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
        "rank_percentile": 12.5,
        "match_id": 42,
        "neighbors": {
            "anterior": {"label": "Mystic I", "badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/1/image?format=webp"},
            "actual": {"label": "Mystic II", "badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp"},
            "siguiente": {"label": "Mystic III", "badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/3/image?format=webp"},
        },
    }
    html = ds.rank_tab_html(rank_data, "es")
    # Imagen grande del rango actual
    assert 'class="rank-imagen-grande"' in html
    assert "Mystic II" in html
    # Nombre grande
    assert 'class="rank-nombre-grande"' in html
    # Percentil
    assert "Top 12.5%" in html
    # Fila progresion
    assert 'class="rank-fila-progresion"' in html
    # Anterior, actual, siguiente
    assert "Mystic I" in html
    assert "Mystic III" in html
    # Info de partida
    assert "Desde la partida #42" in html


def test_rank_tab_html_sin_percentil():
    """Sin percentil: no muestra 'Top X%'."""
    rank_data = {
        "rank": "Obscurus",
        "rank_badge_url": "https://assets-bucket.deadlock-api.com/assets-api-res/images/ranks/rank00_lg.webp",
        "rank_percentile": None,
        "match_id": None,
        "neighbors": {"anterior": None, "actual": None, "siguiente": None},
    }
    html = ds.rank_tab_html(rank_data, "es")
    assert "Top" not in html
    assert "Obscurus" in html


def test_rank_tab_html_sin_badge_url_fallback():
    """Sin badge URL valida: muestra inicial del rango."""
    rank_data = {
        "rank": "Mystic II",
        "rank_badge_url": None,
        "rank_percentile": None,
        "match_id": None,
        "neighbors": {"anterior": None, "actual": None, "siguiente": None},
    }
    html = ds.rank_tab_html(rank_data, "es")
    assert 'class="rank-imagen-fallback"' in html
    assert "M" in html  # inicial de Mystic


def test_rank_tab_html_sin_vecinos():
    """Sin vecinos: fila progresion vacia."""
    rank_data = {
        "rank": "Mystic II",
        "rank_badge_url": "https://api.deadlock-api.com/v1/assets/ranks/5/2/image?format=webp",
        "rank_percentile": None,
        "match_id": None,
        "neighbors": {},
    }
    html = ds.rank_tab_html(rank_data, "es")
    assert 'class="rank-fila-progresion"' in html
    assert "Mystic II" in html
