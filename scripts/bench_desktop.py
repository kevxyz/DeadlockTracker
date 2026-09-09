"""Benchmark reproducible con un dataset sintetico de 10.000 partidas.

Crea una base de datos temporal (copia de heroes/meta de la DB real + 10k filas
sinteticas), lanza `desktop_app.py --benchmark` en una ventana real (D3D11) y
resume las metricas: primer frame, FPS/frame time durante scroll y en reposo,
CPU en reposo y RAM.

Uso (PowerShell):
    .\\.venv\\Scripts\\python.exe scripts\\bench_desktop.py
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def build_dataset(target: Path, real_db: Path, count: int) -> int:
    """Crea la DB sintetica y devuelve el account_id usado."""
    import deadlock_tracker as dt

    rng = random.Random(1337)
    conn = dt.connect(str(target))
    account_id = 139513668
    if real_db.is_file():
        src = sqlite3.connect(str(real_db))
        try:
            for table in ("heroes", "meta"):
                try:
                    rows = src.execute(f"SELECT * FROM {table}").fetchall()
                except sqlite3.Error:
                    continue
                if rows:
                    marks = ",".join("?" for _ in rows[0])
                    conn.executemany(f"INSERT OR REPLACE INTO {table} VALUES ({marks})", rows)
            col = src.execute("SELECT value FROM meta WHERE key='player'").fetchone()
            if col and str(col[0]).isdigit():
                account_id = int(col[0])
        finally:
            src.close()
    hero_ids = [int(r[0]) for r in conn.execute("SELECT id FROM heroes").fetchall()] or [
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20
    ]
    conn.execute("DELETE FROM matches")
    now = int(time.time())
    rows: list[tuple[int, ...]] = []
    t = now - 600
    for i in range(count):
        t -= rng.randint(1200, 7200)
        won = 1 if rng.random() < 0.54 else 0
        duration = rng.randint(1100, 3400)
        k = rng.randint(0, 22)
        d = rng.randint(0, 13)
        a = rng.randint(0, 28)
        rows.append((
            account_id, 150_000_000 + i, rng.choice(hero_ids), rng.randint(8, 36), t,
            rng.choice((1, 1, 1, 4)), rng.choice((1, 4, 4, 4)), rng.choice((0, 1)), won, won,
            k, d, a, rng.randint(0, 20), rng.randint(20, 320),
            rng.randint(9000, 78000), duration, 0,
        ))
    cols = ",".join(dt.COLUMNS)
    marks = ",".join("?" for _ in dt.COLUMNS)
    conn.executemany(f"INSERT OR REPLACE INTO matches ({cols}) VALUES ({marks})", rows)
    conn.commit()
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.Error:
        pass
    conn.close()
    return account_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Benchmark de escritorio con 10k partidas")
    parser.add_argument("--matches", type=int, default=10_000)
    parser.add_argument("--keep", action="store_true", help="no borrar la carpeta temporal")
    args = parser.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="deadlock_bench_"))
    db_path = tmp / "deadlock.db"
    real_db = ROOT / "deadlock.db"
    account = build_dataset(db_path, real_db, args.matches)
    print(f"dataset: {args.matches} partidas sinteticas en {db_path}")

    env = os.environ.copy()
    env.update({
        "DEADLOCK_DB": str(db_path),
        "DEADLOCK_DATA_DIR": str(tmp / "data"),
        "DEADLOCK_CACHE_DIR": str(tmp / "cache"),
        "DEADLOCK_EXPORTS_DIR": str(tmp / "exports"),
        "QSG_INFO": "1",
        "DEADLOCK_BENCH_SCROLL": "1",
        "PYTHONIOENCODING": "utf-8",
        "QT_LOGGING_RULES": "qt.scenegraph.general=true;qt.rhi.general=true",
        "QT_FORCE_STDERR_LOGGING": "1",
    })
    cmd = [sys.executable, str(ROOT / "desktop_app.py"), "--benchmark"]
    started = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=180)
    finally:
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    out = proc.stdout + "\n" + proc.stderr
    bench = None
    for line in out.splitlines():
        if line.startswith("BENCH "):
            bench = json.loads(line[6:])
    for line in out.splitlines():
        low = line.lower()
        if ("rhi" in low or "direct3d" in low or "d3d11" in low or "graphics api" in low
                or "ventana creada" in low or "adapter" in low or "scenegraph" in low or "timing:" in low):
            print("log:", line.strip()[:170])
    if bench is None:
        print(out[-4000:])
        print(f"ERROR: sin linea BENCH (exit {proc.returncode})")
        return 1
    bench["account_id"] = account
    bench["wall_s"] = round(time.perf_counter() - started, 1)
    print(json.dumps(bench, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
