"""Redis client for the web process (health check now, live updates from sprint 6)."""

from __future__ import annotations

import redis
from flask import current_app


def get_redis() -> redis.Redis:
    """One client per app, created on first use with short timeouts."""
    client = current_app.extensions.get("redis")
    if client is None:
        client = redis.Redis.from_url(
            current_app.config["REDIS_URL"],
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        current_app.extensions["redis"] = client
    return client
