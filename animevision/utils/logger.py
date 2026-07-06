"""Central logging configuration for the whole application.

Every module should obtain its logger via ``get_logger(__name__)``. This keeps
configuration in one place and lets us route per-frame detail to DEBUG while
user-visible events stay at INFO (see ``ARCHITECTURE.md`` §18).

This module is safe to import from anywhere; it never imports other
``animevision`` subpackages.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

__all__ = ["get_logger", "configure_logging"]

# Sentinel so ``configure_logging`` only takes effect once even if called
# repeatedly (e.g. from tests and from ``App.run``).
_CONFIGURED: bool = False

# Default format: level + logger name + message. Timestamps are added by the
# file handler; keeping the console format short aids readability in the
# terminal where most users watch the app run.
_DEFAULT_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
_DEFAULT_DATEFMT = "%H:%M:%S"


def configure_logging(
    level: int = logging.INFO,
    log_dir: str | Path | None = None,
    file_level: int = logging.DEBUG,
) -> None:
    """Configure root logging once.

    Args:
        level: Console log level (default INFO).
        log_dir: Directory for the rotating log file. If None, only console
            logging is configured. The directory is created if missing.
        file_level: File log level (default DEBUG — captures per-frame detail).

    Notes:
        Idempotent: subsequent calls are no-ops after the first configuration.
        This prevents duplicate handlers when tests and ``App`` both configure.
    """
    global _CONFIGURED
    if _CONFIGURED:
        return

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)  # handlers filter; root lets everything through

    formatter = logging.Formatter(_DEFAULT_FORMAT, datefmt=_DEFAULT_DATEFMT)

    console = logging.StreamHandler(stream=sys.stdout)
    console.setLevel(level)
    console.setFormatter(formatter)
    root.addHandler(console)

    if log_dir is not None:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path / "animevision.log",
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setLevel(file_level)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a logger by name.

    Args:
        name: Typically ``__name__`` of the calling module.

    Returns:
        A ``logging.Logger`` instance. Callers should NOT call
        ``configure_logging`` themselves; ``App`` does it at startup.
    """
    return logging.getLogger(name)
