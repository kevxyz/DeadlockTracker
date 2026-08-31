"""Tests del generador de datos de demo. Correr con: python -m pytest -q"""
import deadlock_tracker as dt
import demo

NOW = 1_800_000_000  # fecha fija: la demo debe ser determinista


def load(path):
    conn = dt.connect(path)
    try:
        return dt.load_matches(conn, demo.DEMO_PLAYER), dt.default_player(conn), dt.hero_names(conn)
    finally:
        conn.close()


def test_make_demo_creates_plausible_history(tmp_path):
    path = str(tmp_path / "d.db")
    assert demo.make_demo(path, matches=60, seed=1, now=NOW) == 60
    rows, player, names = load(path)
    assert len(rows) == 60 and player == demo.DEMO_PLAYER
    assert max(r["start_time"] for r in rows) < NOW  # nada en el futuro
    s = dt.summarize(rows)
    assert 0.25 < s["win_rate"] < 0.75 and s["kda"] > 0
    assert sorted(names.values()) == sorted(demo.HEROES)


def test_make_demo_is_deterministic_and_replaces_old_file(tmp_path):
    a, b = str(tmp_path / "a.db"), str(tmp_path / "b.db")
    demo.make_demo(a, matches=40, seed=3, now=NOW)
    demo.make_demo(b, matches=40, seed=3, now=NOW)
    demo.make_demo(b, matches=40, seed=3, now=NOW)  # regenerar no duplica partidas
    assert load(a)[0] == load(b)[0] and len(load(b)[0]) == 40
