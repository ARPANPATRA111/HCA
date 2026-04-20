"""
Structured logging with Loguru — JSON formatter with trace_id injection.
"""

from __future__ import annotations

import sys
import json
from contextvars import ContextVar

from loguru import logger

from api.core.config import get_settings

# Context vars for request-scoped data
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="-")
tenant_id_var: ContextVar[str] = ContextVar("tenant_id", default="-")
user_id_var: ContextVar[str] = ContextVar("user_id", default="-")


def json_sink(message):
    record = message.record
    log_entry = {
        "timestamp": record["time"].isoformat(),
        "level": record["level"].name,
        "logger": record["name"],
        "message": record["message"],
        "trace_id": trace_id_var.get("-"),
        "tenant_id": tenant_id_var.get("-"),
        "user_id": user_id_var.get("-"),
    }
    if record["exception"]:
        log_entry["exception"] = str(record["exception"])
    extra = record.get("extra", {})
    if extra:
        log_entry["details"] = {k: v for k, v in extra.items() if k not in ("trace_id", "tenant_id", "user_id")}
    sys.stdout.write(json.dumps(log_entry, default=str) + "\n")
    sys.stdout.flush()


def setup_logging() -> None:
    settings = get_settings()
    logger.remove()

    if settings.LOG_FORMAT == "json":
        logger.add(json_sink, level=settings.LOG_LEVEL)
    else:
        logger.add(
            sys.stdout,
            level=settings.LOG_LEVEL,
            format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> — "
            "{message}",
        )

    logger.add(
        "logs/ehca_{time:YYYY-MM-DD}.log",
        rotation="00:00",
        retention="30 days",
        compression="gz",
        level=settings.LOG_LEVEL,
        serialize=True,
    )
