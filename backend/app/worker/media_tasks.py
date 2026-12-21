"""Celery jobs of the media worker: the machine jobs of workflows that need media tools.

Started with ``celery -A wsgi.celery_app worker -P solo -Q media -c 1 -n media@%h``. The normal
worker is started with ``-Q interactive,background`` and never takes these (docs/media-machines.md).
"""

from __future__ import annotations

import logging
import uuid

from celery import shared_task

from app.core.jobs import EXECUTE_MEDIA
from app.engine.execution import execute_task

logger = logging.getLogger(__name__)

# A video can take a long time on a weak machine: four hours at most for one job
MEDIA_TIME_LIMIT = 4 * 60 * 60


@shared_task(
    name=EXECUTE_MEDIA,
    ignore_result=True,
    time_limit=MEDIA_TIME_LIMIT,
    soft_time_limit=MEDIA_TIME_LIMIT - 60,
)
def execute_media(task_id: str) -> str:
    """Run one job part that needs this kind of machine. Safe to deliver more than once."""
    outcome = execute_task(uuid.UUID(task_id))
    logger.info("media task %s: %s", task_id, outcome)
    return outcome
