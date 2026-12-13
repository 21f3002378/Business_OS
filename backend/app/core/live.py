"""Telling open browsers that something changed (design-v3 section 8, decision D63).

A message only says what kind of thing changed in which company, never what it is now: the
page then asks for that, with the rights of whoever is looking. So nothing can be shown twice
or to the wrong person, and a lost message costs nothing, because every new connection starts
with "something changed". Redis carries the messages from the workers to the web processes.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import Callable, Iterator

from flask import current_app
from redis import RedisError
from redis.client import PubSub

from app.core.redis import get_redis
from app.core.transaction import pending

CHANGED = "changed"
PING = "ping"
# A quiet stream shows this often that it is alive. The browser counts on it
PING_SECONDS = 15
# So often it is asked whether this user may still look
CHECK_SECONDS = 60
# Then the browser connects again, which also checks the login again
LONGEST_SECONDS = 30 * 60
BROWSER_RETRY_MS = 3000
# While Redis is down, a change is not held up by asking it again and again
PAUSE_SECONDS = 10

logger = logging.getLogger(__name__)


def _company_channel(company_id: uuid.UUID) -> str:
    return f"businessos:company:{company_id}"


def _user_channel(user_id: int) -> str:
    return f"businessos:user:{user_id}"


# --- Sending ------------------------------------------------------------------------------


class Announcement:
    """One message per company for everything that one transaction changed."""

    def __init__(self) -> None:
        self.changed: dict[uuid.UUID, set[str]] = {}

    def __call__(self) -> None:
        for company_id, what in self.changed.items():
            _publish(_company_channel(company_id), {"what": sorted(what)})


def announce(company_id: uuid.UUID, event_type: str) -> None:
    """Say so once the surrounding transaction is saved. "task.done" is told as "task"."""
    announcement = pending(Announcement)
    if announcement:
        announcement.changed.setdefault(company_id, set()).add(event_type.split(".")[0])


def end_streams_of(user_id: int) -> None:
    """After a logout. Where the user is still logged in, the browser connects again."""
    _publish(_user_channel(user_id), {})


def _publish(channel: str, message: dict) -> None:
    """The change is saved whether or not anybody hears of it."""
    state = current_app.extensions.setdefault("businessos_live", {"silent_until": 0.0})
    if time.monotonic() < state["silent_until"]:
        return
    try:
        get_redis().publish(channel, json.dumps(message))
    except RedisError as error:
        state["silent_until"] = time.monotonic() + PAUSE_SECONDS
        logger.warning("Open pages were not told about a change (%s)", type(error).__name__)


# --- Listening ----------------------------------------------------------------------------


class Stream:
    """What one open page hears, as Server-Sent Events. Ends by itself."""

    def __init__(
        self, company_id: uuid.UUID, user_id: int, may_still_look: Callable[[], bool]
    ) -> None:
        """Listens from here on, so nothing is missed before the first message is read.

        Raises RedisError when nothing can be heard now.
        """
        self._may_still_look = may_still_look
        self._logout = _user_channel(user_id).encode()
        channels = [_company_channel(company_id), _user_channel(user_id)]
        self._pubsub: PubSub = get_redis().pubsub(ignore_subscribe_messages=True)
        try:
            self._pubsub.subscribe(*channels)
            for _ in channels:
                # Redis confirms each one
                self._pubsub.get_message(timeout=2)
        except RedisError:
            self._pubsub.close()
            raise

    def __iter__(self) -> Iterator[str]:
        start = checked = time.monotonic()
        try:
            yield f"retry: {BROWSER_RETRY_MS}\n\n"
            # Whatever happened before this connection
            yield _sse(CHANGED, {"what": []})
            while time.monotonic() - start < LONGEST_SECONDS:
                message = self._pubsub.get_message(timeout=PING_SECONDS)
                if message and message["channel"] == self._logout:
                    return
                if time.monotonic() - checked >= CHECK_SECONDS:
                    if not self._may_still_look():
                        return
                    checked = time.monotonic()
                yield _sse(CHANGED, json.loads(message["data"])) if message else _sse(PING, {})
        except RedisError:
            # The browser tries again, and asks every few seconds until it works
            return
        finally:
            self.close()

    def close(self) -> None:
        self._pubsub.close()


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"
