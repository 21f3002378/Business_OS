"""Sending work to the queue. A job carries only a task id (design-v3 section 8)."""

from __future__ import annotations

import uuid

from flask import current_app

from app.core.transaction import after_commit

EXECUTE_TASK = "businessos.execute_task"
INTERACTIVE = "interactive"
BACKGROUND = "background"


def send_task_after_commit(task_id: uuid.UUID, *, interactive: bool = False) -> None:
    """Queue a task once the surrounding transaction has committed, never before."""
    queue = INTERACTIVE if interactive else BACKGROUND
    after_commit(lambda: _send(task_id, queue))


def _send(task_id: uuid.UUID, queue: str) -> None:
    # One try: if Redis is down the change is saved anyway and the reconciler sends it later
    current_app.extensions["celery"].send_task(
        EXECUTE_TASK, args=[str(task_id)], queue=queue, retry=False
    )
