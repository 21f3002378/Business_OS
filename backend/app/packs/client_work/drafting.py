"""Kabir writes the quote: code works out the lines, the total and the parts, and puts them
into the letter. Nothing is saved or sent; the owner sees it first."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import Decimal
from typing import Any

from app.core.money import format_money
from app.core.quantities import plain
from app.core.task_kinds import NeedsHelp, TaskContext, TaskKind
from app.engine.data_rule import ai_may_read
from app.engine.steps import record
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work.enquiries import get_enquiry
from app.packs.client_work.figures import Figures, Wanted, work_out
from app.packs.client_work.letter import put_together, write_words
from app.packs.client_work.prices import price_list
from app.packs.client_work.reading import as_the_model_reads_it
from app.services.company.companies import get_company, today_in

WRITE_QUOTE = "cw.write_quote"
# The key of the step that read the enquiry, in the workflow
READING = "read"


def run_write_quote(context: TaskContext) -> dict[str, Any]:
    company = get_company(context.company_id)
    enquiry = get_enquiry(context.company_id, uuid.UUID(context.input["enquiry_id"]))
    reading = context.parts[READING].result if READING in context.parts else None
    # After a change the leader says exactly what is wanted; else it is what Kabir read
    wanted = context.input.get("wanted") or (reading or {}).get("lines")
    if not wanted:
        raise NeedsHelp("Nobody said which lines of the price list this quote needs.")
    no_price = context.input.get("no_price", (reading or {}).get("no_price", []))

    with record(context, "code", "work_out_quote") as step:
        items = {item.id: item for item in price_list(context.company_id)}
        # Put away since the enquiry was read
        gone = [line["name"] for line in wanted if uuid.UUID(line["item_id"]) not in items]
        kept = [line for line in wanted if line["name"] not in gone]
        if not kept:
            raise NeedsHelp("What the client asks for is not in your price list any more.")
        figures = work_out(
            items,
            [Wanted(uuid.UUID(line["item_id"]), Decimal(line["quantity"])) for line in kept],
            discount_percent=context.input.get("discount_percent", 0),
            half_and_half_up_to_minor=context.input["half_and_half_up_to_minor"],
            valid_until=today_in(company) + timedelta(days=context.input["valid_days"]),
            payment_way=context.input.get("payment_way", "parts"),
        )
        found = as_dict(figures, assumed={line["item_id"] for line in kept if line.get("assumed")})
        step.output = found

    tier = context.spec.task_type(WRITE_QUOTE).tier
    may_read = ai_may_read(context.company_id, tier)
    words, words_by = write_words(
        context, figures, as_the_model_reads_it(enquiry) if may_read else None
    )
    letter = put_together(
        figures,
        words,
        client=db.session.get_one(Contact, enquiry.contact_id).name,
        company=company.name,
        currency=company.currency,
        no_price=no_price,
    )
    total = format_money(figures.total_minor, company.currency)
    lines = "1 line" if len(figures.lines) == 1 else f"{len(figures.lines)} lines"
    return found | {
        "headline": f"The quote has {lines} and comes to {total}.",
        "no_price": no_price,
        "gone": gone,
        "letter": letter,
        "currency": company.currency,
        "words_by": words_by,
    }


def as_dict(figures: Figures, *, assumed: set[str] = frozenset()) -> dict[str, Any]:
    return {
        "lines": [
            {
                "item_id": str(line.item_id),
                "name": line.name,
                "unit": line.unit,
                "quantity": plain(line.quantity),
                "price_minor": line.price_minor,
                "total_minor": line.total_minor,
                "assumed": str(line.item_id) in assumed,
            }
            for line in figures.lines
        ],
        "subtotal_minor": figures.subtotal_minor,
        "discount_percent": figures.discount_percent,
        "discount_minor": figures.discount_minor,
        "total_minor": figures.total_minor,
        "parts": [{"key": key, "amount_minor": amount} for key, amount in figures.parts],
        "payment_way": figures.payment_way,
        "valid_until": figures.valid_until.isoformat(),
    }


WRITE_QUOTE_KIND = TaskKind(
    WRITE_QUOTE,
    run_write_quote,
    step_labels={"work_out_quote": "Worked out the lines, the total and the parts"},
    owner_only=True,
    replaces_older=False,
    asks="Please work out the quote and write the letter.",
)
