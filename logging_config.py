"""
Structured logging configuration for the trading bot.
Logs to both console (INFO+) and a rotating file (DEBUG+).
"""

import logging
import logging.handlers
import os
from pathlib import Path

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "trading_bot.log"

_configured = False


def setup_logging(level: str = "DEBUG") -> logging.Logger:
    """
    Configure root logger once. Subsequent calls return the same logger.
    """
    global _configured
    if _configured:
        return logging.getLogger("trading_bot")

    LOG_DIR.mkdir(exist_ok=True)

    numeric_level = getattr(logging, level.upper(), logging.DEBUG)

    fmt_file = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    fmt_console = logging.Formatter(
        fmt="%(levelname)-8s %(message)s",
    )

    # Rotating file handler — max 5 MB × 3 backups
    fh = logging.handlers.RotatingFileHandler(
        LOG_FILE, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt_file)

    # Console handler — INFO and above only
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt_console)

    root = logging.getLogger()
    root.setLevel(numeric_level)
    root.addHandler(fh)
    root.addHandler(ch)

    _configured = True
    return logging.getLogger("trading_bot")


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"trading_bot.{name}")
