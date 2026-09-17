"""Deadlock Tracker (escritorio). Interfaz QML/Qt Quick; la logica vive en Python.

    python desktop_app.py             # abre la app
    python desktop_app.py --smoke     # arranque headless y sale (prueba de humo)
    python desktop_app.py --benchmark # mide arranque, FPS, CPU y RAM y sale
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
