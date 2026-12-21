"""Rohan prepares the invoice for one part of a job, and the owner approves it.

Only code: the amount stands in the quote. Approving gives the invoice its number and writes
down in the ledger that the client owes the money. It is not a tax invoice (decision D70).
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.errors import AppError
from app.core.fact_check import spoken_date
from app.core.history import Actor
from app.core.money import format_money
from app.core.quantities import plain
from app.core.scope import scoped
from app.core.task_kinds import AskOwner, TaskContext, TaskKind
from app.core.transaction import transaction
from app.engine.steps import record
from app.engine.tools.registry import Action, Impact
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.packs.client_work.figures import PART_LABELS
from app.packs.client_work.history import note
from app.packs.client_work.jobs import (
    INVOICE_WORK,
    JOB_PART,
    get_part,
    is_advance,
    lock_part,
    parts_of,
)
from app.packs.client_work.models import JobPart, Quote
from app.packs.client_work.quotes import PACK, get_quote, lines_of, next_number
from app.services.company.companies import get_company, today_in
from app.services.records import ledger
from app.services.records.contacts import get_contact
from app.services.records.ledger import Source
from app.services.records.receivables import agreed_days

SEND_INVOICE = "cw_send_invoice"
REPEATING = "cw_repeating_bill"
NOT_A_TAX_INVOICE = "This is not a tax invoice. No GST is calculated."


def run_invoice(context: TaskContext) -> dict[str, Any]:
    company = get_company(context.company_id)
    if "bill_id" in context.input:
        return run_repeating_invoice(context)
    part = get_part(company.id, uuid.UUID(context.input["part_id"]))
    quote = get_quote(company.id, part.quote_id)
    client = get_contact(company.id, quote.contact_id)
    with record(context, "code", "work_out_invoice") as step:
        today = today_in(company)
        what = PART_LABELS[part.key]
        invoice = {
            "client": client.name,
            "quote_number": quote.number,
            "what": what,
            "amount_minor": part.amount_minor,
            "total_minor": quote.total_minor,
            "pay_by": (today + timedelta(days=agreed_days(client))).isoformat(),
            "text": invoice_text(company, client, quote, part, number=None, on=today),
        }
        step.output = invoice
    amount = format_money(part.amount_minor, company.currency)
    headline = f"Invoice for {client.name}: {amount}, {what}."
    result = {"headline": headline, "invoice": invoice, "currency": company.currency}
    raise AskOwner(
        SEND_INVOICE,
        {"part_id": str(part.id), "amount_minor": part.amount_minor},
        summary=headline,
        card=result,
        result=result,
    )


def run_repeating_invoice(context: TaskContext) -> dict[str, Any]:
    """The bill of one month of a bill that repeats. Only code: the amount stands in it."""
    from app.packs.client_work import repeating

    company = get_company(context.company_id)
    bill = repeating.get_bill(company.id, uuid.UUID(context.input["bill_id"]))
    month = context.input["month"]
    client = get_contact(company.id, bill.contact_id)
    with record(context, "code", "work_out_invoice") as step:
        today = today_in(company)
        what = f"{bill.title}, {repeating.month_name(month)}"
        pay_by = today + timedelta(days=agreed_days(client))
        invoice = {
            "client": client.name,
            "quote_number": None,
            "what": what,
            "amount_minor": bill.amount_minor,
            "total_minor": bill.amount_minor,
            "pay_by": pay_by.isoformat(),
            "text": "\n\n".join(
                [
                    f"Invoice\n{company.name}\n{spoken_date(today)} {today.year}",
                    f"For: {client.name}",
                    f"{what}: {format_money(bill.amount_minor, company.currency)}",
                    f"Please pay by {spoken_date(pay_by)} {pay_by.year}.",
                    NOT_A_TAX_INVOICE,
                ]
            ),
        }
        step.output = invoice
    amount = format_money(bill.amount_minor, company.currency)
    headline = f"Invoice for {client.name}: {amount}, {what}."
    result = {"headline": headline, "invoice": invoice, "currency": company.currency}
    raise AskOwner(
        SEND_INVOICE,
        {"bill_id": str(bill.id), "month": month, "amount_minor": bill.amount_minor},
        summary=headline,
        card=result,
        result=result,
    )


def invoice_text(
    company: Company,
    client: Contact,
    quote: Quote,
    part: JobPart,
    *,
    number: int | None,
    on: date,
) -> str:
    """What the owner copies. Before the approval it has no number yet."""

    def money(amount_minor: int) -> str:
        return format_money(amount_minor, company.currency)

    parts = parts_of(company.id, quote.id)
    lines = [
        f"- {line.name}: {plain(line.quantity)} x {money(line.price_minor)}"
        for line in lines_of(company.id, [quote.id])[quote.id]
    ]
    position = f"Part {part.position} of {len(parts)}, {PART_LABELS[part.key]}"
    title = f"Invoice {number}" if number else "Invoice"
    pay_by = on + timedelta(days=agreed_days(client))
    return "\n\n".join(
        [
            f"{title}\n{company.name}\n{spoken_date(on)} {on.year}",
            f"For: {client.name}",
            "\n".join(
                [f"The work of quote {quote.number} ({money(quote.total_minor)} in all):", *lines]
            ),
            f"{position}: {money(part.amount_minor)}",
            f"Please pay by {spoken_date(pay_by)} {pay_by.year}.",
            NOT_A_TAX_INVOICE,
        ]
    )


# --- The action ---------------------------------------------------------------------------


class InvoiceIn(BaseModel):
    """The invoice of a part of a job, or of one month of a bill that repeats."""

    model_config = ConfigDict(extra="forbid")

    part_id: uuid.UUID | None = None
    bill_id: uuid.UUID | None = None
    month: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    amount_minor: int = Field(gt=0)

    @model_validator(mode="after")
    def one_of_them(self) -> InvoiceIn:
        if (self.part_id is None) == (self.bill_id is None):
            raise ValueError("an invoice is for a part of a job or for a bill that repeats")
        if self.bill_id is not None and self.month is None:
            raise ValueError("a bill that repeats needs its month")
        return self


def _repeating_description(bill, month: str) -> str:
    from app.packs.client_work import repeating

    return f"{bill.title}, {repeating.month_name(month)}"[:200]


def _already_made(company_id: uuid.UUID, bill, month: str):
    return db.session.scalar(
        scoped(LedgerEntry, company_id).where(
            LedgerEntry.source_type == REPEATING,
            LedgerEntry.source_id == bill.id,
            LedgerEntry.description == _repeating_description(bill, month),
        )
    )


def check_invoice(company_id: uuid.UUID, wanted: InvoiceIn) -> Impact:
    if wanted.bill_id is not None:
        from app.packs.client_work import repeating

        bill = repeating.get_bill(company_id, wanted.bill_id)
        if bill.amount_minor != wanted.amount_minor:
            raise AppError("This bill is different by now.", code="changed", status=409)
        if _already_made(company_id, bill, wanted.month):
            raise AppError(
                f"The bill for {repeating.month_name(wanted.month)} is there already.",
                code="already_invoiced",
                status=409,
            )
        return Impact()
    part = get_part(company_id, wanted.part_id)
    if part.invoice_number:
        raise AppError(
            f"Invoice {part.invoice_number} is there for this.", code="already_invoiced", status=409
        )
    if part.done_on is None or part.amount_minor != wanted.amount_minor:
        raise AppError("This part of the job is different by now.", code="changed", status=409)
    return Impact()


def send_invoice(
    company_id: uuid.UUID, wanted: InvoiceIn, actor: Actor, *, on: date | None = None
) -> dict[str, Any]:
    """The next number, and what the client owes from today. Nothing is sent.
    ``on`` is a day in the past, for made-up records."""
    if wanted.bill_id is not None:
        return _send_repeating(company_id, wanted, actor, on=on)
    with transaction():
        company = get_company(company_id)
        part, quote = lock_part(company_id, wanted.part_id)
        check_invoice(company_id, wanted)
        client = get_contact(company_id, quote.contact_id)
        today = on or today_in(company)
        number = next_number(company_id, JobPart.invoice_number)
        part.invoice_number, part.invoiced_on = number, today
        db.session.flush()
        held = is_advance(part, parts_of(company_id, quote.id))
        ledger.record_receivable(
            company_id,
            part.amount_minor,
            contact_id=quote.contact_id,
            category=CUSTOMER_ADVANCE if held else "sales",
            on=today,
            description=f"Invoice {number}: quote {quote.number}, {PART_LABELS[part.key]}",
            actor=actor,
            source=Source(JOB_PART, part.id),
            reference=f"Invoice {number}",
        )
        details = {"number": number, "quote_id": quote.id, "amount_minor": part.amount_minor}
        note(company_id, "cw.invoice_saved", JOB_PART, part.id, actor, details)
        text = invoice_text(company, client, quote, part, number=number, on=today)
    return {
        "headline": f"Invoice {number} for {client.name} over "
        f"{format_money(part.amount_minor, company.currency)} is ready. Copy it and send it "
        "yourself.",
        "number": number,
        "text": text,
    }


def _send_repeating(
    company_id: uuid.UUID, wanted: InvoiceIn, actor: Actor, *, on: date | None
) -> dict[str, Any]:
    from app.packs.client_work import repeating

    with transaction():
        company = get_company(company_id)
        check_invoice(company_id, wanted)
        bill = repeating.get_bill(company_id, wanted.bill_id)
        client = get_contact(company_id, bill.contact_id)
        today = on or today_in(company)
        description = _repeating_description(bill, wanted.month)
        ledger.record_receivable(
            company_id,
            bill.amount_minor,
            contact_id=bill.contact_id,
            category="sales",
            on=today,
            description=description,
            actor=actor,
            source=Source(REPEATING, bill.id),
            reference=description,
        )
        note(
            company_id,
            "cw.invoice_saved",
            REPEATING,
            bill.id,
            actor,
            {"month": wanted.month, "amount_minor": bill.amount_minor},
        )
    return {
        "headline": f"The bill for {client.name} over "
        f"{format_money(bill.amount_minor, company.currency)} is ready. Copy it and send it "
        "yourself.",
        "number": None,
        "text": description,
    }


SEND_INVOICE_ACTION = Action(
    name=SEND_INVOICE,
    label="Give an invoice to a client",
    allows="Prepare an invoice for a client, after you say yes",
    arguments=InvoiceIn,
    impact=check_invoice,
    carry_out=send_invoice,
    pack=PACK,
)
INVOICE_KIND = TaskKind(
    INVOICE_WORK,
    run_invoice,
    step_labels={"work_out_invoice": "Took the amount from the quote"},
    owner_only=True,
    replaces_older=False,
)
