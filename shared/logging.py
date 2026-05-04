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

import logging
import sys

import structlog
from pydantic_settings import BaseSettings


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
