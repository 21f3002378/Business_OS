"""The health of the teams that do client work, for the weekly look (S45-03).

Counts only: late pieces of work, enquiries with no answer, deliveries beyond the rounds of the
quote, quotes that ran out, finished orders, and quotes answered only after the follow-up. No
client, no person and no amount reaches a signal (D29, D68).
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select

from app.extensions import db
from app.models.org import Department, Member
from app.models.work import Task
from app.packs.client_work.models import Delivery, Enquiry, JobPiece, Quote
from app.packs.client_work.pieces import is_late
from app.services.company.companies import get_company, today_in
from app.services.company.team_health import Signal, words


def read(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    today = today_in(get_company(company_id))
    found = [*_late_pieces(company_id, first, last, today)]
    found += _unanswered(company_id, first, last, today)
    found += _rounds_over(company_id, first, last)
    found += _expired(company_id, first, last, today)
    if last >= today:
        found += _finished(company_id, last)
        found += _late_answers(company_id, last)
    return found


def _late_pieces(company_id: uuid.UUID, first: date, last: date, today: date) -> list[Signal]:
    """Pieces whose last day fell in these days, and how many of them were late: still open
    after it, or finished after it."""
    rows = db.session.execute(
        select(JobPiece, Department.key, Task.status, Task.updated_at)
        .outerjoin(Member, Member.id == JobPiece.person_id)
        .outerjoin(Department, Department.id == Member.department_id)
        .outerjoin(Task, Task.id == JobPiece.task_id)
        .where(
            JobPiece.company_id == company_id,
            JobPiece.due_on >= first,
            JobPiece.due_on <= last,
            JobPiece.due_on < today,
        )
    ).all()
    late_days = int(words()["late_days"])
    counts: dict[str | None, list[int]] = {}
    for piece, department, status, finished in rows:
        each = counts.setdefault(department, [0, 0])
        each[1] += 1
        done_after = (
            status == "done"
            and finished is not None
            and finished.date() > piece.due_on + timedelta(days=late_days)
        )
        if is_late(piece, status, today) or done_after:
            each[0] += 1
    return [Signal(key, "late_pieces", late, of) for key, (late, of) in counts.items()]


def _unanswered(company_id: uuid.UUID, first: date, last: date, today: date) -> list[Signal]:
    days = int(words()["unanswered_days"])
    enquiries = db.session.execute(
        select(Enquiry.id, Enquiry.received_on).where(
            Enquiry.company_id == company_id,
            Enquiry.internal.is_(False),
            Enquiry.received_on >= first,
            Enquiry.received_on <= last,
        )
    ).all()
    if not enquiries:
        return []
    quoted = dict(
        db.session.execute(
            select(Quote.enquiry_id, func.min(Quote.quoted_on))
            .where(
                Quote.company_id == company_id,
                Quote.enquiry_id.in_([each.id for each in enquiries]),
            )
            .group_by(Quote.enquiry_id)
        ).all()
    )
    late = 0
    for enquiry_id, received in enquiries:
        answered = quoted.get(enquiry_id)
        deadline = received + timedelta(days=days)
        if (answered is None and deadline < today) or (answered and answered > deadline):
            late += 1
    return [Signal(None, "unanswered", late, len(enquiries), value=days)]


def _rounds_over(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    over = int(words()["rounds_over"])
    rows = db.session.execute(
        select(Delivery.round, Quote.rounds_included)
        .join(Quote, Quote.id == Delivery.quote_id)
        .where(
            Delivery.company_id == company_id,
            Delivery.sent_on >= first,
            Delivery.sent_on <= last,
        )
    ).all()
    if not rows:
        return []
    beyond = sum(1 for number, included in rows if number - included >= over)
    return [Signal(None, "rounds_over", beyond, len(rows))]


def _expired(company_id: uuid.UUID, first: date, last: date, today: date) -> list[Signal]:
    rows = db.session.execute(
        select(Quote.status).where(
            Quote.company_id == company_id,
            Quote.valid_until >= first,
            Quote.valid_until <= last,
            Quote.valid_until < today,
        )
    ).all()
    if not rows:
        return []
    ran_out = sum(1 for (status,) in rows if status == "sent")
    return [Signal(None, "quotes_expired", ran_out, len(rows))]


def _finished(company_id: uuid.UUID, last: date) -> list[Signal]:
    """Orders the client said yes to in the last 90 days: a sign that there is work to show."""
    days = int(words()["records_days"])
    count = db.session.scalar(
        select(func.count(func.distinct(Delivery.quote_id))).where(
            Delivery.company_id == company_id,
            Delivery.state == "ok",
            Delivery.answered_on >= last - timedelta(days=days - 1),
        )
    )
    return [Signal(None, "finished_90d", int(count or 0), days=0, value=days)]


def _late_answers(company_id: uuid.UUID, last: date) -> list[Signal]:
    """Quotes of the last 30 days that were answered, and how many only after the follow-up;
    ``value``: the days most of them took to be answered (for a better follow-up day)."""
    rule = next(
        (each for each in words()["rules"] if each["kind"] == "change_setting"), {"days": 30}
    )
    days = int(rule["days"])
    rows = db.session.execute(
        select(Quote.quoted_on, Quote.answered_on, Quote.followed_up_on).where(
            Quote.company_id == company_id,
            Quote.answered_on.is_not(None),
            Quote.quoted_on >= last - timedelta(days=days - 1),
        )
    ).all()
    if not rows:
        return []
    after = [
        (answered - quoted).days
        for quoted, answered, followed in rows
        if followed is not None and answered > followed
    ]
    waited = sorted((answered - quoted).days for quoted, answered, _ in rows)
    middle = waited[len(waited) // 2]
    return [
        Signal(
            None,
            "quotes_late_answer",
            len(after),
            len(rows),
            days=0,
            target="quote.follow_up_after_days",
            value=middle,
        )
    ]


READERS = (read,)
