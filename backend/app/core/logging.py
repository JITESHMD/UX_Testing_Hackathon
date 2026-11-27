"""Logging with date-based rotation.

* logs/app.log    every record at LOG_LEVEL and above
* logs/error.log  warnings and errors only
Both rotate at midnight; rotated files are named like app.log.2026-11-27 and
files older than LOG_RETENTION_DAYS are deleted automatically.
Every line carries the run id and persona id of the task that wrote it.
"""

from __future__ import annotations

import logging
import re
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from logging.handlers import TimedRotatingFileHandler
from typing import Iterator

from config.settings import Settings

run_id_var: ContextVar[str] = ContextVar("run_id", default="-")
persona_var: ContextVar[str] = ContextVar("persona", default="-")

_SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|authorization|access[_-]?code|password|token|secret)([\"']?\s*[:=]\s*[\"']?)([^\s\"',&}]+)"),
    re.compile(r"\b(sk-[A-Za-z0-9_\-]{8,}|AIza[A-Za-z0-9_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,})"),
]


def redact(text: str) -> str:
    text = _SECRET_PATTERNS[0].sub(r"\1\2***", text)
    return _SECRET_PATTERNS[1].sub("***", text)


class ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.run_id = run_id_var.get()
        record.persona = persona_var.get()
        return True


class RedactingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


@contextmanager
def log_context(run_id: str | None = None, persona: str | None = None) -> Iterator[None]:
    tokens = []
    if run_id is not None:
        tokens.append((run_id_var, run_id_var.set(run_id)))
    if persona is not None:
        tokens.append((persona_var, persona_var.set(persona)))
    try:
        yield
    finally:
        for var, token in reversed(tokens):
            var.reset(token)


def setup_logging(settings: Settings) -> None:
    formatter = RedactingFormatter(
        "%(asctime)s | %(levelname)-7s | run=%(run_id)s persona=%(persona)s | %(name)s | %(message)s"
    )
    context_filter = ContextFilter()

    def configure(handler: logging.Handler, level: str | int) -> logging.Handler:
        handler.setLevel(level)
        handler.setFormatter(formatter)
        handler.addFilter(context_filter)
        return handler

    def rotating(name: str, level: str | int) -> logging.Handler:
        handler = TimedRotatingFileHandler(
            settings.log_dir / name,
            when="midnight",
            backupCount=settings.log_retention_days,
            encoding="utf-8",
        )
        return configure(handler, level)

    root = logging.getLogger()
    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()
    root.setLevel(settings.log_level.upper())
    root.addHandler(configure(logging.StreamHandler(sys.stdout), settings.log_level.upper()))
    root.addHandler(rotating("app.log", settings.log_level.upper()))
    root.addHandler(rotating("error.log", logging.WARNING))

    # Uvicorn's access log prints query strings (which may hold the access code);
    # our own request middleware logs requests without them.
    logging.getLogger("uvicorn.access").disabled = True
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    for noisy in ("LiteLLM", "httpx", "httpcore", "mcp", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
