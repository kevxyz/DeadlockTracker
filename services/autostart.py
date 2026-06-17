"""Inicio automatico con Windows (clave Run del usuario actual, sin permisos de admin)."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

log = logging.getLogger("deadlock.autostart")

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "DeadlockTracker"


def supported() -> bool:
    return sys.platform.startswith("win")


def _winreg():
    import winreg  # solo existe en Windows

    return winreg


def launch_command(executable: str | None = None, script: str | None = None) -> str:
    """Linea de comando para arrancar la app (exe empaquetado o pythonw + script)."""
    if script:
        return f'"{executable or sys.executable}" "{script}"'
    exe = Path(executable or sys.executable).resolve()
    if getattr(sys, "frozen", False) or exe.suffix.lower() == ".exe" and exe.name.lower() != "python.exe":
        return f'"{exe}"'
    pythonw = exe.with_name("pythonw.exe")
    target = pythonw if pythonw.is_file() else exe
    root = Path(__file__).resolve().parent.parent
    return f'"{target}" "{root / "desktop_app.py"}"'


def is_enabled() -> bool:
    if not supported():
        return False
    try:
        winreg = _winreg()
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            value, _kind = winreg.QueryValueEx(key, VALUE_NAME)
            return bool(str(value or "").strip())
    except OSError:
        return False


def set_enabled(enabled: bool, executable: str | None = None) -> bool:
    """Activa o quita el arranque con Windows. Devuelve el estado final."""
    if not supported():
        return False
    winreg = _winreg()
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, launch_command(executable))
            else:
                try:
                    winreg.DeleteValue(key, VALUE_NAME)
                except FileNotFoundError:
                    pass
    except OSError as err:
        log.warning("no se pudo cambiar el inicio con Windows: %s", err)
        return is_enabled()
    return is_enabled()
