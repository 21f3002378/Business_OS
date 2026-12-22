"""The ledger: the only way money is recorded (decisions D18 and D19).

Totals are calculated from the entries every time, never stored:

- cash = income - expense
- held for customers = advances received - advances refunded - advances earned
- owed to you = receivables - what was paid or earned against them
- promised to suppliers = commitments - what was paid against them

A payment can never exceed what is open: the receivable, commitment or contact is
locked first, so two payments at once cannot both pass the check.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Select, exists, func, select
from sqlalchemy.orm import aliased

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.contact import Contact
from app.models.ledger import CUSTOMER_ADVANCE, LEDGER_CATEGORIES, PAID_BY, LedgerEntry
from app.services.company.companies import get_company, moment_on, origin_for


@dataclass(frozen=True)
class Source:
    """The record behind an entry, for example ``Source("inv_sales_order", order.id)``."""

    type: str
    id: uuid.UUID


@dataclass(frozen=True)
class Totals:
    cash_minor: int
    held_minor: int
    owed_to_you_minor: int
    promised_minor: int

    @property
    def yours_minor(self) -> int:
        """Cash after setting aside money held for customers."""
        return self.cash_minor - self.held_minor


@dataclass(frozen=True)
class ContactBalance:
    contact_id: uuid.UUID
    name: str
    owed_to_you_minor: int


@dataclass(frozen=True)
class OpenEntry:
    """A commitment or receivable that is not fully paid."""

    id: uuid.UUID
    contact_id: uuid.UUID | None
    entry_date: date
    open_minor: int
    amount_minor: int = 0
    description: str = ""
    # What the bill is called, for example "Invoice 3"
    reference: str | None = None


# --- Recording ----------------------------------------------------------------------------


def record_income(
    company_id: uuid.UUID,
    amount_minor: int,
    *,
    category: str,
    on: date,
    description: str,
    actor: Actor,
    **details: Any,
) -> LedgerEntry:
    """Money that came in and is the owner's. Use ``record_advance`` for advances."""
    _refuse_advance_category(category)
    return _post(
        company_id,
        "income",
        amount_minor,
        category=category,
        on=on,
        description=description,
        actor=actor,
        **details,
    )


def record_expense(
    company_id: uuid.UUID,
    amount_minor: int,
    *,
    category: str,
    on: date,
    description: str,
    actor: Actor,
    **details: Any,
) -> LedgerEntry:
    """Money that went out. Use ``pay_commitment`` to pay something already promised."""
    _refuse_advance_category(category)
    return _post(
        company_id,
        "expense",
        amount_minor,
        category=category,
        on=on,
        description=description,
        actor=actor,
        **details,
    )


def record_commitment(
    company_id: uuid.UUID, amount_minor: int, *, contact_id: uuid.UUID, **details: Any
) -> LedgerEntry:
    """Money promised to a supplier. Cash does not change until it is paid."""
    return _post(company_id, "commitment", amount_minor, contact_id=contact_id, **details)


def record_receivable(
    company_id: uuid.UUID, amount_minor: int, *, contact_id: uuid.UUID, **details: Any
) -> LedgerEntry:
    """Money a customer owes for work that is done."""
    return _post(company_id, "receivable", amount_minor, contact_id=contact_id, **details)


def record_advance(
    company_id: uuid.UUID,
    amount_minor: int,
    *,
    contact_id: uuid.UUID,
    on: date,
    description: str,
    actor: Actor,
    **details: Any,
) -> LedgerEntry:
    """Money received before the work is done: cash, but held for the customer."""
    return _post(
        company_id,
        "income",
        amount_minor,
        category=CUSTOMER_ADVANCE,
        contact_id=contact_id,
        on=on,
        description=description,
        actor=actor,
        **details,
    )


def refund_advance(
    company_id: uuid.UUID,
    amount_minor: int,
    *,
    contact_id: uuid.UUID,
    on: date,
    description: str,
    actor: Actor,
    source: Source | None = None,
) -> LedgerEntry:
    """Give an advance back. At most what is still held for this customer and source."""
    with transaction():
        _check_held(company_id, amount_minor, contact_id, source)
        return _post(
            company_id,
            "expense",
            amount_minor,
            category=CUSTOMER_ADVANCE,
            contact_id=contact_id,
            on=on,
            description=description,
            actor=actor,
            source=source,
        )


