"""The scrum master's morning list, and what is late (S18-08, S18-09).

Written by code from the records only: late pieces, pieces that wait for a late one, and who is
away today. No model is asked. When nothing is late the list says so.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select

from app.core.scope import scoped
from app.core.task_kinds import TaskContext, TaskKind
from app.extensions import db
from app.models.org import Member
from app.packs.client_work.models import JobPiece
from app.packs.client_work.pieces import is_late, work_status
from app.services.company import attendance
from app.services.company.companies import get_company, today_in

MORNING_LIST = "sm.morning_list"
# Only the work of the team: late invoices are on Money (review 3: it read as "nothing at all")
NOTHING_LATE = "No work of the team is late today."
AWAY = {"absent": "is absent", "leave": "is on leave"}


@dataclass(frozen=True)
class Late:
    piece: JobPiece
    person: str
    days: int


@dataclass(frozen=True)
class Waiting:
    piece: JobPiece
    person: str
    for_piece: JobPiece


def open_pieces(company_id: uuid.UUID) -> tuple[list[JobPiece], dict[uuid.UUID, str]]:
    """The pieces that people were given, and where their work stands."""
    found = list(
        db.session.scalars(
            scoped(JobPiece, company_id)
            .where(JobPiece.status == "given")
            .order_by(JobPiece.due_on, JobPiece.position)
        )
    )
    return found, work_status(company_id, [p.task_id for p in found if p.task_id])


def _names(company_id: uuid.UUID, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    rows = db.session.execute(
        select(Member.id, Member.display_name).where(
            Member.company_id == company_id, Member.id.in_({i for i in ids if i})
        )
    )
    return {member: name for member, name in rows}


def late_work(company_id: uuid.UUID, today: date) -> tuple[list[Late], list[Waiting]]:
    """Pieces past their last day and not done, and the pieces that wait for one of them."""
    found, status = open_pieces(company_id)
    names = _names(company_id, {piece.person_id for piece in found})
    late = [p for p in found if is_late(p, status.get(p.task_id), today)]
    late_ids = {p.id: p for p in late}
    waiting = [
        Waiting(p, names.get(p.person_id, "Nobody"), late_ids[p.after_id])
        for p in found
        if p.after_id in late_ids and status.get(p.task_id) in (None, "given")
    ]
    return (
        [Late(p, names.get(p.person_id, "Nobody"), (today - p.due_on).days) for p in late],
        waiting,
    )


def lines_of(company_id: uuid.UUID, today: date) -> list[str]:
    """What the morning list says, one line each. Every line points to a record."""
    late, waiting = late_work(company_id, today)
    lines = []
    for each in late:
        days = "1 day" if each.days == 1 else f"{each.days} days"
        lines.append(f"{each.person}: “{each.piece.title}” is {days} late.")
    for each in waiting:
        wait = f"waits for “{each.for_piece.title}”, which is late."
        lines.append(f"{each.person}: “{each.piece.title}” {wait}")
    for entry in attendance.away_on(company_id, today):
        lines.append(f"{entry.person.display_name} {AWAY[entry.kind]} today.")
    return lines or [NOTHING_LATE]


def run_morning_list(context: TaskContext) -> dict[str, Any]:
    today = today_in(get_company(context.company_id))
    lines = lines_of(context.company_id, today)
    return {
        "headline": lines[0] if len(lines) == 1 else f"{lines[0]} (and {len(lines) - 1} more)",
        "lines": lines,
        "nothing_late": lines == [NOTHING_LATE],
    }


MORNING_LIST_KIND = TaskKind(key=MORNING_LIST, run=run_morning_list)
