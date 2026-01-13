"""
Centralized logging configuration.

Call configure_logging() once at the start of any entry point.
Safe to call multiple times - only configures once.
"""

import logging
import sys

_configured = False


def configure_logging(level: int = logging.INFO) -> None:
    """
    Configure logging for the application.

    All entry points should call this at startup.
    """
    global _configured
    if _configured:
        return

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True,
    )
    _configured = True
