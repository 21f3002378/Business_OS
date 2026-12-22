"""A limit for making logins (sprint 22).

Registration is open to anybody while the admin has switched it on, so one address may make
five logins an hour and the whole app fifty a day. Only logins that were really made count.
The counters live in Redis; when Redis is away nobody is stopped, as with the login guard.
"""

from __future__ import annotations

import logging

import redis
from flask import Flask, Response, request

from app.core.errors import error_response
from app.core.redis import get_redis

MOST_FOR_ADDRESS = 5
ADDRESS_SECONDS = 3600
MOST_A_DAY = 50
DAY_SECONDS = 86400
MESSAGE = "Too many new logins from here. Please try again in an hour."
DAY_MESSAGE = "Too many new logins today. Please try again tomorrow."

# Under the prefix of the login guard, so tests clear both the same way
DAY_KEY = "bos:login:register:day"

log = logging.getLogger(__name__)


def _address_key() -> str:
    return f"bos:login:register:ip:{request.remote_addr or '-'}"


def _is_register() -> bool:
    return request.method == "POST" and request.path == "/api/v1/register"


def _count(client: redis.Redis, key: str, seconds: int) -> None:
    if client.incr(key) == 1:
        client.expire(key, seconds)


def _before() -> Response | None:
    if not _is_register():
        return None
    try:
        client = get_redis()
        if int(client.get(_address_key()) or 0) >= MOST_FOR_ADDRESS:
            return error_response("too_many_logins", MESSAGE, 429)
        if int(client.get(DAY_KEY) or 0) >= MOST_A_DAY:
            return error_response("too_many_logins", DAY_MESSAGE, 429)
    except redis.RedisError:
        log.warning("The registration guard could not reach Redis")
    return None


def _after(response: Response) -> Response:
    if not _is_register() or response.status_code != 200:
        return response
    try:
        client = get_redis()
        _count(client, _address_key(), ADDRESS_SECONDS)
        _count(client, DAY_KEY, DAY_SECONDS)
    except redis.RedisError:
        log.warning("The registration guard could not reach Redis")
    return response


def init_register_guard(app: Flask) -> None:
    app.before_request(_before)
    app.after_request(_after)
