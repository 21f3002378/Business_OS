"""Celery jobs of the media worker: the machine jobs of workflows that need media tools.

Started with ``celery -A wsgi.celery_app worker -P solo -Q media -c 1 -n media@%h``. The normal
worker is started with ``-Q interactive,background`` and never takes these (docs/media-machines.md).
"""

from __future__ import annotations

import logging
import threading
import uuid

from celery import shared_task
from celery.signals import worker_ready, worker_shutting_down

from app.core.jobs import EXECUTE_MEDIA, MEDIA
from app.engine.execution import execute_task
from app.engine.tools.media import machines
from app.services.work.tasks import now_utc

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


# --- This machine says every minute that it is here, and what it can do ----------------------

BEAT_SECONDS = 60
_stop = threading.Event()


def _beat(flask_app) -> None:
    while True:
        try:
            with flask_app.app_context():
                row = machines.heartbeat(now_utc())
                logger.info("media machine %s can: %s", row.name, ", ".join(row.can) or "nothing")
        except Exception:  # a failed beat must never stop the worker
            logger.exception("media machine: could not write its row")
        if _stop.wait(BEAT_SECONDS):
            return


@worker_ready.connect
def start_beating(sender=None, **_):
    """Only a worker that takes the media queue is a media machine."""
    queues = {queue.name for queue in sender.task_consumer.queues}
    if MEDIA in queues:
        threading.Thread(
            target=_beat, args=(sender.app.flask_app,), name="media-heartbeat", daemon=True
        ).start()


@worker_shutting_down.connect
def stop_beating(**_):
    _stop.set()