def earn_advance(
    company_id: uuid.UUID,
    amount_minor: int,
    *,
    contact_id: uuid.UUID,
    on: date,
    description: str,
    actor: Actor,
    source: Source | None = None,
    receivable_id: uuid.UUID | None = None,
) -> LedgerEntry:
    """The work is delivered: a held advance becomes the owner's. No cash moves."""
    with transaction():
        _check_held(company_id, amount_minor, contact_id, source)
        if receivable_id is not None:
            _check_open(company_id, receivable_id, "receivable", amount_minor)
        return _post(
            company_id,
            "advance_earned",
            amount_minor,
            category="sales",
            contact_id=contact_id,
            on=on,
            description=description,
            actor=actor,
            source=source,
            settles_id=receivable_id,
        )


def receive_payment(
    company_id: uuid.UUID,
    receivable_id: uuid.UUID,
    amount_minor: int,
    *,
    on: date,
    description: str,
    actor: Actor,
    reference: str | None = None,
    request_id: uuid.UUID | None = None,
    paid_by: str | None = None,
) -> LedgerEntry:
    """A customer pays all or part of what they owe. The same ``request_id`` counts once."""
    return _settle(
        company_id,
        receivable_id,
        "receivable",
        "income",
        amount_minor,
        on=on,
        description=description,
        actor=actor,
        reference=reference,
        request_id=request_id,
        paid_by=paid_by,
    )


def pay_commitment(
    company_id: uuid.UUID,
    commitment_id: uuid.UUID,
    amount_minor: int,
    *,
    on: date,
    description: str,
    actor: Actor,
    reference: str | None = None,
) -> LedgerEntry:
    """Pay all or part of what was promised."""
    return _settle(
        company_id,
        commitment_id,
        "commitment",
        "expense",
        amount_minor,
        on=on,
        description=description,
        actor=actor,
        reference=reference,
    )


def cancel_promise(company_id: uuid.UUID, entry_id: uuid.UUID, *, actor: Actor) -> LedgerEntry:
    """Cancel a commitment or receivable that nothing was paid against."""
    with transaction():
        entry = _lock_promise(company_id, entry_id, ("commitment", "receivable"))
        if _settled_minor(company_id, entry.id):
            raise AppError(
                "Part of this is already paid, so it cannot be cancelled.",
                code="already_part_paid",
                status=409,
            )
        entry.status = "cancelled"
        details = {"kind": entry.kind, "amount_minor": entry.amount_minor}
        _history(entry, "ledger.entry_cancelled", actor, details)
    return entry


def payments_of(company_id: uuid.UUID, promise_id: uuid.UUID) -> list[LedgerEntry]:
    """What was paid against a commitment or receivable, still counting."""
    return list(
        db.session.scalars(
            scoped(LedgerEntry, company_id)
            .where(LedgerEntry.settles_id == promise_id, LedgerEntry.status == "posted")
            .order_by(LedgerEntry.seq)
        )
    )


