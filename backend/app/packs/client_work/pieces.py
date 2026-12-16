"""The pieces of a job: who does what, and by when (S18-05).

Dates, people and the pieces themselves are made by code. A model, when it may read the quote,
only proposes the pieces; every one must stand on a line of the quote or on the owner's own
words. Nothing is given to a person before the owner presses "Yes, give the work" (D81, D104).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import func, select

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import list_words
from app.extensions import db
from app.models.org import Member
from app.models.work import Task
from app.packs.client_work.chatting import room_of
from app.packs.client_work.models import JobPiece
from app.packs.client_work.quotes import get_quote
from app.services import chat, people_work
from app.services.companies import get_company, origin_for, today_in
from app.services.people import OPEN_FOR_PEOPLE

MOST_PIECES = 15
LONGEST_TITLE = 120
LONGEST_SKILL = 40
LONGEST_DAYS = 60
# Sunday is not a working day; the company has no calendar of holidays yet
OFF_DAYS = (6,)


@dataclass(frozen=True)
class Wanted:
    """A piece as it is written, by a model or by the owner."""

    title: str
    days: int
    skill: str = ""
    # The number (1 on) of an earlier piece that has to be done first
    after: int | None = None
    source: str = "owner_words"
    person_id: uuid.UUID | None = None


# --- Dates: code ---------------------------------------------------------------------------


def next_working_day(day: date) -> date:
    while day.weekday() in OFF_DAYS:
        day += timedelta(days=1)
    return day


def add_working_days(start: date, days: int) -> date:
    """The day on which ``days`` working days, the first being ``start``, are over."""
    day = next_working_day(start)
    for _ in range(days - 1):
        day = next_working_day(day + timedelta(days=1))
    return day


def plan_dates(days: list[int], after: list[int | None], start: date) -> list[tuple[date, date]]:
    """Start and last day of each piece. A piece starts on the first working day after the one
    it waits for; the others start on ``start`` (or the next working day)."""
    found: list[tuple[date, date]] = []
    for number, count in enumerate(days):
        waits = after[number]
        if waits is not None and not 1 <= waits <= number:
            raise ValidationFailedError(
                f"Piece {number + 1} waits for a piece that does not come before it."
            )
        begins = start if waits is None else found[waits - 1][1] + timedelta(days=1)
        begins = next_working_day(begins)
        found.append((begins, add_working_days(begins, count)))
    return found


# --- People: code ---------------------------------------------------------------------------


def _words(text: str) -> set[str]:
    return {word[:5] for word in list_words(text) if len(word) > 2}


def open_work(company_id: uuid.UUID) -> dict[uuid.UUID, int]:
    """How much open work each person has now."""
    rows = db.session.execute(
        select(Task.assignee_id, func.count())
        .where(
            Task.company_id == company_id,
            Task.type == people_work.TYPE,
            Task.status.in_(OPEN_FOR_PEOPLE),
            Task.assignee_id.is_not(None),
        )
        .group_by(Task.assignee_id)
    )
    return {person: count for person, count in rows}


def propose_people(company_id: uuid.UUID, skills: list[str]) -> list[uuid.UUID | None]:
    """For each piece, the person whose skills or title share a word with what it needs: the one
    with less open work first. Nobody fits: None, and the owner chooses."""
    people = db.session.scalars(
        scoped(Member, company_id).where(Member.kind == "human", Member.status != "retired")
    ).all()
    load = open_work(company_id)
    chosen: list[uuid.UUID | None] = []
    for skill in skills:
        wanted = _words(skill)
        fitting = [
            person
            for person in people
            if wanted and wanted & _words(" ".join([person.title, *map(str, person.skills or [])]))
        ]
        best = min(
            fitting, key=lambda each: (load.get(each.id, 0), each.display_name), default=None
        )
        if best is None:
            chosen.append(None)
            continue
        load[best.id] = load.get(best.id, 0) + 1
        chosen.append(best.id)
    return chosen


# --- The plan -------------------------------------------------------------------------------


def pieces_of(company_id: uuid.UUID, quote_id: uuid.UUID) -> list[JobPiece]:
    return list(
        db.session.scalars(
            scoped(JobPiece, company_id)
            .where(JobPiece.quote_id == quote_id)
            .order_by(JobPiece.position)
        )
    )


def _checked(items: list[Wanted]) -> list[Wanted]:
    if not items:
        raise ValidationFailedError("Write at least one piece.")
    if len(items) > MOST_PIECES:
        raise ValidationFailedError(f"At most {MOST_PIECES} pieces for one job.")
    for item in items:
        if not item.title.strip() or len(item.title.strip()) > LONGEST_TITLE:
            raise ValidationFailedError(
                f"Each piece needs a name of at most {LONGEST_TITLE} letters."
            )
        if len(item.skill.strip()) > LONGEST_SKILL:
            raise ValidationFailedError(f"A skill has at most {LONGEST_SKILL} letters.")
        if not 1 <= item.days <= LONGEST_DAYS:
            raise ValidationFailedError(f"Days: from 1 to {LONGEST_DAYS}.")
    return items


def save_plan(
    company_id: uuid.UUID,
    quote_id: uuid.UUID,
    items: list[Wanted],
    *,
    created_by: str,
    actor: Actor,
) -> list[JobPiece]:
    """Replace the plan of this job. Once a piece is given, the plan is only read."""
    items = _checked(items)
    with transaction():
        quote = get_quote(company_id, quote_id, lock=True)
        if quote.status != "accepted":
            raise AppError("Only a job that the client said yes to has pieces.", status=409)
        old = pieces_of(company_id, quote_id)
        if any(piece.status != "planned" for piece in old):
            raise AppError(
                "Work was given already, so the plan cannot be changed any more.",
                code="pieces_given",
                status=409,
            )
        for piece in old:
            piece.after_id = None
        db.session.flush()
        for piece in old:
            db.session.delete(piece)
        db.session.flush()
        today = today_in(get_company(company_id))
        dates = plan_dates([i.days for i in items], [i.after for i in items], today)
        proposed = propose_people(company_id, [i.skill for i in items])
        origin = origin_for(get_company(company_id), actor)
        made: list[JobPiece] = []
        for number, (item, (starts, due)) in enumerate(zip(items, dates, strict=True), 1):
            piece = JobPiece(
                id=uuid.uuid4(),
                company_id=company_id,
                quote_id=quote_id,
                position=number,
                title=" ".join(item.title.split()),
                skill=" ".join(item.skill.split()),
                person_id=item.person_id or proposed[number - 1],
                days=item.days,
                after_id=made[item.after - 1].id if item.after else None,
                starts_on=starts,
                due_on=due,
                source=item.source,
                created_by=created_by,
                data_origin=origin,
            )
            db.session.add(piece)
            db.session.flush()
            made.append(piece)
        audit(
            company_id,
            "pieces.planned",
            actor=actor,
            target_type="quote",
            target_id=quote_id,
            details={"pieces": len(made), "by": created_by},
        )
    return made


def give(company_id: uuid.UUID, quote_id: uuid.UUID, *, user_id: int) -> list[JobPiece]:
    """The owner said yes: every planned piece becomes work of its person."""
    actor = Actor(kind="user", id=str(user_id))
    with transaction():
        get_quote(company_id, quote_id, lock=True)
        planned = [p for p in pieces_of(company_id, quote_id) if p.status == "planned"]
        if not planned:
            raise AppError("There is nothing to give.", code="nothing_to_give", status=409)
        without = [piece.title for piece in planned if piece.person_id is None]
        if without:
            raise AppError(
                f"Choose who does “{without[0]}” first.",
                code="no_person",
                status=409,
            )
        room = room_of(company_id, quote_id)
        for piece in planned:
            task = people_work.give_work(
                company_id,
                piece.person_id,
                title=piece.title,
                note=_note(piece),
                user_id=user_id,
                due_on=piece.due_on,
            )
            piece.task_id, piece.status = task.id, "given"
            # The job room: the person is in it, and the line about this work belongs there
            task.input = {**task.input, "chat_room": room.key}
            chat.add_to_job_room(company_id, room, piece.person_id)
        audit(
            company_id,
            "pieces.given",
            actor=actor,
            target_type="quote",
            target_id=quote_id,
            details={"pieces": len(planned)},
        )
        emit_event(company_id, "pieces.given", {"quote_id": quote_id, "pieces": len(planned)})
    return planned


def _note(piece: JobPiece) -> str:
    return f"From {piece.starts_on:%d %b} to {piece.due_on:%d %b} ({piece.days} working days)."


def choose_person(
    company_id: uuid.UUID, quote_id: uuid.UUID, piece_id: uuid.UUID, person_id: uuid.UUID | None
) -> JobPiece:
    """The owner changes who does a piece that is only planned."""
    with transaction():
        piece = db.session.scalar(
            scoped(JobPiece, company_id)
            .where(JobPiece.id == piece_id, JobPiece.quote_id == quote_id)
            .with_for_update()
        )
        if piece is None:
            raise AppError("We could not find that piece.", code="piece_not_found", status=404)
        if piece.status != "planned":
            raise AppError("This piece was given already.", code="pieces_given", status=409)
        if person_id is not None:
            person = db.session.scalar(
                scoped(Member, company_id).where(
                    Member.id == person_id, Member.kind == "human", Member.status != "retired"
                )
            )
            if person is None:
                raise ValidationFailedError("Choose a person of your team.")
        piece.person_id = person_id
    return piece


def team(company_id: uuid.UUID) -> list[Member]:
    """The people the owner may choose from."""
    return list(
        db.session.scalars(
            scoped(Member, company_id)
            .where(Member.kind == "human", Member.status != "retired")
            .order_by(Member.sort_order, Member.display_name)
        )
    )


def work_status(company_id: uuid.UUID, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
    rows = db.session.execute(
        select(Task.id, Task.status).where(Task.company_id == company_id, Task.id.in_(task_ids))
    )
    return {task_id: status for task_id, status in rows}


def is_late(piece: JobPiece, work: str | None, today: date) -> bool:
    """Past its last day and not done (S18-09)."""
    finished = piece.status == "done" or work in ("done", "cancelled")
    return bool(piece.due_on and piece.due_on < today and not finished)
