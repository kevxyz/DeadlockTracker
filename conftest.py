"""Fixtures compartidas para los tests del escritorio (datos sinteticos y VMs)."""
from __future__ import annotations

import os
import random
import sys
import time
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

ACCOUNT = 139513668


def build_db(path: Path, count: int = 480, seed: int = 7, account_id: int = ACCOUNT) -> list[int]:
    """Crea una base SQLite con `count` partidas sinteticas y devuelve los hero_id usados."""
    import deadlock_tracker as dt

    rng = random.Random(seed)
    conn = dt.connect(str(path))
    rows = conn.execute("SELECT id, name FROM heroes ORDER BY id").fetchall()
    if not rows:
        conn.executemany("INSERT INTO heroes(id, name) VALUES(?, ?)", [(i, f"Hero {i}") for i in range(1, 21)])
        rows = conn.execute("SELECT id, name FROM heroes ORDER BY id").fetchall()
    hero_ids = [int(r[0]) for r in rows]
    conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('player', ?)", (str(account_id),))
    conn.execute("DELETE FROM matches")
    now = int(time.time())
    t = now - 600
    data = []
    for i in range(count):
        t -= rng.randint(1200, 7200)
        won = 1 if rng.random() < 0.55 else 0
        data.append((
            account_id, 140_000_000 + i, rng.choice(hero_ids), rng.randint(8, 36), t,
            rng.choice((1, 1, 1, 4)), rng.choice((1, 4, 4, 4)), rng.choice((0, 1)), won, won,
            rng.randint(0, 20), rng.randint(0, 12), rng.randint(0, 25), rng.randint(0, 18),
            rng.randint(20, 300), rng.randint(9000, 75000), rng.randint(1100, 3400), 0,
        ))
    cols = ",".join(dt.COLUMNS)
    marks = ",".join("?" for _ in dt.COLUMNS)
    conn.executemany(f"INSERT OR REPLACE INTO matches ({cols}) VALUES ({marks})", data)
    conn.commit()
    conn.close()
    return hero_ids


@pytest.fixture
def synth_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """DB sintetica de 480 partidas + carpetas de datos aisladas en tmp_path."""
    db = tmp_path / "deadlock.db"
    build_db(db)
    monkeypatch.setenv("DEADLOCK_DB", str(db))
    monkeypatch.setenv("DEADLOCK_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("DEADLOCK_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("DEADLOCK_EXPORTS_DIR", str(tmp_path / "exports"))
    return db


@pytest.fixture
def app_vm(synth_db: Path, tmp_path: Path):
    """AppVM real con ajustes en un INI temporal y datos de red desactivados."""
    from services.settings import AppSettings
    from viewmodels.app_vm import AppVM

    vm = AppVM(settings=AppSettings(tmp_path / "settings.ini"))
    vm.setWatchEnabled(False)
    yield vm
    vm.shutdown()


def wait_state(qtbot, vm, states=("ready", "empty", "error", "offline"), timeout: int = 8000) -> str:
    """Espera a que un viewmodel salga de loading/idle y devuelve su estado."""
    qtbot.waitUntil(lambda: vm.state in states, timeout=timeout)
    return vm.state
