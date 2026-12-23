"""Schedules and event rules, and the dispatcher that turns them into tasks.

Plain code and SQL, no AI. A due schedule only writes a ``schedule.due`` event; the
dispatcher then treats it like any other event (design-v3 section 6).
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from cronsim import CronSim
from sqlalchemy import select

from app.core.history import Actor, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import (
    SCHEDULE_DUE,
    EmployeeSpecDoc,
    EventSubscription,
    Schedule,
)
from app.engine.packs import enabled_packs, registered_packs
from app.engine.workflows import about_from_event, start_workflow, workflow_of
from app.extensions import db
from app.models.company import Company
from app.models.history import Event
from app.models.org import AT_WORK, Member
from app.models.work import Task, Trigger
from app.services.company.companies import being_made, get_company
from app.services.work import tasks
from app.services.work.tasks import create_task, now_utc

logger = logging.getLogger(__name__)

# Events handled in one tick; the rest wait a minute
MAX_EVENTS = 500


def next_due(cron: str, timezone: str, after: datetime) -> datetime:
    """The first moment after ``after`` that fits the rule, in the company's time zone."""
    return next(CronSim(cron, after.astimezone(ZoneInfo(timezone)))).astimezone(UTC)


# Set on a rule that the owner switched off under "What runs by itself"
OFF_BY_OWNER = "off_by_owner"


def install_triggers(
    company: Company, member_id: uuid.UUID, spec: EmployeeSpecDoc, *, data_origin: str
) -> None:
    """Give an employee the schedules and event rules of its job description."""

    def add(rule: Schedule | EventSubscription, target: dict[str, Any], **columns: Any) -> None:
        about = {
            "member_id": str(member_id),
            "task_type": rule.task_type,
            "title": spec.task_type(rule.task_type).title,
            "label": rule.label,
        }
        key = f"{spec.role}.{rule.key}"
        old = db.session.scalar(scoped(Trigger, company.id).where(Trigger.key == key))
        if old is not None and old.target.get(OFF_BY_OWNER):
            # What the owner switched off stays off, also with a new job description
            about[OFF_BY_OWNER] = True
            columns["enabled"] = False
        if old is not None and not old.enabled:
            # The same post again after somebody left: the old rule stays as history
            old.key = f"{key}~{old.id.hex[:8]}"
            db.session.flush()
        db.session.add(
            Trigger(
                company_id=company.id,
                key=key,
                action="create_task",
                target=about | target,
                data_origin=data_origin,
                **columns,
            )
        )

    with transaction():
        for rule in spec.schedules:
            due = next_due(rule.cron, company.timezone, now_utc())
            add(rule, {}, kind="schedule", cron=rule.cron, next_run_at=due)
        for rule in spec.event_subscriptions:
            target = {"once_per": rule.once_per} if rule.once_per else {}
            add(rule, target, kind="event", event_type=rule.event_type, filter=rule.filter)


def restart_schedules(company: Company) -> None:
    """The company was archived: go on from now, without doing what it missed."""
    rules = scoped(Trigger, company.id).where(Trigger.kind == "schedule")
    for rule in db.session.scalars(rules):
        rule.next_run_at = next_due(rule.cron, company.timezone, now_utc())


def emit_due_schedules(now: datetime) -> int:
    """Write one ``schedule.due`` event per due schedule, however often it was missed."""
    with transaction():
        due = db.session.execute(
            select(Trigger, Company.timezone)
            .join(Company, Company.id == Trigger.company_id)
            .where(Trigger.enabled, Trigger.kind == "schedule", Trigger.next_run_at <= now)
            .where(Company.archived_at.is_(None))
            # Another tick that overlaps this one skips the same rows
            .with_for_update(of=Trigger, skip_locked=True)
            .execution_options(populate_existing=True)
        ).all()
        for trigger, timezone in due:
            emit_event(
                trigger.company_id,
                SCHEDULE_DUE,
                {"trigger_id": trigger.id, "due_at": trigger.next_run_at},
            )
            trigger.next_run_at = next_due(trigger.cron, timezone, now)
    return len(due)


