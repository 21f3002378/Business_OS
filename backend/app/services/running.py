"""Does everything run? (sprint 13). A red or green light with the reasons, from facts only."""

from __future__ import annotations

import contextlib
import time
from datetime import timedelta
from typing import Any

from flask import current_app
from sqlalchemy import func, select, text

from app.extensions import db
from app.models.work import Task
from app.services.tasks import now_utc

TICK_KEY = "bos:tick"
# The tick comes every minute; older than this is red
STALE_SECONDS = 130
READY_TOO_LONG_MINUTES = 10


def note_tick() -> None:
    """Called by the tick. Redis may be away: then the light says so, and the tick goes on."""
    # The tick must never stop because of its own light
    with contextlib.suppress(Exception):
        current_app.extensions["redis"].set(TICK_KEY, str(time.time()), ex=3600)


def look() -> dict[str, Any]:
    problems: list[str] = []
    try:
        db.session.execute(text("SELECT 1"))
        database = True
    except Exception:  # noqa: BLE001
        database, _ = False, problems.append("The database does not answer.")
    age = None
    try:
        written = current_app.extensions["redis"].get(TICK_KEY)
        age = None if written is None else int(time.time() - float(written))
        redis = True
    except Exception:  # noqa: BLE001
        redis = False
        problems.append("Redis does not answer.")
    if redis and (age is None or age > STALE_SECONDS):
        problems.append("The tick has not run for more than two minutes. Is the worker on?")
    now = now_utc()
    stuck = db.session.scalar(
        select(func.count())
        .select_from(Task)
        .where(
            Task.status == "ready",
            Task.updated_at < now - timedelta(minutes=READY_TOO_LONG_MINUTES),
        )
    )
    if stuck:
        problems.append(f"{stuck} pieces of work have been ready for more than 10 minutes.")
    failed = db.session.scalar(
        select(func.count())
        .select_from(Task)
        .where(
            Task.status.in_(("failed", "needs_help")),
            Task.updated_at >= now.replace(hour=0, minute=0),
        )
    )
    return {
        "green": not problems,
        "problems": problems,
        "database": database,
        "redis": redis,
        "seconds_since_tick": age,
        "ready_too_long": stuck,
        "failed_today": failed,
        "last_backup": None,
    }
