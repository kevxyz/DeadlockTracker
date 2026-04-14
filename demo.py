"""Demo: genera partidas inventadas en demo.db y abre el dashboard sobre ellas.

    python demo.py

No usa la API ni toca tu deadlock.db.
"""
from __future__ import annotations

import importlib.util
import os
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import deadlock_tracker as dt

DEMO_PLAYER = 22202  # cuenta de Steam usada solo para datos de demo
HEROES = ["Abrams", "Bebop", "Haze", "Infernus", "Lady Geist", "Seven", "Vindicta", "Wraith"]


def make_demo(path: str, matches: int = 170, seed: int = 11, now: int | None = None) -> int:
    """Crea una base SQLite con partidas inventadas (hacia atrás desde `now`). Devuelve la cantidad."""
    rng = random.Random(seed)
    today = datetime.fromtimestamp(int(time.time()) if now is None else now)
    today = today.replace(hour=0, minute=0, second=0, microsecond=0)
    heroes = [{"id": i, "name": name} for i, name in enumerate(HEROES, start=1)]
    bias = {h["id"]: rng.uniform(0.38, 0.62) for h in heroes}

    history, day = [], 0
    while len(history) < matches:
        day += 1  # arranca ayer: nunca hay partidas en el futuro
        if rng.random() < 0.25:
            continue  # día sin jugar
        hour = rng.choice([15, 18, 20, 21, 22, 23])
        for k in range(rng.randint(1, 4)):
            hero = rng.choice(list(bias))
            win = rng.random() < bias[hero] + (0.07 if hour >= 20 else -0.03)
            team = rng.choice([0, 1])
            when = today - timedelta(days=day) + timedelta(hours=hour, minutes=45 * k)
            history.append({
                "match_id": 7_000_000 + len(history), "hero_id": hero, "hero_level": rng.randint(18, 32),
                "start_time": int(when.timestamp()), "player_team": team,
                "match_result": team if win else 1 - team,
                "player_kills": rng.randint(3, 16) + (3 if win else 0),
                "player_deaths": max(1, rng.randint(3, 12) - (2 if win else 0)),
                "player_assists": rng.randint(4, 20), "denies": rng.randint(2, 22),
                "last_hits": rng.randint(80, 230),
                "net_worth": rng.randint(16_000, 30_000) + (8_000 if win else 0),
                "match_duration_s": rng.randint(1300, 2900), "abandoned_time_s": 0,
            })
    history = history[:matches]

    def fake_fetch(api_path, params=None):
        return history if api_path.endswith("/match-history") else heroes

    Path(path).unlink(missing_ok=True)
    conn = dt.connect(path)
    try:
        dt.sync_player(conn, DEMO_PLAYER, fake_fetch)
    finally:
        conn.close()
    return len(history)


def main() -> int:
    """Genera la demo y lanza el dashboard de Streamlit sobre ella."""
    if importlib.util.find_spec("streamlit") is None:
        print("Falta streamlit: pip install -r requirements.txt", file=sys.stderr)
        return 1
    here = Path(__file__).resolve().parent
    db = str(here / "demo.db")
    print(f"Datos de demo: {make_demo(db)} partidas inventadas en {db}")
    print("Abriendo el dashboard (Ctrl+C para cerrar)...")
    cmd = [sys.executable, "-m", "streamlit", "run", str(here / "dashboard.py")]
    return subprocess.call(cmd, env={**os.environ, "DEADLOCK_DB": db})


if __name__ == "__main__":
    sys.exit(main())
