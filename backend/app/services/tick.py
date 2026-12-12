"""The scheduler tick, sent by Celery beat every minute.

Sprint 1 stub: it only counts events the dispatcher has not handled yet. From
sprint 3 it also finds due triggers and retries, expires leases, and re-queues
tasks left ``ready`` too long (design-v3 section 8, rule 7). Plain SQL, no AI.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func, select

from app.extensions import db
from app.models.history import Event


@dataclass(frozen=True)
class TickResult:
    undispatched_events: int


def run_tick() -> TickResult:
    # A system job across all companies, so no company scope here.
    count = db.session.scalar(
        select(func.count()).select_from(Event).where(Event.dispatched_at.is_(None))
    )
    return TickResult(undispatched_events=count or 0)