def dispatch_events(
    now: datetime, *, limit: int = MAX_EVENTS, company_id: uuid.UUID | None = None
) -> tuple[int, int]:
    """Handle new events in order. Returns how many, and how many tasks they created.

    Each event has its own transaction, so one that fails does not hold up the others;
    it stays in the outbox and is tried again at the next tick. The tick passes over a
    sample that is still being made; the command that makes it gives ``company_id``.
    """
    only = Event.company_id == company_id if company_id else Event.company_id.not_in(being_made())
    handled = created = 0
    failed: list[uuid.UUID] = []
    while handled + len(failed) < limit:
        event_id = None
        try:
            with transaction():
                event = db.session.scalar(
                    select(Event)
                    .where(Event.dispatched_at.is_(None), Event.id.not_in(failed), only)
                    .order_by(Event.seq)
                    .limit(1)
                    .with_for_update(skip_locked=True)
                    .execution_options(populate_existing=True)
                )
                if event is None:
                    break
                event_id = event.id
                new_tasks = _react(event)
                event.dispatched_at = now
        except Exception:
            if event_id is None:
                raise
            logger.exception("event %s could not be handled", event_id)
            failed.append(event_id)
        else:
            handled += 1
            created += new_tasks
    return handled, created


def _write_chat_line(event: Event) -> None:
    """The chat gets its lines from saved events. A fault here never stops the dispatcher."""
    from app.services.talk import chat

    try:
        with db.session.begin_nested():
            chat.from_event(event)
    except Exception:
        logger.exception("the chat could not use event %s", event.id)


def _react(event: Event) -> int:
    _write_chat_line(event)
    packs = registered_packs()
    for key in enabled_packs(event.company_id):
        handler = packs[key].event_handlers.get(event.type) if key in packs else None
        if handler:
            handler(event)

    if get_company(event.company_id).archived_at is not None:
        return 0
    _end_waits(event)
    query = scoped(Trigger, event.company_id).where(Trigger.enabled)
    if event.type == SCHEDULE_DUE:
        query = query.where(Trigger.id == uuid.UUID(event.payload["trigger_id"]))
    else:
        query = query.where(Trigger.kind == "event", Trigger.event_type == event.type)
    return sum(
        _fire(trigger, event)
        for trigger in db.session.scalars(query.order_by(Trigger.key)).all()
        if trigger.filter.items() <= event.payload.items()
    )


def _end_waits(event: Event) -> None:
    """A part that waits for this kind of event about the same subject is done (S36-03).

    The subject is a field of the payload and its value: "order_id=7". A wait never ends for an
    event about something else. Ending a wait is safe to repeat, so a retried event does no harm.
    """
    subjects = [
        f"{name}={value}"
        for name, value in event.payload.items()
        if isinstance(value, str | int) and not isinstance(value, bool)
    ]
    if not subjects:
        return
    waiting = db.session.scalars(
        select(Task.id).where(
            Task.company_id == event.company_id,
            Task.status == "waiting",
            Task.wait_event == event.type,
            Task.wait_subject.in_(subjects),
        )
    ).all()
    for task_id in waiting:
        tasks.end_wait(
            event.company_id,
            task_id,
            {**event.payload, "event_id": str(event.id)},
            actor=Actor.system(),
        )


def _fire(trigger: Trigger, event: Event) -> bool:
    """Create the trigger's task or start its workflow, once per occasion."""
    target = trigger.target
    member = db.session.scalar(
        scoped(Member, trigger.company_id).where(Member.id == uuid.UUID(target["member_id"]))
    )
    # Paused and retired employees skip their schedules and events
    if member is None or member.status not in AT_WORK:
        return False

    if event.type == SCHEDULE_DUE:
        occasion = event.payload["due_at"]
    elif target.get("once_per") == "day":
        company = get_company(trigger.company_id)
        occasion = event.occurred_at.astimezone(ZoneInfo(company.timezone)).date().isoformat()
    else:
        occasion = str(event.id)
    if trigger.action == "start_playbook":
        key = workflow_of(target)
        _, created = start_workflow(
            trigger.company_id,
            key,
            actor=Actor.system(),
            because=target["label"],
            event=event.payload,
            idempotency_key=f"trigger:{trigger.key}:{occasion}",
            about=about_from_event(trigger.company_id, key, trigger.key, event.payload),
        )
        return created
    # A deadline the event carries, for example when a permit expires
    due_at = event.payload.get(target.get("due_at_field", ""))
    _, created = create_task(
        trigger.company_id,
        type=target["task_type"],
        title=target["title"],
        member=member,
        actor=Actor.system(),
        input={"because": target.get("label") or event.type, "event": event.payload},
        idempotency_key=f"trigger:{trigger.key}:{occasion}",
        priority=target.get("priority", 0),
        due_at=datetime.fromisoformat(due_at) if due_at else None,
    )
    return created
