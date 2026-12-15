"""Health of the services the web process depends on."""

from __future__ import annotations

import logging
import time

from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.redis import get_redis
from app.extensions import db

TICK_KEY = "bos:tick"  # the same key as services/running.py writes
WORKER_SECONDS = 180

logger = logging.getLogger(__name__)


def check_health() -> dict[str, str]:
    """Ping PostgreSQL and Redis. Never raises: a failed check reports "down"."""
    database = "ok"
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Health check: database is down")
        db.session.rollback()
        database = "down"

    redis_status = "ok"
    try:
        get_redis().ping()
    except (RedisError, OSError):
        logger.exception("Health check: Redis is down")
        redis_status = "down"

    status = "ok" if database == "ok" and redis_status == "ok" else "degraded"
    return {
        "status": status,
        "database": database,
        "redis": redis_status,
        "worker": _worker(redis_status == "ok"),
    }


def _worker(redis_up: bool) -> str:
    """ok: the tick of the worker came in the last three minutes. It does not turn the status
    red by itself, so that a web server without a worker (a test, a first start) still starts."""
    if not redis_up:
        return "late"
    try:
        written = get_redis().get(TICK_KEY)
    except (RedisError, OSError):
        return "late"
    if written is None:
        return "late"
    return "ok" if time.time() - float(written) <= WORKER_SECONDS else "late"