def undo_entry(company_id: uuid.UUID, entry_id: uuid.UUID, *, actor: Actor) -> LedgerEntry:
    """Take back an entry that was written down by mistake. Nothing is deleted: the entry
    stays, marked as cancelled, and no total counts it any more.

    A payment is taken back so that its bill is open again; a bill with a payment on it
    is not (cancel the payment first)."""
    with transaction():
        entry = db.session.scalar(
            scoped(LedgerEntry, company_id)
            .where(LedgerEntry.id == entry_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if entry is None:
            raise NotFoundError("We could not find that ledger entry.", code="entry_not_found")
        if entry.status == "cancelled":
            return entry
        if entry.kind in ("commitment", "receivable"):
            return cancel_promise(company_id, entry.id, actor=actor)
        if entry.kind not in ("income", "expense") or entry.category == CUSTOMER_ADVANCE:
            raise AppError(
                "This entry has its own way of being taken back.",
                code="cannot_undo",
                status=409,
            )
        entry.status = "cancelled"
        details = {"kind": entry.kind, "amount_minor": entry.amount_minor}
        _history(entry, "ledger.entry_cancelled", actor, details)
    return entry


def _settle(
    company_id: uuid.UUID,
    promise_id: uuid.UUID,
    promise_kind: str,
    payment_kind: str,
    amount_minor: int,
    *,
    on: date,
    description: str,
    actor: Actor,
    reference: str | None,
    request_id: uuid.UUID | None = None,
    paid_by: str | None = None,
) -> LedgerEntry:
    with transaction():
        if request_id:
            # Two clicks at once: the second one waits here and finds the payment of the first
            _lock_promise(company_id, promise_id, (promise_kind,))
            same = LedgerEntry.attributes["request_id"].astext == str(request_id)
            found = db.session.scalar(
                scoped(LedgerEntry, company_id).where(LedgerEntry.settles_id == promise_id, same)
            )
            if found:
                return found
        promise = _check_open(company_id, promise_id, promise_kind, amount_minor)
        return _post(
            company_id,
            payment_kind,
            amount_minor,
            category=promise.category,
            contact_id=promise.contact_id,
            on=on,
            description=description,
            actor=actor,
            source=_source_of(promise),
            settles_id=promise.id,
            reference=reference,
            request_id=request_id,
            paid_by=paid_by,
        )


def _post(
    company_id: uuid.UUID,
    kind: str,
    amount_minor: int,
    *,
    category: str,
    on: date,
    description: str,
    actor: Actor,
    contact_id: uuid.UUID | None = None,
    source: Source | None = None,
    settles_id: uuid.UUID | None = None,
    currency: str | None = None,
    reference: str | None = None,
    request_id: uuid.UUID | None = None,
    paid_by: str | None = None,
) -> LedgerEntry:
    """Write one entry with its audit row and event."""
    _check_amount(amount_minor)
    if paid_by is not None and paid_by not in PAID_BY:
        raise ValidationFailedError("Choose cash, bank, UPI, card or other.")
    if category not in LEDGER_CATEGORIES:
        raise ValidationFailedError(f"There is no ledger category called {category!r}.")
    with transaction():
        company = get_company(company_id)
        if currency is not None and currency != company.currency:
            raise ValidationFailedError(
                f"This company keeps its money in {company.currency}, not {currency}.",
                code="wrong_currency",
            )
        if contact_id is not None:
            _check_contact(company_id, contact_id)
        entry = LedgerEntry(
            id=uuid.uuid4(),
            company_id=company.id,
            entry_date=on,
            kind=kind,
            amount_minor=amount_minor,
            currency=company.currency,
            category=category,
            description=description.strip()[:200],
            contact_id=contact_id,
            source_type=source.type if source else None,
            source_id=source.id if source else None,
            settles_id=settles_id,
            paid_by=paid_by,
            status="posted",
            # The number of a bill, or the bank's or marketplace's own number for a payment
            attributes=({"reference": reference} if reference else {})
            | ({"request_id": str(request_id)} if request_id else {}),
            data_origin=origin_for(company, actor),
        )
        db.session.add(entry)
        db.session.flush()
        _history(
            entry,
            "ledger.entry_recorded",
            actor,
            {"kind": kind, "category": category, "amount_minor": amount_minor, "date": on},
            occurred_at=moment_on(company, on),
        )
    return entry


# --- Checks -------------------------------------------------------------------------------


def _check_amount(amount_minor: int) -> None:
    if isinstance(amount_minor, bool) or not isinstance(amount_minor, int):
        raise ValidationFailedError("An amount must be a whole number of paise.")
    if amount_minor <= 0:
        raise ValidationFailedError("An amount must be more than zero.")


def _refuse_advance_category(category: str) -> None:
    if category == CUSTOMER_ADVANCE:
        raise ValidationFailedError("Record advances and their refunds with their own functions.")


def _check_contact(company_id: uuid.UUID, contact_id: uuid.UUID) -> None:
    found = db.session.scalar(
        select(Contact.id).where(Contact.company_id == company_id, Contact.id == contact_id)
    )
    if found is None:
        raise NotFoundError("We could not find that contact.", code="contact_not_found")


def _lock_promise(
    company_id: uuid.UUID, entry_id: uuid.UUID, kinds: tuple[str, ...]
) -> LedgerEntry:
    entry = db.session.scalar(
        scoped(LedgerEntry, company_id)
        .where(LedgerEntry.id == entry_id, LedgerEntry.kind.in_(kinds))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if entry is None:
        raise NotFoundError("We could not find that ledger entry.", code="entry_not_found")
    if entry.status == "cancelled":
        raise AppError("This was cancelled.", code="entry_cancelled", status=409)
    return entry


def _check_open(
    company_id: uuid.UUID, promise_id: uuid.UUID, kind: str, amount_minor: int
) -> LedgerEntry:
    _check_amount(amount_minor)
    promise = _lock_promise(company_id, promise_id, (kind,))
    open_minor = promise.amount_minor - _settled_minor(company_id, promise.id)
    if amount_minor > open_minor:
        raise AppError("That is more than is still owed.", code="more_than_owed", status=409)
    return promise


def _check_held(
    company_id: uuid.UUID, amount_minor: int, contact_id: uuid.UUID, source: Source | None
) -> None:
    _check_amount(amount_minor)
    # The contact row is the lock for everything held for that customer
    db.session.execute(
        select(Contact.id)
        .where(Contact.company_id == company_id, Contact.id == contact_id)
        .with_for_update()
    )
    if amount_minor > held_for(company_id, contact_id=contact_id, source=source):
        raise AppError(
            "That is more than is held for this customer.", code="more_than_held", status=409
        )


# --- Reading ------------------------------------------------------------------------------


def _sum(*conditions: Any) -> Any:
    return func.coalesce(func.sum(LedgerEntry.amount_minor).filter(*conditions), 0)


_IS_ADVANCE = LedgerEntry.category == CUSTOMER_ADVANCE
_CASH = _sum(LedgerEntry.kind == "income") - _sum(LedgerEntry.kind == "expense")
_HELD = (
    _sum(LedgerEntry.kind == "income", _IS_ADVANCE)
    - _sum(LedgerEntry.kind == "expense", _IS_ADVANCE)
    - _sum(LedgerEntry.kind == "advance_earned")
)
_OWED = _sum(LedgerEntry.kind == "receivable") - _sum(
    LedgerEntry.kind.in_(("income", "advance_earned")), LedgerEntry.settles_id.is_not(None)
)
_PROMISED = _sum(LedgerEntry.kind == "commitment") - _sum(
    LedgerEntry.kind == "expense", LedgerEntry.settles_id.is_not(None)
)


def _posted(query: Select, company_id: uuid.UUID) -> Select:
    return query.where(LedgerEntry.company_id == company_id, LedgerEntry.status == "posted")


def totals(company_id: uuid.UUID, *, until: date | None = None) -> Totals:
    """Cash, held, owed and promised, optionally as they were at the end of a day."""
    query = _posted(select(_CASH, _HELD, _OWED, _PROMISED), company_id)
    if until is not None:
        query = query.where(LedgerEntry.entry_date <= until)
    cash, held, owed, promised = db.session.execute(query).one()
    return Totals(int(cash), int(held), int(owed), int(promised))


def money_in_by_way(company_id: uuid.UUID, first: date, last: date) -> dict[str | None, int]:
    """The money that came in from ``first`` to ``last``, for each way it came ("cash", "bank",
    "upi", "card", "other"; None for entries from before the way was asked). Equal to the
    entries: nothing is stored on the side."""
    rows = db.session.execute(
        select(LedgerEntry.paid_by, func.sum(LedgerEntry.amount_minor))
        .where(
            LedgerEntry.company_id == company_id,
            LedgerEntry.status == "posted",
            LedgerEntry.kind == "income",
            LedgerEntry.entry_date.between(first, last),
        )
        .group_by(LedgerEntry.paid_by)
    ).all()
    return {way: int(total) for way, total in rows}


def held_for(
    company_id: uuid.UUID, *, contact_id: uuid.UUID | None = None, source: Source | None = None
) -> int:
    """Advances still held, for one customer and/or one record."""
    query = _posted(select(_HELD), company_id)
    if contact_id is not None:
        query = query.where(LedgerEntry.contact_id == contact_id)
    if source is not None:
        query = query.where(
            LedgerEntry.source_type == source.type, LedgerEntry.source_id == source.id
        )
    return int(db.session.scalar(query))


def _settled_minor(company_id: uuid.UUID, promise_id: uuid.UUID) -> int:
    total = func.coalesce(func.sum(LedgerEntry.amount_minor), 0)
    query = _posted(select(total), company_id).where(LedgerEntry.settles_id == promise_id)
    return int(db.session.scalar(query))


def open_minor(company_id: uuid.UUID, promise_id: uuid.UUID) -> int:
    """What is still to be paid on one commitment or receivable."""
    promise = db.session.scalar(scoped(LedgerEntry, company_id).where(LedgerEntry.id == promise_id))
    if promise is None or promise.kind not in ("commitment", "receivable"):
        raise NotFoundError("We could not find that ledger entry.", code="entry_not_found")
    if promise.status == "cancelled":
        return 0
    return promise.amount_minor - _settled_minor(company_id, promise_id)


def find_promise(company_id: uuid.UUID, kind: str, source: Source) -> LedgerEntry | None:
    """The commitment or receivable behind a record, unless it was cancelled."""
    return db.session.scalar(
        _posted(scoped(LedgerEntry, company_id), company_id).where(
            LedgerEntry.kind == kind,
            LedgerEntry.source_type == source.type,
            LedgerEntry.source_id == source.id,
        )
    )


def open_by_source(
    company_id: uuid.UUID, kind: str, source_type: str, source_ids: list[uuid.UUID]
) -> dict[uuid.UUID, int]:
    """What is still to be paid on many records at once, for lists."""
    query = _with_open_amount(company_id, kind).where(
        LedgerEntry.source_type == source_type, LedgerEntry.source_id.in_(source_ids)
    )
    return {source_id: int(minor) for source_id, minor in db.session.execute(query)}


def _with_open_amount(company_id: uuid.UUID, kind: str, *more: Any) -> Select:
    """Each posted promise as (source_id, open_minor), and ``more`` columns."""
    payment = aliased(LedgerEntry)
    paid = (
        select(payment.settles_id, func.sum(payment.amount_minor).label("minor"))
        .where(
            payment.company_id == company_id,
            payment.settles_id.is_not(None),
            payment.status == "posted",
        )
        .group_by(payment.settles_id)
        .subquery()
    )
    still_open = LedgerEntry.amount_minor - func.coalesce(paid.c.minor, 0)
    return (
        _posted(select(LedgerEntry.source_id, still_open.label("open_minor"), *more), company_id)
        .outerjoin(paid, paid.c.settles_id == LedgerEntry.id)
        .where(LedgerEntry.kind == kind)
    )


def open_entries(company_id: uuid.UUID, kind: str) -> list[OpenEntry]:
    """Every commitment or receivable that is not fully paid, the oldest first."""
    columns = (
        LedgerEntry.id,
        LedgerEntry.contact_id,
        LedgerEntry.entry_date,
        LedgerEntry.amount_minor,
        LedgerEntry.description,
        LedgerEntry.attributes["reference"].astext.label("reference"),
    )
    rows = db.session.execute(
        _with_open_amount(company_id, kind, *columns).order_by(
            LedgerEntry.entry_date, LedgerEntry.seq
        )
    )
    return [
        OpenEntry(
            row.id,
            row.contact_id,
            row.entry_date,
            int(row.open_minor),
            row.amount_minor,
            row.description,
            row.reference,
        )
        for row in rows
        if row.open_minor > 0
    ]


def has_entries(company_id: uuid.UUID) -> bool:
    """Whether any money was ever recorded. Zero cash and no data are different things."""
    return bool(db.session.scalar(select(exists().where(LedgerEntry.company_id == company_id))))


def has_entries_for(company_id: uuid.UUID, contact_id: uuid.UUID) -> bool:
    """Whether there was ever money between the company and this contact."""
    found = exists().where(
        LedgerEntry.company_id == company_id, LedgerEntry.contact_id == contact_id
    )
    return bool(db.session.scalar(select(found)))


def open_promises(company_id: uuid.UUID, kind: str) -> tuple[int, int]:
    """How many commitments or receivables are not fully paid, and what is open on them."""
    still_open = _with_open_amount(company_id, kind).subquery()
    count, minor = db.session.execute(
        select(func.count(), func.coalesce(func.sum(still_open.c.open_minor), 0)).where(
            still_open.c.open_minor > 0
        )
    ).one()
    return count, int(minor)


def customer_balances(company_id: uuid.UUID, *, limit: int = 50) -> list[ContactBalance]:
    """Who owes money, the largest amount first."""
    rows = db.session.execute(
        _posted(select(LedgerEntry.contact_id, Contact.name, _OWED.label("owed")), company_id)
        .join(Contact, Contact.id == LedgerEntry.contact_id)
        .group_by(LedgerEntry.contact_id, Contact.name)
        .having(_OWED > 0)
        .order_by(_OWED.desc(), Contact.name)
        .limit(limit)
    ).all()
    return [ContactBalance(row.contact_id, row.name, int(row.owed)) for row in rows]


def list_entries(
    company_id: uuid.UUID,
    *,
    kind: str | None = None,
    contact_id: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    query = scoped(LedgerEntry, company_id)
    if kind:
        query = query.where(LedgerEntry.kind == kind)
    if contact_id:
        query = query.where(LedgerEntry.contact_id == contact_id)
    columns = [LedgerEntry.entry_date, LedgerEntry.seq]
    return paginate(query, columns, cursor=cursor, limit=limit, newest_first=True)


def _source_of(entry: LedgerEntry) -> Source | None:
    if entry.source_type is None or entry.source_id is None:
        return None
    return Source(entry.source_type, entry.source_id)


def _history(
    entry: LedgerEntry, action: str, actor: Actor, details: dict[str, Any], **event: Any
) -> None:
    audit(
        entry.company_id,
        action,
        actor=actor,
        target_type="ledger_entry",
        target_id=entry.id,
        details=details,
    )
    emit_event(entry.company_id, action, {"entry_id": entry.id, **details}, **event)
