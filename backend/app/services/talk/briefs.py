"""The morning brief: what it is written from, and the one of today (decision D51)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.core.money import format_money
from app.core.scope import scoped
from app.core.task_kinds import private_kinds
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.org import AT_WORK, Member
from app.models.work import Task, Trigger
from app.services.company.companies import today_in
from app.services.talk.overview import KeyNumberResult, key_numbers
from app.services.work import task_history
from app.services.work.approvals import done_and_told

MORNING_BRIEF = "org.morning_brief"
# More lines than this nobody reads in the morning; the number of all is always told
MOST_LINES = 5


@dataclass(frozen=True)
class Line:
    """Something that waits or is done, and who says it."""

    task_id: uuid.UUID
    who: str
    text: str


@dataclass(frozen=True)
class Morning:
    """Everything a brief may say, from the records."""

    day: date
    currency: str
    waiting: list[Line]
    done: list[Line]
    # Done without asking, as a rule of the owner allows, and not seen by the owner yet
    told: list[Line]
    numbers: list[KeyNumberResult]

    def value(self, number: KeyNumberResult) -> str:
        if number.unit == "money":
            return format_money(number.value, self.currency)
        if number.unit == "days":
            return f"{number.value} {'day' if number.value == 1 else 'days'}"
        return str(number.value)


def look_at_morning(company: Company) -> Morning:
    names = dict(
        db.session.execute(
            select(Member.id, Member.display_name).where(Member.company_id == company.id)
        ).all()
    )

    def lines(tasks: list[Task], text) -> list[Line]:
        return [Line(t.id, names.get(t.assignee_id, "Somebody"), text(t)) for t in tasks]

    waiting = task_history.list_tasks(company.id, view="needs_you", limit=100).items
    asked = {
        approval.task_id: approval.summary
        for approval in db.session.scalars(
            scoped(Approval, company.id).where(Approval.status == "pending")
        )
    }
    today = today_in(company)
    yesterday = datetime.combine(
        today - timedelta(days=1), time(), tzinfo=ZoneInfo(company.timezone)
    )
    told = done_and_told(company.id)
    done = db.session.scalars(
        scoped(Task, company.id)
        .where(
            Task.status == "done",
            Task.type.not_in([MORNING_BRIEF, *private_kinds()]),
            # What colleagues found for a bigger task stands in that one
            Task.parent_id.is_(None),
            Task.updated_at >= yesterday,
            # Told on its own, not twice
            Task.id.not_in([each.task_id for each in told]),
        )
        .order_by(Task.updated_at.desc(), Task.id)
    ).all()
    return Morning(
        day=today,
        currency=company.currency,
        waiting=lines(
            waiting,
            lambda t: asked.get(t.id) or f"{t.title} needs your help. {t.status_reason or ''}",
        ),
        done=lines(done, lambda t: (t.result or {}).get("headline") or f"{t.title} is done."),
        told=[
            Line(each.task_id, names.get(each.requested_by_id, "Somebody"), done_words(each))
            for each in told
        ],
        numbers=[n for n in key_numbers(company, with_money=True) if n.value is not None],
    )


def done_words(approval: Approval) -> str:
    return (approval.outcome or {}).get("headline") or approval.summary


def todays_brief(company: Company) -> Task | None:
    """The newest one of today. Yesterday's news is not shown as today's."""
    return db.session.scalars(
        scoped(Task, company.id)
        .where(
            Task.type == MORNING_BRIEF,
            Task.status == "done",
            Task.result["day"].astext == today_in(company).isoformat(),
        )
        .order_by(Task.updated_at.desc())
        .limit(1)
    ).first()


def next_brief_at(company: Company) -> datetime | None:
    """None for a company where nobody writes one."""
    writer = scoped(Trigger, company.id).where(
        Trigger.enabled,
        Trigger.kind == "schedule",
        Trigger.target["task_type"].astext == MORNING_BRIEF,
    )
    trigger = db.session.scalars(writer).first()
    if trigger is None:
        return None
    member = db.session.get(Member, uuid.UUID(trigger.target["member_id"]))
    return trigger.next_run_at if member and member.status in AT_WORK else None
