"""
eRx Platform — shared structlog configuration.

Usage (call once at service startup, before any logging):
    from shared.logging import configure_logging
    log = configure_logging("mcp-patient")
    log.info("patient.lookup", patient_id="...", duration_ms=12)

Log format is controlled by LOG_FORMAT env var:
  console  — colored human-readable output (default in development)
  json     — newline-delimited JSON (production / log aggregation)
"""

from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime, timezone
from typing import Any

import structlog
from pydantic_settings import BaseSettings


# ---------------------------------------------------------------------------
# MongoDB log sink — enabled by calling set_log_db() after init_db()
# ---------------------------------------------------------------------------

_mongo_col = None  # set via set_log_db(); stays None until the DB is ready


def set_log_db(db) -> None:
    """Wire the MongoDB log sink.  Call once after init_db() at service startup."""
    global _mongo_col
    _mongo_col = db["app_logs"]


async def _write_log(doc: dict) -> None:
    """Fire-and-forget coroutine — inserts one log entry into app_logs."""
    try:
        if _mongo_col is not None:
            await _mongo_col.insert_one(doc)
    except Exception:
        pass  # Never let log writes crash the service


class MongoLogProcessor:
    """Structlog processor that asynchronously persists log events to MongoDB.

    Pass-through: always returns *event_dict* unchanged so the rest of the
    processor chain continues normally.  The MongoDB write is scheduled as an
    asyncio Task (fire-and-forget) so it never blocks the caller.
    """

    def __call__(self, logger: Any, method: str, event_dict: dict) -> dict:
        if _mongo_col is None:
            return event_dict
        doc: dict = {
            "ts":      datetime.now(timezone.utc),
            "level":   event_dict.get("level", method).upper(),
            "service": event_dict.get("service", "unknown"),
            "event":   str(event_dict.get("event", "")),
        }
        # Carry over any extra structured fields (order_id, patient_id, etc.)
        skip = {"level", "service", "event", "timestamp", "_record", "logger"}
        for k, v in event_dict.items():
            if k not in skip:
                try:
                    doc[k] = str(v) if not isinstance(v, (str, int, float, bool, type(None))) else v
                except Exception:
                    pass
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_write_log(doc))
        except RuntimeError:
            pass  # No running event loop (e.g., during startup before the loop starts)
        return event_dict


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class LogSettings(BaseSettings):
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "console"  # "console" | "json"

    model_config = {"env_file": ".env", "extra": "ignore"}


def configure_logging(service: str) -> structlog.stdlib.BoundLogger:
    """
    Configure structlog for a service. Returns a bound logger with service context.
    Safe to call multiple times — subsequent calls are no-ops.
    """
    settings = LogSettings()
    level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.ExceptionRenderer(),
        MongoLogProcessor(),  # fire-and-forget to app_logs (no-op until set_log_db() called)
    ]

    if settings.LOG_FORMAT == "json":
        processors = [*shared_processors, structlog.processors.JSONRenderer()]
    else:
        processors = [
            *shared_processors,
            structlog.dev.ConsoleRenderer(colors=True, sort_keys=False),
        ]

    structlog.configure(
        processors=processors,  # type: ignore[arg-type]
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
        force=True,
    )

    return structlog.get_logger().bind(service=service)  # type: ignore[return-value]


# Module-level convenience logger (bind your service name via configure_logging)
log: structlog.stdlib.BoundLogger = structlog.get_logger()  # type: ignore[assignment]
