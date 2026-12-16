"""Present and absent: each person enters their own day; the one above corrects it (S18-07).

A day can be set for today and for the 7 days before. A change by somebody else than the
person is kept in the history with the words before and after. Nothing is counted or paid from
this: it is only what the scrum master and the lists tell.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select

from app.core.errors import ForbiddenError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import shortened
from app.extensions import db
from app.models.attendance import ATTENDANCE_KINDS, AttendanceDay
from app.models.org import Member
from app.services import people_work
from app.services.companies import get_company, origin_for, today_in
from app.services.people import get_person

DAYS_BACK = 7
LONGEST_NOTE = 200


@dataclass(frozen=True)
class Entry:
    person: Member
    kind: str | None
    note: str


def set_day(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    day: date,
    kind: str,
    note: str | None,
    *,
    user_id: int,
) -> AttendanceDay:
    if kind not in ATTENDANCE_KINDS:
        raise ValidationFailedError("Choose present, absent, half day or leave.")
    with transaction():
        person = get_person(company_id, member_id)
        today = today_in(get_company(company_id))
        if day > today or day < today - timedelta(days=DAYS_BACK):
            raise ValidationFailedError(f"A day can be set for today and {DAYS_BACK} days back.")
        mine = people_work.may_do_as_person(company_id, user_id, person)
        above = people_work.is_above(company_id, user_id, person)
        if not mine and not above:
            raise ForbiddenError("Only the person, or the owner or somebody above, can set this.")
        row = db.session.scalar(
            scoped(AttendanceDay, company_id)
            .where(AttendanceDay.member_id == member_id, AttendanceDay.day == day)
            .with_for_update()
        )
        before = (row.kind, row.note) if row else None
        words = shortened((note or "").replace("\x00", "").strip(), LONGEST_NOTE)
        if row is None:
            row = AttendanceDay(
                id=uuid.uuid4(),
                company_id=company_id,
                member_id=member_id,
                day=day,
                kind=kind,
                note=words,
                by_user_id=user_id,
                data_origin=origin_for(
                    get_company(company_id), Actor(kind="user", id=str(user_id))
                ),
            )
            db.session.add(row)
        else:
            row.kind, row.note, row.by_user_id = kind, words, user_id
        db.session.flush()
        # Somebody else changed it: the trace has what was there before and what is there now
        by_other = not mine
        audit(
            company_id,
            "attendance.corrected" if by_other else "attendance.set",
            actor=Actor(kind="user", id=str(user_id)),
            target_type="member",
            target_id=member_id,
            details={
                "day": day.isoformat(),
                "before": before and {"kind": before[0], "note": before[1]},
                "after": {"kind": kind, "note": words},
            },
        )
    return row


def days_of(company_id: uuid.UUID, day: date) -> list[Entry]:
    """Every person of the team with what was entered for this day (None: nothing yet)."""
    people = db.session.scalars(
        scoped(Member, company_id)
        .where(Member.kind == "human", Member.status != "retired")
        .order_by(Member.sort_order, Member.display_name)
    ).all()
    rows = {
        row.member_id: row
        for row in db.session.scalars(
            scoped(AttendanceDay, company_id).where(AttendanceDay.day == day)
        )
    }
    return [
        Entry(
            person,
            rows[person.id].kind if person.id in rows else None,
            rows[person.id].note if person.id in rows else "",
        )
        for person in people
    ]


def away_on(company_id: uuid.UUID, day: date) -> list[Entry]:
    """Who is absent or on leave on this day (a half day is not away)."""
    return [each for each in days_of(company_id, day) if each.kind in ("absent", "leave")]


def mine_today(company_id: uuid.UUID, user_id: int) -> AttendanceDay | None:
    me = people_work.member_of(company_id, user_id)
    if me is None:
        return None
    today = today_in(get_company(company_id))
    return db.session.scalar(
        select(AttendanceDay).where(
            AttendanceDay.company_id == company_id,
            AttendanceDay.member_id == me.id,
            AttendanceDay.day == today,
        )
    )
