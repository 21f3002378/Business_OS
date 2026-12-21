"""The scheduler tick, sent by Celery beat every minute. Plain SQL, no AI.

It turns due schedules into events, handles new events, wakes tasks whose waiting time is
over, recovers tasks whose worker disappeared, and sends jobs again that Redis may have
lost (design-v3 section 8, rule 7). Two ticks at once are harmless: rows that one of them
is working on are skipped by the other.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.engine import dispatcher, running
from app.services.work import approvals, credits, tasks

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TickResult:
    schedules: int
    events: int
    created: int
    retried: int
    recovered: int
    resumed: int
    resent: int
    expired: int
    given_back: int = 0
    woken: int = 0
    daily: int = 0
    reminded: int = 0
    defaulted: int = 0


def run_tick(now: datetime | None = None) -> TickResult:
    now = now or tasks.now_utc()
    running.note_tick()
    schedules = _part(dispatcher.emit_due_schedules, now, 0)
    events, created = _part(dispatcher.dispatch_events, now, (0, 0))
    return TickResult(
        schedules=schedules,
        events=events,
        created=created,
        retried=_part(tasks.wake_due_retries, now, 0),
        recovered=_part(tasks.recover_lost_tasks, now, 0),
        resumed=_part(tasks.resume_waiting_tasks, now, 0),
        resent=_part(tasks.resend_stale_tasks, now, 0),
        expired=_part(approvals.close_unanswered, now, 0),
        given_back=_part(lambda _now: credits.give_back_ended(), now, 0),
        woken=_part(lambda _now: credits.wake_all_waiting(), now, 0),
        daily=_part(run_daily_of_packs, now, 0),
        reminded=_part(tasks.remind_waits, now, 0),
        defaulted=_part(tasks.default_waits, now, 0),
    )


def run_daily_of_packs(now: datetime) -> int:
    """What the packs look for each day (bills that repeat, quotes nobody answered). One
    company's fault does not stop the others."""
    from sqlalchemy import select

    from app.engine.packs import enabled_packs, registered_packs
    from app.extensions import db
    from app.models.company import Company
    from app.services.company.companies import today_in

    packs = registered_packs()
    done = 0
    from app.services.company.companies import tick_may_touch

    for company in db.session.scalars(select(Company).where(tick_may_touch(Company.id))):
        company_id, today = company.id, today_in(company)
        for key in enabled_packs(company_id):
            for handler in packs[key].daily if key in packs else ():
                try:
                    handler(company_id, today)
                    done += 1
                except Exception:
                    db.session.rollback()
                    logger.exception("daily %s of %s failed", handler.__name__, key)
    return done


def _part(work: Callable[[datetime], Any], now: datetime, nothing: Any) -> Any:
    """One broken part must not stop the others, above all the recovery of lost tasks."""
    try:
        return work(now)
    except Exception:
        logger.exception("tick: %s failed", work.__name__)
        return nothing
