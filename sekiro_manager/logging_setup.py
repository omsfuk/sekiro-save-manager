"""Centralized rotating file logging and uncaught exception hook."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from sekiro_manager.config import get_default_data_dir

_LOGGER_NAME = "sekiro_manager"
_HOOK_INSTALLED = False


def setup_logging(log_dir: Optional[Path] = None) -> logging.Logger:
    """Configure rotating file logging under ``<data_dir>/app.log`` (idempotent)."""
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(logging.INFO)

    target_dir = Path(log_dir) if log_dir else get_default_data_dir()
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        log_path = target_dir / "app.log"
    except OSError:
        return logger

    existing = [
        h
        for h in logger.handlers
        if isinstance(h, RotatingFileHandler)
        and Path(getattr(h, "baseFilename", "")) == log_path.resolve()
    ]
    if existing:
        return logger

    try:
        handler = RotatingFileHandler(
            log_path,
            maxBytes=1_048_576,
            backupCount=2,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logger.addHandler(handler)
    except OSError:
        pass
    return logger


def install_excepthook() -> None:
    """Record uncaught top-level exceptions into the logger before delegating."""
    global _HOOK_INSTALLED
    if _HOOK_INSTALLED:
        return
    prev_hook = sys.excepthook

    def _logging_excepthook(exc_type, exc_value, exc_tb) -> None:
        logging.getLogger(_LOGGER_NAME).critical(
            "Uncaught exception", exc_info=(exc_type, exc_value, exc_tb)
        )
        if prev_hook is not None:
            prev_hook(exc_type, exc_value, exc_tb)

    sys.excepthook = _logging_excepthook
    _HOOK_INSTALLED = True
