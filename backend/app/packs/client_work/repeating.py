"""Bills that come every month: support, classes, rent (S20-06).

Each month's bill is prepared on its day, as a piece of work of the Finance manager, and waits
for the owner's yes like every invoice. A month is made once, also when the app was off on its
day: the next run makes up what is missing. Paused or ended bills make none.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta

from app.core.errors import AppError, NotFoundError, PostMissingError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import shortened
from app.extensions import db
from app.packs.client_work.jobs import INVOICE_WORK, _who_invoices
from app.packs.client_work.models import RepeatingBill
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records.contacts import get_contact
from app.services.work import tasks

logger = logging.getLogger(__name__)

MOST_MONTHS_AT_ONCE = 12
REPEATING_BILL = "cw_repeating_bill"


def month_key(day: date) -> str:
    return f"{day.year}-{day.month:02d}"


def _next_month(month: str) -> str:
    year, number = int(month[:4]), int(month[5:])
    return f"{year + (number == 12)}-{number % 12 + 1:02d}"


def month_name(month: str) -> str:
    names = "January February March April May June July August September October November December"
    return f"{names.split()[int(month[5:]) - 1]} {month[:4]}"


def due_day(month: str, day_of_month: int) -> date:
    return date(int(month[:4]), int(month[5:]), day_of_month)


def get_bill(company_id: uuid.UUID, bill_id: uuid.UUID) -> RepeatingBill:
    bill = db.session.scalar(scoped(RepeatingBill, company_id).where(RepeatingBill.id == bill_id))
    if bill is None:
        raise NotFoundError("We could not find that bill.", code="repeating_bill_not_found")
    return bill


def list_bills(company_id: uuid.UUID) -> list[RepeatingBill]:
    return list(
        db.session.scalars(
            scoped(RepeatingBill, company_id).order_by(RepeatingBill.paused, RepeatingBill.title)
        )
    )


def add_bill(
    company_id: uuid.UUID,
    contact_id: uuid.UUID,
    *,
    title: str,
    amount_minor: int,
    day_of_month: int,
    starts_on: date | None = None,
    actor: Actor,
) -> RepeatingBill:
    title = shortened(" ".join(title.split()), 120)
    if not title:
        raise ValidationFailedError("Say what the bill is for.")
    if amount_minor <= 0:
        raise ValidationFailedError("The amount is more than nothing.")
    if not 1 <= day_of_month <= 28:
        raise ValidationFailedError("Choose a day from 1 to 28, so that every month has it.")
    with transaction():
        company = get_company(company_id)
        get_contact(company_id, contact_id)
        bill = RepeatingBill(
            id=uuid.uuid4(),
            company_id=company_id,
            contact_id=contact_id,
            title=title,
            amount_minor=amount_minor,
            day_of_month=day_of_month,
            starts_on=starts_on or today_in(company),
            data_origin=origin_for(company, actor),
        )
        db.session.add(bill)
        db.session.flush()
        audit(
            company_id,
            "cw.repeating_bill_added",
            actor=actor,
            target_type=REPEATING_BILL,
            target_id=bill.id,
            details={"title": title, "amount_minor": amount_minor, "day": day_of_month},
        )
    return bill


def _lock(company_id: uuid.UUID, bill_id: uuid.UUID) -> RepeatingBill:
    bill = db.session.scalar(
        scoped(RepeatingBill, company_id)
        .where(RepeatingBill.id == bill_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if bill is None:
        raise NotFoundError("We could not find that bill.", code="repeating_bill_not_found")
    return bill


def pause(
    company_id: uuid.UUID, bill_id: uuid.UUID, *, paused: bool, actor: Actor
) -> RepeatingBill:
    """Paused: no bill is made. Going on again: only this month and the next ones, never the
    months of the pause."""
    with transaction():
        bill = _lock(company_id, bill_id)
        if bill.paused != paused:
            bill.paused = paused
            if not paused:
                before = date.fromisoformat(f"{month_key(today_in(get_company(company_id)))}-01")
                before = (before - timedelta(days=1)).replace(day=1)
                bill.last_month = max(bill.last_month or "", month_key(before))
            audit(
                company_id,
                "cw.repeating_bill_paused" if paused else "cw.repeating_bill_resumed",
                actor=actor,
                target_type=REPEATING_BILL,
                target_id=bill.id,
            )
    return bill


def end(company_id: uuid.UUID, bill_id: uuid.UUID, *, actor: Actor) -> RepeatingBill:
    """No more bills from today. What was made stays."""
    with transaction():
        bill = _lock(company_id, bill_id)
        if bill.ends_on is None:
            bill.ends_on = today_in(get_company(company_id))
            audit(
                company_id,
                "cw.repeating_bill_ended",
                actor=actor,
                target_type=REPEATING_BILL,
                target_id=bill.id,
            )
    return bill


def make_due(company_id: uuid.UUID, today: date) -> int:
    """Prepare the bills whose day has come. Returns how many were made. Safe to run again."""
    found = db.session.scalars(
        scoped(RepeatingBill, company_id).where(RepeatingBill.paused.is_(False))
    ).all()
    made = 0
    this_month = month_key(today)
    for each in found:
        if each.last_month is not None and each.last_month >= this_month:
            continue
        try:
            with transaction():
                made += _make_for(company_id, each.id, today)
        except PostMissingError:
            # Nobody writes bills yet: the next run tries again
            continue
        except AppError:
            logger.exception("repeating bill %s could not be made", each.id)
    return made


def _make_for(company_id: uuid.UUID, bill_id: uuid.UUID, today: date) -> int:
    bill = _lock(company_id, bill_id)
    month = month_key(bill.starts_on) if bill.last_month is None else _next_month(bill.last_month)
    made = 0
    for _ in range(MOST_MONTHS_AT_ONCE):
        if month > month_key(today):
            break
        day = due_day(month, bill.day_of_month)
        if day > today:
            break
        wanted = day >= bill.starts_on and (bill.ends_on is None or day <= bill.ends_on)
        if wanted and not bill.paused:
            _prepare(company_id, bill, month)
            made += 1
        bill.last_month = month
        month = _next_month(month)
    return made


def _prepare(company_id: uuid.UUID, bill: RepeatingBill, month: str) -> None:
    client = get_contact(company_id, bill.contact_id)
    tasks.create_task(
        company_id,
        type=INVOICE_WORK,
        title=f"{bill.title} for {client.name}, {month_name(month)}",
        member=_who_invoices(company_id),
        actor=Actor.system(),
        input={"bill_id": str(bill.id), "month": month},
        idempotency_key=f"repeat:{bill.id}:{month}",
    )
