"""Celery jobs. Each one is a thin shell around a service."""

from __future__ import annotations

import logging
import uuid

from celery import shared_task

from app.core.jobs import EXECUTE_TASK
from app.services import notices
from app.services.execution import execute_task
from app.services.notices import SEND_NOTICE
from app.services.tick import run_tick

logger = logging.getLogger(__name__)


@shared_task(name="businessos.tick", ignore_result=True)
def tick() -> None:
    """Sent by Celery beat every minute."""
    result = run_tick()
    logger.info(
        "tick: %d schedules due, %d events handled, %d tasks created, "
        "%d retried, %d recovered, %d resumed, %d sent again, %d closed unanswered",
        result.schedules,
        result.events,
        result.created,
        result.retried,
        result.recovered,
        result.resumed,
        result.resent,
        result.expired,
    )


@shared_task(name=EXECUTE_TASK, ignore_result=True)
def execute(task_id: str) -> str:
    """Run the employee the task belongs to. Safe to deliver more than once."""
    outcome = execute_task(uuid.UUID(task_id))
    logger.info("task %s: %s", task_id, outcome)
    return outcome


@shared_task(name=SEND_NOTICE, ignore_result=True)
def send_notice(company_id: str) -> int:
    """A notice on the phone: something waits for the owner."""
    sent = notices.send_notice(uuid.UUID(company_id))
    logger.info("notice for company %s: %d sent", company_id, sent)
    return sent
