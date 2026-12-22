"""Do the quotes, the jobs and the ledger agree? Works for any company, sample or real."""

from __future__ import annotations

import uuid

from app.core.checks import Check
from app.core.quantities import line_total_minor
from app.core.scope import scoped
from app.extensions import db
from app.models.ledger import LedgerEntry
from app.packs.client_work.figures import discount
from app.packs.client_work.jobs import JOB_PART
from app.packs.client_work.models import JobPart, Quote
from app.packs.client_work.quotes import lines_of
from app.services.records import ledger
from app.services.records.ledger import Source


def check_jobs(company_id: uuid.UUID) -> list[Check]:
    quotes = list(db.session.scalars(scoped(Quote, company_id).order_by(Quote.number)))
    parts: dict[uuid.UUID, list[JobPart]] = {quote.id: [] for quote in quotes}
    for part in db.session.scalars(scoped(JobPart, company_id).order_by(JobPart.position)):
        parts[part.quote_id].append(part)
    return [
        _quotes_add_up(company_id, quotes, parts),
        _invoices_are_owed(company_id, quotes, parts),
        _money_is_held(company_id, quotes, parts),
    ]


def _quotes_add_up(
    company_id: uuid.UUID, quotes: list[Quote], parts: dict[uuid.UUID, list[JobPart]]
) -> Check:
    check = Check("Quotes and their parts add up")
    lines = lines_of(company_id, [quote.id for quote in quotes])
    for number, quote in enumerate(quotes, 1):
        subtotal = sum(
            line_total_minor(each.quantity, each.price_minor) for each in lines[quote.id]
        )
        total = subtotal - discount(subtotal, quote.discount_percent)
        in_parts = sum(part.amount_minor for part in parts[quote.id])
        check.expect(quote.number == number, f"quote {quote.number} should be number {number}")
        check.expect(
            total == quote.total_minor,
            f"quote {quote.number} says {quote.total_minor} paise, its lines add up to {total}",
        )
        check.expect(
            in_parts == quote.total_minor,
            f"quote {quote.number} says {quote.total_minor} paise, its parts add up to {in_parts}",
        )
    return check


def _invoices_are_owed(
    company_id: uuid.UUID, quotes: list[Quote], parts: dict[uuid.UUID, list[JobPart]]
) -> Check:
    check = Check("Invoices match what clients owe")
    owed: dict[uuid.UUID, list[int]] = {}
    for entry in db.session.scalars(
        scoped(LedgerEntry, company_id).where(
            LedgerEntry.kind == "receivable",
            LedgerEntry.status == "posted",
            LedgerEntry.source_type == JOB_PART,
        )
    ):
        owed.setdefault(entry.source_id, []).append(entry.amount_minor)
    numbers = []
    for quote in quotes:
        for part in parts[quote.id]:
            wanted = [part.amount_minor] if part.invoice_number else []
            found = owed.get(part.id, [])
            name = f"{part.key} of quote {quote.number}"
            check.expect(found == wanted, f"{name}: {found} is owed, expected {wanted}")
            if part.invoice_number:
                numbers.append(part.invoice_number)
                check.expect(
                    quote.status == "accepted" and part.done_on is not None,
                    f"{name} has an invoice, but the work is not done",
                )
    check.expect(
        sorted(numbers) == list(range(1, len(numbers) + 1)),
        f"the numbers of the invoices have a gap: {sorted(numbers)}",
    )
    return check


def _money_is_held(
    company_id: uuid.UUID, quotes: list[Quote], parts: dict[uuid.UUID, list[JobPart]]
) -> Check:
    check = Check("Money held belongs to jobs that are not finished")
    for quote in quotes:
        finished = all(part.done_on for part in parts[quote.id])
        for part in parts[quote.id]:
            held = ledger.held_for(company_id, source=Source(JOB_PART, part.id))
            most = part.amount_minor if part.key == "start" and not finished else 0
            check.expect(
                0 <= held <= most,
                f"{held} paise is held for {part.key} of quote {quote.number}, at most {most}",
            )
    return check
