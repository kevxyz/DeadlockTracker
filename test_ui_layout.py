"""Layout UX: cada elemento Text/Image no se sale de su contenedor ni se superpone con hermanos."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def test_ui_layout_sin_overflow_ni_solapamiento(synth_db, tmp_path):
    env = os.environ.copy()
    env.update({
        "QT_QPA_PLATFORM": "offscreen",
        "QT_QUICK_BACKEND": "software",
        "PYTHONIOENCODING": "utf-8",
        "DEADLOCK_DB": str(synth_db),
        "DEADLOCK_DATA_DIR": str(tmp_path / "data"),
        "DEADLOCK_CACHE_DIR": str(tmp_path / "cache"),
        "DEADLOCK_EXPORTS_DIR": str(tmp_path / "exports"),
        "PROBE_TMP": str(tmp_path / "probe"),
    })
    (tmp_path / "data").mkdir(parents=True, exist_ok=True)
    (tmp_path / "cache").mkdir(parents=True, exist_ok=True)
    (tmp_path / "exports").mkdir(parents=True, exist_ok=True)

    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "audit_layout.py"), str(tmp_path / "out")],
        cwd=str(ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=300,
    )
    out = proc.stdout + "\n" + proc.stderr
    assert proc.returncode == 0, out[-4000:]
    assert "LAYOUT OK" in out, out[-4000:]
    assert "QML WARN" not in out, [l for l in out.splitlines() if "QML WARN" in l][:10]