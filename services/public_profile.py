"""Perfil web estatico: genera un HTML con las estadisticas del jugador para compartir."""
from __future__ import annotations

import html
from datetime import datetime
from pathlib import Path

import deadlock_tracker as dt
from data import analytics, database
from services.i18n import tr
from services.paths import exports_dir


def _e(value) -> str:
    return html.escape(str(value if value is not None else ""))


def profile_html(payload: dict) -> str:
    """HTML autonomo (CSS incrustado) con el resumen del jugador."""
    payload = payload if isinstance(payload, dict) else {}
    player = payload.get("player") if isinstance(payload.get("player"), dict) else {}
    name = _e(player.get("name") or tr("Jugador", "Player"))
    handle = _e(player.get("handle") or "")
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    heroes = payload.get("heroes") if isinstance(payload.get("heroes"), list) else []
    recent = payload.get("recent") if isinstance(payload.get("recent"), list) else []
    rank = payload.get("rank") if isinstance(payload.get("rank"), dict) else {}
    generated = _e(payload.get("generatedAt") or datetime.now().strftime("%d/%m/%Y %H:%M"))

    hero_rows = "".join(
        f"<tr><td>{_e(h.get('name'))}</td><td>{_e(h.get('games'))}</td>"
        f"<td>{_e(h.get('winRateText'))}</td><td>{_e(h.get('kdaText'))}</td></tr>"
        for h in heroes[:10] if isinstance(h, dict)
    )
    recent_rows = "".join(
        f"<tr><td>{_e(r.get('dateText'))}</td><td>{_e(r.get('heroName') or r.get('hero'))}</td>"
        f"<td class='{('w' if r.get('won') else 'l')}'>{_e(r.get('resultText') or ('W' if r.get('won') else 'L'))}</td>"
        f"<td>{_e(r.get('kills'))}/{_e(r.get('deaths'))}/{_e(r.get('assists'))}</td>"
        f"<td>{_e(r.get('kdaText') or r.get('kda'))}</td></tr>"
        for r in recent[:15] if isinstance(r, dict)
    )
    rank_line = ""
    if rank.get("name"):
        rank_line = f"<p class='rank'>{_e(rank.get('name'))}</p>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} · Deadlock Tracker</title>
<style>
:root {{ color-scheme: dark; }}
body {{ margin: 0; padding: 32px; background: #0A1011; color: #ECE5D4;
  font-family: 'Segoe UI', system-ui, sans-serif; }}
main {{ max-width: 880px; margin: 0 auto; }}
h1 {{ font-size: 34px; margin: 0 0 4px; letter-spacing: 1px; }}
.kicker {{ color: #6FBFA0; font-size: 12px; letter-spacing: 3px; text-transform: uppercase; }}
.handle {{ color: #A5A99C; margin: 0 0 18px; }}
.rank {{ color: #D2A75C; margin: 0 0 18px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 12px; margin: 20px 0 28px; }}
.card {{ background: #0F1819; border-top: 3px solid #6FBFA0; padding: 14px 16px; }}
.card span {{ display: block; color: #A5A99C; font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; }}
.card strong {{ display: block; font-size: 28px; margin-top: 6px; }}
h2 {{ font-size: 18px; margin: 26px 0 10px; color: #D2A75C; letter-spacing: 1px; }}
table {{ width: 100%; border-collapse: collapse; background: #0F1819; }}
th, td {{ padding: 9px 12px; text-align: left; border-bottom: 1px solid #1D3032; font-size: 14px; }}
th {{ color: #A5A99C; font-size: 11px; letter-spacing: 1.2px; text-transform: uppercase; }}
td.w {{ color: #A6E3C4; }} td.l {{ color: #F08C79; }}
footer {{ margin-top: 28px; color: #6C7972; font-size: 12px; }}
</style>
</head>
<body>
<main>
  <div class="kicker">Deadlock Tracker</div>
  <h1>{name}</h1>
  <p class="handle">{handle}</p>
  {rank_line}
  <div class="cards">
    <div class="card"><span>{_e(tr("Partidas", "Matches"))}</span><strong>{_e(summary.get('matches', 0))}</strong></div>
    <div class="card"><span>{_e(tr("Winrate", "Win rate"))}</span><strong>{_e(summary.get('winRateText', '—'))}</strong></div>
    <div class="card"><span>KDA</span><strong>{_e(summary.get('kdaText', '—'))}</strong></div>
    <div class="card"><span>{_e(tr("Souls / min", "Souls / min"))}</span><strong>{_e(summary.get('soulsMinText', '—'))}</strong></div>
  </div>
  <h2>{_e(tr("Héroes", "Heroes"))}</h2>
  <table><thead><tr><th>{_e(tr("Héroe", "Hero"))}</th><th>{_e(tr("Partidas", "Matches"))}</th>
  <th>{_e(tr("Winrate", "Win rate"))}</th><th>KDA</th></tr></thead><tbody>{hero_rows}</tbody></table>
  <h2>{_e(tr("Últimas partidas", "Recent matches"))}</h2>
  <table><thead><tr><th>{_e(tr("Fecha", "Date"))}</th><th>{_e(tr("Héroe", "Hero"))}</th>
  <th>{_e(tr("Resultado", "Result"))}</th><th>K / D / A</th><th>KDA</th></tr></thead>
  <tbody>{recent_rows}</tbody></table>
  <footer>{_e(tr("Generado", "Generated"))} {generated} · Deadlock Tracker</footer>
</main>
</body>
</html>
"""


def export_profile(db_path: str, account_id: int, player_name: str = "", folder: str | Path | None = None) -> dict:
    """Escribe el perfil HTML en la carpeta de exportaciones."""
    conn = database.connect(db_path)
    try:
        rows = database.all_rows(conn, account_id)
        names = database.heroes_map(conn)
        rank_rows = database.rank_history_rows(conn, account_id)
    finally:
        conn.close()
    base = Path(folder) if folder else exports_dir()
    base.mkdir(parents=True, exist_ok=True)
    target = base / f"deadlock_profile_{int(account_id)}.html"
    if rows:
        data = analytics.dashboard_data(rows, names)
        rank = analytics.rank_points(rank_rows)
        heroes = analytics.hero_table(rows, names)
        recent = data.get("last20", [])
        payload = {
            "player": {"name": player_name or f"#{int(account_id)}", "handle": f"#{int(account_id)}"},
            "summary": data,
            "heroes": heroes,
            "recent": [
                {
                    "dateText": dt.fmt_ts(r.get("start_time")),
                    "heroName": r.get("heroName"), "won": r.get("won"),
                    "resultText": r.get("result"),
                    "kills": r.get("kills"), "deaths": r.get("deaths"), "assists": r.get("assists"),
                }
                for r in sorted(rows, key=lambda x: (x.get("start_time") or 0, x.get("match_id") or 0), reverse=True)[:15]
            ],
            "rank": {"name": f"{rank.get('end', 0)}", **rank} if rank.get("games") else {},
            "generatedAt": datetime.now().strftime("%d/%m/%Y %H:%M"),
        }
        data = payload
    else:
        data = {"player": {"name": player_name or f"#{int(account_id)}", "handle": f"#{int(account_id)}"}}
    target.write_text(profile_html(data), encoding="utf-8")
    return {"path": str(target), "matches": len(rows)}
