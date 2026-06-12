"""
brain/logging_config.py
=======================
Centralized logging configuration for the Optimus brain package.

Call setup_logging() once at startup (from Optimus.py or co_brain.py)
to configure structured logging for all brain modules.

Log levels are controlled via the OPTIMUS_LOG_LEVEL env var
(default: INFO). Set to DEBUG for verbose output during development.
"""

import logging
import os
import sys
from typing import Optional


def setup_logging(
    level: Optional[str] = None,
    log_file: Optional[str] = None,
) -> None:
    """
    Configure logging for the Optimus brain.

    Parameters
    ----------
    level    : Log level string (DEBUG, INFO, WARNING, ERROR).
               Defaults to OPTIMUS_LOG_LEVEL env var or INFO.
    log_file : Optional path to a log file. If None, logs to stderr only.
    """
    level_str = level or os.getenv("OPTIMUS_LOG_LEVEL", "INFO")
    numeric_level = getattr(logging, level_str.upper(), logging.INFO)

    handlers = [logging.StreamHandler(sys.stderr)]

    if log_file:
        try:
            fh = logging.FileHandler(log_file, encoding="utf-8")
            handlers.append(fh)
        except OSError as exc:
            print(f"[brain] Could not open log file '{log_file}': {exc}")

    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
        force=True,
    )

    # Quieten noisy third-party loggers
    for noisy in ("urllib3", "requests", "httpx", "httpcore", "selenium"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    logging.getLogger("brain").setLevel(numeric_level)
    logging.info("Optimus brain logging initialised at level %s.", level_str.upper())
