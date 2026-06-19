"""Logging a archivo con rotacion (2 MB x 3) y a stderr."""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler

from services.paths import log_dir

_configured = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    global _configured
    logger = logging.getLogger("deadlock")
    if _configured:
        return logger
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        handler = RotatingFileHandler(
            log_dir() / "desktop.log", maxBytes=2_000_000, backupCount=3, encoding="utf-8"
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)
    except OSError:
        pass
    stream = logging.StreamHandler(sys.stderr)
    stream.setFormatter(fmt)
    logger.addHandler(stream)
    logger.propagate = False
    _configured = True
    return logger
