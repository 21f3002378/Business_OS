"""Health of the services the web process depends on."""

from __future__ import annotations

import logging

from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.redis import get_redis
from app.extensions import db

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
    return {"status": status, "database": database, "redis": redis_status}
