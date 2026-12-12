"""Celery jobs. Each one is a thin shell around a service."""

from __future__ import annotations

import logging

from celery import shared_task

from app.services.tick import run_tick

logger = logging.getLogger(__name__)


@shared_task(name="businessos.tick", ignore_result=True)
def tick() -> int:
    """Sent by Celery beat every minute. Sprint 1: counts undispatched events."""
    result = run_tick()
    logger.info("tick: %d undispatched events", result.undispatched_events)
    return result.undispatched_events
