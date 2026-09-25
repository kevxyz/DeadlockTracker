"""Smoke de arranque (ventana QML offscreen) y test de rendimiento con 10k partidas."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

from conftest import ACCOUNT, ROOT, build_db


def _run_smoke(tmp: Path, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.update({
        "QT_QPA_PLATFORM": "offscreen",
        "QT_QUICK_BACKEND": "software",
        "PYTHONIOENCODING": "utf-8",
        "DEADLOCK_DATA_DIR": str(tmp / "data"),
        "DEADLOCK_CACHE_DIR": str(tmp / "cache"),
        "DEADLOCK_EXPORTS_DIR": str(tmp / "exports"),
    })
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, str(ROOT / "desktop_app.py"), "--smoke"],
        cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=120,
    )


def test_smoke_arranque_qml_sin_warnings(synth_db, tmp_path):
    """La app abre la ventana QML, carga la primera pantalla y no emite warnings de QML."""
    proc = _run_smoke(tmp_path, {"DEADLOCK_DB": str(synth_db)})
    out = proc.stdout + "\n" + proc.stderr
    assert proc.returncode == 0, out[-3000:]
    assert "SMOKE OK" in out, out[-3000:]
    assert "QML:" not in out, [line for line in out.splitlines() if "QML:" in line][:10]
    assert "Traceback" not in out, out[-3000:]


def test_smoke_estados_con_base_vacia(tmp_path):
    """Con una base sin partidas la app arranca igual (estado vacio)."""
    db = tmp_path / "empty.db"
    build_db(db, count=0)
    proc = _run_smoke(tmp_path, {"DEADLOCK_DB": str(db)})
    out = proc.stdout + "\n" + proc.stderr
    assert proc.returncode == 0, out[-3000:]
    assert "SMOKE OK" in out
    assert "QML:" not in out


def test_rendimiento_lista_10k_partidas(qtbot, tmp_path, monkeypatch):
    """Con 10.000 partidas: carga inicial paginada rapida y fetchMore incremental rapido."""
    from data import database
    from data.models import MatchListModel

    db = tmp_path / "big.db"
    build_db(db, count=10_000, seed=99)
    model = MatchListModel(db_path=db)
    model.set_account(ACCOUNT)

    started = time.perf_counter()
    model.reload()
    first_ms = (time.perf_counter() - started) * 1000.0
    assert model.total() == 10_000
    assert model.rowCount() == database.PAGE_SIZE
    assert first_ms < 500.0, f"primera pagina demasiado lenta: {first_ms:.1f} ms"

    started = time.perf_counter()
    pages = 0
    while model.canFetchMore(model.index(-1, -1)) and pages < 40:
        model.fetchMore(model.index(-1, -1))
        pages += 1
    per_page_ms = (time.perf_counter() - started) * 1000.0 / max(pages, 1)
    assert model.rowCount() == database.PAGE_SIZE * (pages + 1)
    assert per_page_ms < 80.0, f"fetchMore demasiado lento: {per_page_ms:.1f} ms/pagina"

    # data() de una fila visible debe ser barato (se llama por delegado)
    started = time.perf_counter()
    roles = list(model.roleNames().keys())
    index = model.index(0, 0)
    for _ in range(1000):
        for role in roles:
            model.data(index, role)
    data_us = (time.perf_counter() - started) * 1e6 / (1000 * len(roles))
    assert data_us < 50.0, f"data() demasiado lento: {data_us:.1f} us"
    model.close()
