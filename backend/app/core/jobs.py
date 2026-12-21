"""Sending work to the queue. A job carries only a task id (design-v3 section 8)."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from flask import current_app

from app.core.transaction import after_commit

EXECUTE_TASK = "businessos.execute_task"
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
    queue = INTERACTIVE if interactive else BACKGROUND
    after_commit(lambda: _send(task_id, queue))


def _send(task_id: uuid.UUID, queue: str) -> None:
    # One try: if Redis is down the change is saved anyway and the reconciler sends it later
    current_app.extensions["celery"].send_task(
        EXECUTE_TASK, args=[str(task_id)], queue=queue, retry=False
    )
