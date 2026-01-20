"""Dashboard web del tracker de Deadlock (Streamlit).

    pip install -r requirements.txt
    python -m streamlit run dashboard.py
    python demo.py                        # lo mismo, con datos inventados

Lee la misma base SQLite que deadlock_tracker.py (DEADLOCK_DB, por defecto deadlock.db).
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

import deadlock_tracker as dt
import diseno

PERIODS = {"Todo el historial": None, "Últimos 7 días": 7, "Últimos 30 días": 30, "Últimos 90 días": 90}
MIN_TREND = 5  # partidas mínimas para dibujar una tendencia


# ------------------------------------------------------------- datos (puros)
def hero_label(hero_id, names: dict) -> str:
    return "?" if pd.isna(hero_id) else names.get(int(hero_id), f"Hero {int(hero_id)}")


def to_frame(rows: list, names: dict, tz=None) -> pd.DataFrame:
    """Partidas -> DataFrame de la más vieja a la más nueva, con hora local (sin zona)."""
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["hero"] = df["hero_id"].map(lambda h: hero_label(h, names))
    df["when"] = (
        pd.to_datetime(df["start_time"], unit="s", utc=True)
        .dt.tz_convert(tz or datetime.now().astimezone().tzinfo)
        .dt.tz_localize(None)
    )
    for col in ("kills", "deaths", "assists"):
        df[col] = df[col].fillna(0)
    return df.sort_values(["when", "match_id"]).reset_index(drop=True)


def trend(df: pd.DataFrame, window: int) -> pd.DataFrame:
    """Win rate (%) y KDA móviles sobre las últimas `window` partidas."""
    m = min(window, MIN_TREND)

    def roll(s):
        return s.rolling(window, min_periods=m)

    return pd.DataFrame(
        {
            "n": range(1, len(df) + 1),
            "when": df["when"],
            "hero": df["hero"],
            "wr": roll(df["won"].astype(float)).mean() * 100,
            "kda": roll(df["kills"] + df["assists"]).sum() / roll(df["deaths"]).sum().clip(lower=1),
        }
    )


def daily_results(df: pd.DataFrame) -> pd.DataFrame:
    """Victorias y derrotas por día local."""
    d = df[df["won"].notna()]
    g = d.groupby(d["when"].dt.normalize())["won"].agg(["sum", "count"])
    return pd.DataFrame(
        {
            "day": g.index,
            "Victorias": g["sum"].astype(int).to_numpy(),
            "Derrotas": (g["count"] - g["sum"]).astype(int).to_numpy(),
        }
    )


def hourly_winrate(df: pd.DataFrame) -> pd.DataFrame:
    """Win rate (%) y cantidad de partidas por hora local del día (24 filas)."""
    d = df[df["won"].notna()]
    g = d.groupby(d["when"].dt.hour)["won"].agg(wr="mean", games="count").reindex(range(24))
    g["wr"] = g["wr"] * 100
    g["games"] = g["games"].fillna(0).astype(int)
    g.index.name = "hour"
    return g.reset_index()


def hero_frame(rows: list, names: dict, min_games: int = 1) -> pd.DataFrame:
    """Un renglón por héroe, del más jugado al menos jugado."""
    heroes = [h for h in dt.by_hero(rows, names) if h["matches"] >= min_games]
    cols = ["hero", "games", "wins", "losses", "wr", "kda", "k", "d", "a"]
    data = [
        {
            "hero": h["hero"], "games": h["matches"], "wins": h["wins"], "losses": h["losses"],
            "wr": None if h["win_rate"] is None else h["win_rate"] * 100,
            "kda": h["kda"], "k": h["avg_kills"], "d": h["avg_deaths"], "a": h["avg_assists"],
        }
        for h in heroes
    ]
    return pd.DataFrame(data, columns=cols)


def matches_table(df: pd.DataFrame) -> pd.DataFrame:
    """Tabla de partidas para mostrar, de la más nueva a la más vieja."""
    kda = df[["kills", "deaths", "assists"]].astype(int).astype(str)
    out = pd.DataFrame(
        {
            "Fecha": df["when"].dt.strftime("%Y-%m-%d %H:%M"),
            "Héroe": df["hero"],
            "Res": df["won"].map(lambda w: "?" if pd.isna(w) else ("W" if w else "L")),
            "K/D/A": kda["kills"] + "/" + kda["deaths"] + "/" + kda["assists"],
            "Duración": df["duration_s"].map(lambda s: "-" if pd.isna(s) else dt.fmt_dur(s)),
            "Souls": df["net_worth"],
            "Last hits": df["last_hits"],
            "Denies": df["denies"],
        }
    )
    return out.iloc[::-1].reset_index(drop=True)


# ------------------------------------------------------------------- gráficos
def _tema(grafico):
    """Ejes, leyenda y textos con los colores del tema, sin marco alrededor del gráfico."""
    return (
        grafico.configure_axis(
            labelColor=diseno.CREMA_SUAVE,
            titleColor=diseno.CREMA_SUAVE,
            labelFont=diseno.FUENTE_TEXTO,
            titleFont=diseno.FUENTE_TEXTO,
            gridColor=diseno.LINEA,
            domainColor=diseno.LINEA,
            tickColor=diseno.LINEA,
        )
        .configure_legend(
            labelColor=diseno.CREMA_SUAVE,
            titleColor=diseno.CREMA_SUAVE,
            labelFont=diseno.FUENTE_TEXTO,
            titleFont=diseno.FUENTE_TEXTO,
        )
        .configure_view(strokeWidth=0)
    )


def _rule(value, axis: str):
    """Línea de referencia punteada, por ejemplo el 50 % de win rate."""
    return (
        alt.Chart(pd.DataFrame({axis: [value]}))
        .mark_rule(color=diseno.CREMA_SUAVE, strokeDash=[4, 4], strokeWidth=1)
        .encode(**{axis: f"{axis}:Q"})
    )


def line_chart(data: pd.DataFrame, y: str, title: str, fmt: str, rule=None):
    d = data.dropna(subset=[y])
    base = alt.Chart(d).encode(
        x=alt.X("n:Q", title="Partida #", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y(f"{y}:Q", title=title, scale=alt.Scale(zero=False)),
    )
    campos = [
        alt.Tooltip("n:Q", title="Partida #"),
        alt.Tooltip("when:T", title="Fecha", format="%Y-%m-%d %H:%M"),
        alt.Tooltip("hero:N", title="Héroe"),
        alt.Tooltip(f"{y}:Q", title=title, format=fmt),
    ]
    # Al pasar el mouse: se marca la partida más cercana, con su guía y su detalle.
    cerca = alt.selection_point(name="cerca", nearest=True, on="mouseover", fields=["n"], empty=False)
    linea = base.mark_line(color=diseno.DATO, strokeWidth=2.5)
    captura = base.mark_point(opacity=0, size=400).encode(tooltip=campos).add_params(cerca)
    guia = (
        alt.Chart(d)
        .mark_rule(color=diseno.CREMA_SUAVE, strokeWidth=1)
        .encode(x="n:Q", opacity=alt.condition(cerca, alt.value(0.6), alt.value(0)))
        .transform_filter(cerca)
    )
    punto = base.mark_point(filled=True, color=diseno.DATO, size=70, stroke=diseno.FONDO, strokeWidth=2).encode(
        opacity=alt.condition(cerca, alt.value(1), alt.value(0))
    )
    capas = [linea, captura, guia, punto]
    if rule is not None:
        capas.insert(0, _rule(rule, "y"))
    return _tema(alt.layer(*capas).properties(height=260))


def daily_chart(daily: pd.DataFrame):
    long = daily.melt("day", var_name="Resultado", value_name="Partidas")
    grafico = (
        alt.Chart(long)
        .mark_bar(stroke=diseno.FONDO, strokeWidth=1.5)  # separación fina entre victorias y derrotas
        .encode(
            x=alt.X("day:T", timeUnit="yearmonthdate", title="Día"),
            y=alt.Y("Partidas:Q", axis=alt.Axis(tickMinStep=1)),
            color=alt.Color(
                "Resultado:N",
                scale=alt.Scale(domain=["Victorias", "Derrotas"], range=[diseno.ESTADO_BUENO, diseno.ESTADO_MALO]),
                legend=alt.Legend(orient="top", title=None),
            ),
            tooltip=[
                alt.Tooltip("day:T", title="Día", format="%Y-%m-%d"),
                alt.Tooltip("Resultado:N"),
                alt.Tooltip("Partidas:Q"),
            ],
        )
        .properties(height=260)
    )
    return _tema(grafico)


def hourly_chart(hourly: pd.DataFrame):
    bars = (
        alt.Chart(hourly)
        .mark_bar(stroke=diseno.FONDO, strokeWidth=1)
        .encode(
            x=alt.X("hour:O", title="Hora del día (local)", axis=alt.Axis(labelAngle=0)),
            y=alt.Y("wr:Q", title="Win rate %", scale=alt.Scale(domain=[0, 100])),
            color=alt.condition(
                alt.datum.wr >= 50, alt.value(diseno.ESTADO_BUENO), alt.value(diseno.ESTADO_MALO)
            ),
            tooltip=[
                alt.Tooltip("hour:O", title="Hora"),
                alt.Tooltip("games:Q", title="Partidas"),
                alt.Tooltip("wr:Q", title="Win %", format=".1f"),
            ],
        )
    )
    labels = (  # nº de partidas sobre cada barra (también marca las barras de 0%)
        alt.Chart(hourly)
        .mark_text(dy=-7, fontSize=11, color=diseno.CREMA_SUAVE)
        .encode(x="hour:O", y="wr:Q", text="games:Q")
    )
    return _tema(alt.layer(bars, _rule(50, "y"), labels).properties(height=240))


def show(chart) -> None:
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:  # Streamlit viejo, sin `width`
        st.altair_chart(chart, use_container_width=True)


# ------------------------------------------------------------------------- UI
def _encabezado(lugar, detalle: str, rows: list, names: dict) -> None:
    """Título de la página (en `lugar`, un contenedor reservado arriba) y el héroe más jugado en grande."""
    top = hero_frame(rows, names)
    with lugar:
        izquierda, derecha = st.columns([3, 2], vertical_alignment="bottom")
        izquierda.markdown(diseno.titulo_html(detalle), unsafe_allow_html=True)
        if not top.empty:
            mas = top.iloc[0]
            derecha.markdown(
                diseno.destacado_html(mas["hero"], int(mas["games"]), mas["wr"]), unsafe_allow_html=True
            )


def render(conn) -> None:
    lugar_titulo = st.container()  # el título se completa al final, cuando ya se sabe la cuenta y el período
    default = dt.default_player(conn)
    with st.container(border=True):  # barra de controles, arriba de todo
        c_jugador, c_sincronizar, c_periodo, c_heroes = st.columns(
            [2.7, 1.25, 1.35, 2.3], vertical_alignment="bottom"
        )
        player = c_jugador.text_input(
            "SteamID64 o account_id", value="" if default is None else str(default), key="player"
        )
        sincronizar = c_sincronizar.button("Sincronizar ahora", type="primary", disabled=not player.strip())
        period = c_periodo.selectbox("Período", list(PERIODS))
    avisos = st.container()  # resultado de la sincronización, justo debajo de la barra
    if sincronizar:
        try:
            with st.spinner("Bajando partidas..."):
                _, n_api, new_ids = dt.sync_player(conn, player, dt.default_fetch())
            avisos.success(f"La API devolvió {n_api} partidas, {len(new_ids)} nuevas.")
        except (dt.ApiError, ValueError) as err:
            avisos.error(str(err))

    if not player.strip():
        with lugar_titulo:
            st.markdown(diseno.titulo_html(), unsafe_allow_html=True)
        st.info("Ingresar un SteamID64 o account_id arriba y sincronizar.")
        return
    try:
        account_id = dt.to_account_id(player)
    except ValueError as err:
        with lugar_titulo:
            st.markdown(diseno.titulo_html(), unsafe_allow_html=True)
        st.error(str(err))
        return

    detalle = f"Jugador {account_id}, {period.lower()}"
    names = dt.hero_names(conn)
    rows = dt.load_matches(conn, account_id, PERIODS[period])
    if not rows:
        with lugar_titulo:
            st.markdown(diseno.titulo_html(detalle), unsafe_allow_html=True)
        st.info(f"No hay partidas guardadas del jugador {account_id} en ese período. Usar «Sincronizar ahora».")
        return
    chosen = c_heroes.multiselect(
        "Héroes", sorted({hero_label(r["hero_id"], names) for r in rows}), placeholder="Todos"
    )
    if chosen:
        rows = [r for r in rows if hero_label(r["hero_id"], names) in chosen]
    df = to_frame(rows, names)
    _encabezado(lugar_titulo, detalle, rows, names)

    s = dt.summarize(rows)
    kind, n = s["streak"]
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Partidas", s["matches"])
    c2.metric("Win rate", dt.fmt_pct(s["win_rate"]), f"{s['wins']}W-{s['losses']}L", delta_color="off", delta_arrow="off")
    c3.metric(
        "KDA", dt.fmt(s["kda"], ".2f"),
        f"{dt.fmt(s['avg_kills'], '.1f')}/{dt.fmt(s['avg_deaths'], '.1f')}/{dt.fmt(s['avg_assists'], '.1f')} prom.",
        delta_color="off", delta_arrow="off",
    )
    c4.metric(
        "Racha actual", f"{n}{kind}" if kind else "-",
        " ".join(s["form"]) or None,
        delta_color="off", delta_arrow="off",
        help="Últimas 10 partidas, de la más nueva a la más vieja.",
    )
    c5.metric("Duración prom.", dt.fmt_dur(s["avg_duration_s"]))

    tab_trend, tab_activity, tab_heroes, tab_matches = st.tabs(["Evolución", "Actividad", "Héroes", "Partidas"])

    with tab_trend:
        if len(df) < MIN_TREND:
            st.info(f"Hacen falta al menos {MIN_TREND} partidas para ver tendencias.")
        else:
            window = st.slider("Ventana móvil (partidas)", 5, 50, 20)
            tr = trend(df, window)
            st.subheader(f"Win rate móvil ({window} partidas)")
            if tr["wr"].notna().any():
                show(line_chart(tr, "wr", "Win rate %", ".1f", rule=50))
                st.caption("Línea punteada = 50%.")
            else:
                st.info("Ninguna partida tiene resultado (victoria/derrota) todavía.")
            st.subheader(f"KDA móvil ({window} partidas)")
            show(line_chart(tr, "kda", "KDA", ".2f"))

    with tab_activity:
        daily = daily_results(df)
        if daily.empty:
            st.info("Ninguna partida tiene resultado (victoria/derrota) todavía.")
        else:
            st.subheader("Resultados por día")
            show(daily_chart(daily))
            st.subheader("Win rate por hora del día")
            show(hourly_chart(hourly_winrate(df)))
            st.caption("El número sobre cada barra es la cantidad de partidas de esa hora: con pocas, el porcentaje es poco confiable.")

    with tab_heroes:
        min_games = st.slider("Mínimo de partidas por héroe", 1, 20, 1)
        hf = hero_frame(rows, names, min_games)
        if hf.empty:
            st.info("Ningún héroe llega a ese mínimo de partidas.")
        else:
            tarjetas = [diseno.tarjeta_heroe_html(h.hero, h.games, h.wr, h.kda) for h in hf.itertuples()]
            st.markdown(diseno.tarjetas_heroes_html(tarjetas), unsafe_allow_html=True)
            st.dataframe(
                hf.rename(columns={"hero": "Héroe", "games": "Partidas", "wins": "W", "losses": "L",
                                   "wr": "Win %", "kda": "KDA", "k": "K", "d": "D", "a": "A"}),
                hide_index=True,
                column_config={
                    "Win %": st.column_config.ProgressColumn("Win %", min_value=0, max_value=100, format="%.1f"),
                    "KDA": st.column_config.NumberColumn("KDA", format="%.2f"),
                    "K": st.column_config.NumberColumn("K", format="%.1f"),
                    "D": st.column_config.NumberColumn("D", format="%.1f"),
                    "A": st.column_config.NumberColumn("A", format="%.1f"),
                },
            )

    with tab_matches:
        st.dataframe(matches_table(df), hide_index=True)


def main() -> None:
    st.set_page_config(page_title="Deadlock tracker", layout="wide")
    st.markdown(f"<style>{diseno.CSS}</style>", unsafe_allow_html=True)
    db_path = os.environ.get("DEADLOCK_DB", "deadlock.db")  # no hay campo en pantalla: se elige con la variable
    try:
        conn = dt.connect(db_path)
    except sqlite3.Error as err:
        st.error(f"No se pudo abrir {db_path}: {err}")
        st.stop()
    try:
        render(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
