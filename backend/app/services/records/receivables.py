"""Who is late with paying, and who was reminded (decision D50). Only dates and sums.

A sale is late after the days agreed with the customer, which is an extra field of the
contact, or else after ``USUAL_DAYS_TO_PAY``. Marketplaces are partners and are never
reminded: they pay on their own dates.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.ledger import LedgerEntry
from app.services.company.companies import get_company, today_in
from app.services.records import ledger

# No owner has confirmed these two numbers yet
USUAL_DAYS_TO_PAY = 14
REMIND_AGAIN_AFTER_DAYS = 7

PAY_WITHIN_DAYS = "pay_within_days"
LAST_REMINDED_ON = "last_reminded_on"
WHO_PAYS = ("customer", "client")


@dataclass(frozen=True)
class LateCustomer:
    contact_id: uuid.UUID
    name: str
    # Only what is late, not what may still be paid later
    late_minor: int
    # The oldest sale that is late
    since: date
    agreed_days: int
    days_late: int
    # What the late bills are called, if they have a name: ("Invoice 3",)
    references: tuple[str, ...] = ()


@dataclass(frozen=True)
class LatePayments:
    day: date
    currency: str
    # The longest wait first
    to_remind: tuple[LateCustomer, ...]
    # Late too, but reminded a few days ago
    reminded: tuple[LateCustomer, ...]


def late_payments(company: Company) -> LatePayments:
    today = today_in(company)
    people = {
        contact.id: contact
        for contact in db.session.scalars(
            scoped(Contact, company.id).where(
                Contact.kind.in_(WHO_PAYS), Contact.status != "archived"
            )
        )
    }
    late: dict[uuid.UUID, list[ledger.OpenEntry]] = {}
    for entry in ledger.open_entries(company.id, "receivable"):
        person = people.get(entry.contact_id)
        if person and entry.entry_date + timedelta(days=agreed_days(person)) < today:
            late.setdefault(person.id, []).append(entry)

    to_remind, reminded = [], []
    for contact_id, entries in late.items():
        person = people[contact_id]
        since, agreed = min(entry.entry_date for entry in entries), agreed_days(person)
        customer = LateCustomer(
            contact_id=contact_id,
            name=person.name,
            late_minor=sum(entry.open_minor for entry in entries),
            since=since,
            agreed_days=agreed,
            days_late=(today - since).days - agreed,
            references=tuple(entry.reference for entry in entries if entry.reference),
        )
        (reminded if _reminded_lately(person, today) else to_remind).append(customer)

    def longest_first(customer: LateCustomer) -> tuple:
        return -customer.days_late, -customer.late_minor, customer.name

    return LatePayments(
        today,
        company.currency,
        tuple(sorted(to_remind, key=longest_first)),
        tuple(sorted(reminded, key=longest_first)),
    )


def agreed_days(contact: Contact) -> int:
    days = contact.attributes.get(PAY_WITHIN_DAYS)
    return USUAL_DAYS_TO_PAY if days is None else days


def _reminded_lately(contact: Contact, today: date) -> bool:
    last = contact.attributes.get(LAST_REMINDED_ON)
    return bool(last) and (today - date.fromisoformat(last)).days < REMIND_AGAIN_AFTER_DAYS


@dataclass(frozen=True)
class OpenBill:
    """Something a customer still has to pay, for the list of the owner."""

    bill: ledger.OpenEntry
    name: str
    pay_by: date
    is_late: bool


def open_bills(company: Company) -> list[OpenBill]:
    """Every bill that is not fully paid, the one that should have been paid first on top."""
    today = today_in(company)
    entries = ledger.open_entries(company.id, "receivable")
    people = {
        contact.id: contact
        for contact in db.session.scalars(
            scoped(Contact, company.id).where(Contact.id.in_({e.contact_id for e in entries}))
        )
    }
    found = []
    for entry in entries:
        person = people[entry.contact_id]
        pay_by = entry.entry_date + timedelta(days=agreed_days(person))
        found.append(OpenBill(entry, person.name, pay_by, pay_by < today))
    return sorted(found, key=lambda each: (each.pay_by, each.name))


def money_came_in(
    company_id: uuid.UUID,
    bill_id: uuid.UUID,
    amount_minor: int,
    *,
    on: date,
    actor: Actor,
    request_id: uuid.UUID | None = None,
    paid_by: str | None = None,
) -> LedgerEntry:
    """The owner saw the money. The app itself never looks into a bank account."""
    today = today_in(get_company(company_id))
    if on > today:
        raise ValidationFailedError(
            "This day is in the future.", fields=[{"field": "on", "message": "In the future."}]
        )
    return ledger.receive_payment(
        company_id,
        bill_id,
        amount_minor,
        on=on,
        description=f"Payment: {_name_of(company_id, bill_id)}"[:200],
        actor=actor,
        request_id=request_id,
        paid_by=paid_by,
    )


def _name_of(company_id: uuid.UUID, bill_id: uuid.UUID) -> str:
    """What the owner knows the bill by. The ledger itself refuses one that is not there."""
    bill = db.session.scalar(scoped(LedgerEntry, company_id).where(LedgerEntry.id == bill_id))
    return (bill.attributes.get("reference") or bill.description) if bill else "a bill"


def check_still_late(company_id: uuid.UUID, wanted: dict[uuid.UUID, int]) -> None:
    """Raise when somebody paid, or was reminded, since the texts were written."""
    late = {each.contact_id: each for each in late_payments(get_company(company_id)).to_remind}
    for contact_id, late_minor in wanted.items():
        now = late.get(contact_id)
        if now is None or now.late_minor != late_minor:
            name = db.session.scalar(
                scoped(Contact, company_id)
                .with_only_columns(Contact.name)
                .where(Contact.id == contact_id)
            )
            raise AppError(
                f"What {name or 'a customer'} owes is different by now.",
                code="changed",
                status=409,
            )


def note_reminders(company_id: uuid.UUID, texts: dict[uuid.UUID, str], *, actor: Actor) -> None:
    """Write down that these customers are reminded today. Sends nothing."""
    with transaction():
        today = today_in(get_company(company_id)).isoformat()
        # In one order, so that two of these never wait for each other
        contacts = db.session.scalars(
            scoped(Contact, company_id)
            .where(Contact.id.in_(texts))
            .order_by(Contact.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).all()
        for contact in contacts:
            if contact.attributes.get(LAST_REMINDED_ON) == today:
                # Another list noted this customer today already (S17-07)
                continue
            contact.attributes = contact.attributes | {LAST_REMINDED_ON: today}
            details: dict[str, Any] = {"contact_id": contact.id, "text": texts[contact.id]}
            audit(
                company_id,
                "contact.reminded",
                actor=actor,
                target_type="contact",
                target_id=contact.id,
                details=details,
            )
            emit_event(company_id, "contact.reminded", {"contact_id": contact.id})
