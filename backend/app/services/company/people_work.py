"""Work for people: given, started, handed in, accepted or sent back (sprint 12).

This work never goes to an AI: its status is never "ready", so no worker can take it
(``claim_task`` takes only "ready"). Only people press the buttons: the person does the work,
the owner or somebody above them checks it. Nothing here is decided by an AI or by a sentence.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError, ForbiddenError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import shortened
from app.extensions import db
from app.models.company import Membership
from app.models.org import Member
from app.models.work import Task
from app.services.company.companies import get_company, origin_for
from app.services.company.people import OPEN_FOR_PEOPLE, get_person
from app.services.work.tasks import now_utc

TYPE = "person.work"
LONGEST_TITLE = 200
LONGEST_NOTE = 1000
MOST_NOTES = 50
STEPS = ("start", "hand_in", "accept", "send_back", "take_back")
# The step, who may press it, and the states it starts from
RULES = {
    "start": ("person", ("given", "sent_back"), "started"),
    "hand_in": ("person", ("given", "started", "sent_back"), "handed_in"),
    "accept": ("above", ("handed_in",), "done"),
    "send_back": ("above", ("handed_in",), "sent_back"),
    "take_back": ("above", OPEN_FOR_PEOPLE, "cancelled"),
}


@dataclass(frozen=True)
class WorkItem:
    task: Task
    person: Member
    notes: list[dict[str, Any]]


def _clean(text: str | None, longest: int) -> str:
    return shortened((text or "").replace("\x00", ""), longest)


def _is_owner(company_id: uuid.UUID, user_id: int) -> bool:
    return (
        db.session.scalar(
            select(Membership.id).where(
                Membership.company_id == company_id,
                Membership.user_id == user_id,
                Membership.role == "owner",
            )
        )
        is not None
    )


def may_do_as_person(company_id: uuid.UUID, user_id: int, person: Member) -> bool:
    """The person with a login. A post nobody has yet (no login) is done by the owner: "you do
    this now" (S14-18)."""
    if person.user_id is not None:
        return person.user_id == user_id
    return _is_owner(company_id, user_id)


def is_above(company_id: uuid.UUID, user_id: int, person: Member) -> bool:
    """The owner, or somebody higher in the chart than the person who has this login."""
    if _is_owner(company_id, user_id):
        return True
    seen: set[uuid.UUID] = set()
    here = person.reports_to_id
    while here is not None and here not in seen:
        seen.add(here)
        boss = db.session.scalars(scoped(Member, company_id).where(Member.id == here)).one()
        if boss.user_id == user_id and boss.status != "retired":
            return True
        here = boss.reports_to_id
    return False


def member_of(company_id: uuid.UUID, user_id: int) -> Member | None:
    return db.session.scalars(
        scoped(Member, company_id).where(
            Member.user_id == user_id, Member.kind == "human", Member.status != "retired"
        )
    ).first()


def give_work(
    company_id: uuid.UUID,
    person_id: uuid.UUID,
    *,
    title: str,
    note: str | None,
    user_id: int,
    due_on: date | None = None,
) -> Task:
    title = _clean(" ".join(title.split()), LONGEST_TITLE)
    if not title:
        raise ValidationFailedError("Say what the work is.")
    with transaction():
        person = get_person(company_id, person_id)
        if person.status == "retired":
            raise AppError("This person has left.", code="person_left", status=409)
        if not is_above(company_id, user_id, person):
            raise ForbiddenError("Only the owner or the boss of this person can give work.")
        company = get_company(company_id)
        actor = Actor(kind="user", id=str(user_id))
        task = Task(
            id=uuid.uuid4(),
            company_id=company_id,
            type=TYPE,
            title=title,
            assignee_id=person.id,
            created_by_kind="user",
            created_by_id=str(user_id),
            status="given",
            input={"notes": _notes([], "given", note, user_id)}
            | ({"due_on": due_on.isoformat()} if due_on else {}),
            data_origin=origin_for(company, actor),
        )
        db.session.add(task)
        db.session.flush()
        _record(company_id, "work.given", task, person, actor)
    return task


def _notes(old: list[dict], step: str, text: str | None, user_id: int) -> list[dict]:
    words = _clean(text, LONGEST_NOTE)
    if not words and step != "given":
        return old
    entry = {"step": step, "by_user": user_id, "at": now_utc().isoformat(), "text": words}
    return [*old, entry][-MOST_NOTES:]


def last_note(task: Task) -> dict[str, str] | None:
    """The newest words that somebody wrote about this work of a person."""
    if task.type != TYPE:
        return None
    for note in reversed(task.input.get("notes", [])):
        if note.get("text"):
            return {"step": note["step"], "text": note["text"]}
    return None


