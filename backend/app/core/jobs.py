"""Sending work to the queue. A job carries only a task id (design-v3 section 8)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from flask import current_app

from app.core.transaction import after_commit

EXECUTE_TASK = "businessos.execute_task"
# Machine jobs of the media queue: another task name, so no other worker can run them
EXECUTE_MEDIA = "businessos.execute_media"
MEDIA = "media"
INTERACTIVE = "interactive"
BACKGROUND = "background"


# While set, tasks are kept in this list instead of being queued
_KEPT: ContextVar[list[uuid.UUID] | None] = ContextVar("businessos_tasks_kept", default=None)


@contextmanager
def kept_here() -> Iterator[list[uuid.UUID]]:
    """The tasks sent inside are collected, not queued: for a command that runs them itself
    (a sample company being made), so that no worker picks them up."""
    kept: list[uuid.UUID] = []
    token = _KEPT.set(kept)
    try:
        yield kept
    finally:
        _KEPT.reset(token)


def send_task_after_commit(task_id: uuid.UUID, *, interactive: bool = False) -> None:
    """Queue a task once the surrounding transaction has committed, never before."""
    kept = _KEPT.get()
    if kept is not None:
        after_commit(lambda: kept.append(task_id))
        return
    queue = _job_queue(task_id) or (INTERACTIVE if interactive else BACKGROUND)
    after_commit(lambda: _send(task_id, queue))


def _job_queue(task_id: uuid.UUID) -> str | None:
    """A machine job goes to the queue of its own worker, whatever asked for it."""
    from sqlalchemy import select

    from app.engine.tools.jobs import get_job
    from app.extensions import db
    from app.models.work import Task

    kind = db.session.scalar(select(Task.type).where(Task.id == task_id))
    job = get_job(kind.removeprefix("job.")) if kind and kind.startswith("job.") else None
    return job.queue if job else None


def _send(task_id: uuid.UUID, queue: str) -> None:
    # One try: if Redis is down the change is saved anyway and the reconciler sends it later
    name = EXECUTE_MEDIA if queue == MEDIA else EXECUTE_TASK
    current_app.extensions["celery"].send_task(name, args=[str(task_id)], queue=queue, retry=False)
