"""Wrong passwords lock a login for a while (S14-09).

Five wrong passwords for one e-mail, or twenty from one address, in 15 minutes lock the login
for 15 minutes. The answer does not say whether the e-mail exists: an unknown e-mail counts
like a known one. A right password clears the count of its e-mail. The counters live in Redis;
when Redis is away the login is not blocked (the rest of the app would not work either).
"""

from __future__ import annotations

import hashlib
import logging

import redis
from flask import Flask, Response, request, session
from flask_login import user_logged_in

from app.core.errors import error_response
from app.core.redis import get_redis

MOST_WRONG_FOR_EMAIL = 5
MOST_WRONG_FOR_ADDRESS = 20
WINDOW_SECONDS = 900
SESSION_DAYS = 14
MESSAGE = "Too many tries. Please wait 15 minutes and try again."

log = logging.getLogger(__name__)


def _is_login() -> bool:
    return request.endpoint == "security.login" and request.method == "POST"


def _keys() -> tuple[str, str]:
    body = request.get_json(silent=True)
    email = str(body.get("email", "") if isinstance(body, dict) else "").strip().casefold()
    # Not the plain e-mail in Redis, and no way to list who was tried
    digest = hashlib.sha256(email.encode()).hexdigest()[:24]
    return f"bos:login:email:{digest}", f"bos:login:ip:{request.remote_addr or '-'}"


def is_locked(email_key: str, address_key: str, client: redis.Redis) -> bool:
    return (
        int(client.get(email_key) or 0) >= MOST_WRONG_FOR_EMAIL
        or int(client.get(address_key) or 0) >= MOST_WRONG_FOR_ADDRESS
    )


def _count(client: redis.Redis, key: str) -> None:
    if client.incr(key) == 1:
        client.expire(key, WINDOW_SECONDS)


def _before() -> Response | None:
    if not _is_login():
        return None
    try:
        if is_locked(*_keys(), get_redis()):
            return error_response("login_locked", MESSAGE, 429)
    except redis.RedisError:
        log.warning("The login guard could not reach Redis")
    return None


def _after(response: Response) -> Response:
    if not _is_login() or response.status_code == 429:
        return response
    try:
        client = get_redis()
        email_key, address_key = _keys()
        if response.status_code == 200:
            client.set(email_key, 0, ex=1)
        elif response.status_code in (400, 401):
            _count(client, email_key)
            _count(client, address_key)
    except redis.RedisError:
        log.warning("The login guard could not reach Redis")
    return response


def _stay_14_days(app: Flask, user: object, **more: object) -> None:
    session.permanent = True


def init_login_guard(app: Flask) -> None:
    app.before_request(_before)
    app.after_request(_after)
    user_logged_in.connect(_stay_14_days, app)