def _record(
    company_id, action, task: Task, person: Member, actor: Actor, hours: Decimal | None = None
) -> None:
    details = {"task_id": task.id, "person": person.display_name, "title": task.title}
    if hours is not None:
        details["hours"] = float(hours)
    audit(company_id, action, actor=actor, target_type="task", target_id=task.id, details=details)
    emit_event(company_id, action, details)


_LINK = re.compile(r"^https?://\S+$", re.IGNORECASE)
# The hours a person writes at hand-in: from a quarter of an hour, in steps of a quarter (S44-03)
LEAST_HOURS, MOST_HOURS, HOUR_STEP = Decimal("0.25"), Decimal("200"), Decimal("0.25")
HOURS_WORDS = "Write the hours as a number from 0.25 to 200, for example 2.5."


def clean_hours(value: object) -> Decimal | None:
    """The hours written at hand-in, or None when none were written."""
    if value is None or value == "":
        return None
    try:
        hours = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationFailedError(HOURS_WORDS) from None
    if not hours.is_finite() or not LEAST_HOURS <= hours <= MOST_HOURS or hours % HOUR_STEP:
        raise ValidationFailedError(HOURS_WORDS)
    return hours


def take_step(
    company_id: uuid.UUID,
    task_id: uuid.UUID,
    step: str,
    *,
    user_id: int,
    note: str | None = None,
    link: str | None = None,
    hours: float | Decimal | None = None,
) -> Task:
    if step not in RULES:
        raise NotFoundError("There is no such step.", code="no_such_step")
    who, starts, goal = RULES[step]
    with transaction():
        task = db.session.scalars(
            scoped(Task, company_id).where(Task.id == task_id, Task.type == TYPE).with_for_update()
        ).one_or_none()
        if task is None or task.assignee_id is None:
            raise NotFoundError("We could not find that work.", code="work_not_found")
        person = db.session.get_one(Member, task.assignee_id)
        if who == "person":
            if not may_do_as_person(company_id, user_id, person):
                raise ForbiddenError("Only the person who has this work can do this.")
        elif not is_above(company_id, user_id, person) or (
            person.user_id == user_id and not _is_owner(company_id, user_id)
        ):
            # Nobody accepts their own work, except the owner who is the whole company
            raise ForbiddenError("Only the owner or somebody above can do this.")
        if task.status not in starts:
            raise AppError(
                "This work is not at the step where that can be done.",
                code="wrong_step",
                status=409,
            )
        written = clean_hours(hours)
        if written is not None and step != "hand_in":
            raise ValidationFailedError("Hours are written when the work is handed in.")
        if step == "send_back" and not _clean(note, LONGEST_NOTE):
            raise ValidationFailedError("Say what is to be done better.")
        link = (link or "").strip()
        if link and (step != "hand_in" or not _LINK.match(link)):
            raise ValidationFailedError("Give the link as a web address that starts with http.")
        task.status = goal
        task.input = {
            **task.input,
            "notes": _notes(task.input.get("notes", []), step, note, user_id),
            **({"link": link} if link else {}),
            # What is written at each hand-in is added: work sent back and handed in again
            **(
                {"hours": float(Decimal(str(task.input.get("hours") or 0)) + written)}
                if written is not None
                else {}
            ),
        }
        if goal in ("done", "cancelled"):
            task.output = {"finished_by_user": user_id}
        _record(
            company_id,
            f"work.{step}",
            task,
            person,
            Actor(kind="user", id=str(user_id)),
            hours=written,
        )
    return task


def work_of(company_id: uuid.UUID, person_id: uuid.UUID) -> list[WorkItem]:
    """The open work of a person, oldest first, and the last few finished."""
    person = db.session.get_one(Member, person_id)
    tasks = db.session.scalars(
        scoped(Task, company_id)
        .where(Task.type == TYPE, Task.assignee_id == person_id)
        .order_by(Task.created_at.desc())
        .limit(100)
    ).all()
    return [WorkItem(task, person, list(task.input.get("notes", []))) for task in tasks]


def to_check(company_id: uuid.UUID, user_id: int) -> list[WorkItem]:
    """Work handed in by people that this user is above, to accept or send back."""
    rows = db.session.scalars(
        scoped(Task, company_id)
        .where(Task.type == TYPE, Task.status == "handed_in")
        .order_by(Task.updated_at)
    ).all()
    items = []
    for task in rows:
        person = db.session.get_one(Member, task.assignee_id)
        if is_above(company_id, user_id, person):
            items.append(WorkItem(task, person, list(task.input.get("notes", []))))
    return items
