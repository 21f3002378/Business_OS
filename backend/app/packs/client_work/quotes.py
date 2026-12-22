"""Quotes: the one action that saves one, and what the client answers to it.

The action holds every line, price and part exactly as the owner saw them, and is checked
against today's price list before anything is saved. Nothing is sent: the owner copies the
letter.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError
from app.core.fact_check import spoken_date
from app.core.history import Actor
from app.core.money import format_money
from app.core.quantities import line_total_minor
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.tools.registry import Action, Impact
from app.extensions import db
from app.models.company import CompanyPack
from app.packs.client_work.enquiries import get_enquiry
from app.packs.client_work.figures import MOST_OF_ONE, discount
from app.packs.client_work.history import note
from app.packs.client_work.models import (
    PART_KEYS,
    PAYMENT_WAYS,
    Enquiry,
    JobPart,
    PriceItem,
    Quote,
    QuoteLine,
)
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records.contacts import get_contact

SEND_QUOTE = "cw_send_quote"
QUOTE = "cw_quote"
PACK = "client_work"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LineIn(_Strict):
    item_id: uuid.UUID
    quantity: Decimal = Field(gt=0, le=MOST_OF_ONE)
    price_minor: int = Field(gt=0)


class PartIn(_Strict):
    key: Literal[PART_KEYS]
    amount_minor: int = Field(gt=0)


class QuoteIn(_Strict):
    """The quote, exactly. Nothing is looked up later."""

    enquiry_id: uuid.UUID
    lines: list[LineIn] = Field(min_length=1)
    discount_percent: int = Field(ge=0, lt=100)
    total_minor: int = Field(gt=0)
    parts: list[PartIn] = Field(min_length=1, max_length=len(PART_KEYS))
    payment_way: Literal[PAYMENT_WAYS] = "parts"
    valid_until: date
    letter: str = Field(min_length=1, max_length=20_000)

    @model_validator(mode="after")
    def adds_up(self) -> QuoteIn:
        if len({line.item_id for line in self.lines}) < len(self.lines):
            raise ValueError("a line is there twice")
        subtotal = sum(line_total_minor(line.quantity, line.price_minor) for line in self.lines)
        if subtotal - discount(subtotal, self.discount_percent) != self.total_minor:
            raise ValueError("the lines do not add up to the total")
        if sum(part.amount_minor for part in self.parts) != self.total_minor:
            raise ValueError("the parts do not add up to the total")
        keys = [part.key for part in self.parts]
        if self.payment_way == "before":
            if keys != ["start"]:
                raise ValueError("paying before the work is one part, before the start")
        elif self.payment_way == "after":
            if keys != ["end"]:
                raise ValueError("paying after the work is one part, when it is finished")
        elif keys != [key for key in PART_KEYS if key in keys] or keys[-1] != PART_KEYS[-1]:
            raise ValueError("the parts are not in order")
        return self


def check_quote(company_id: uuid.UUID, wanted: QuoteIn, on: date | None = None) -> Impact:
    """Raise when something is different since the owner saw the quote."""
    company = get_company(company_id)
    today = on or today_in(company)
    enquiry = get_enquiry(company_id, wanted.enquiry_id)
    if enquiry.internal:
        raise AppError(
            "This work is for one of our own teams, so it has no quote.",
            code="internal_order",
            status=409,
        )
    client = get_contact(company_id, enquiry.contact_id)
    if client.status != "active":
        raise AppError(f"{client.name} is {client.status} by now.", code="changed", status=409)
    if current_quote(company_id, enquiry.id):
        raise AppError(
            "There is a quote for this enquiry already.", code="already_quoted", status=409
        )
    if wanted.valid_until < today:
        raise AppError("This quote is too old by now.", code="changed", status=409)
    items = _items(company_id, wanted)
    for line in wanted.lines:
        item = items.get(line.item_id)
        if item is None or item.status != "active":
            name = item.name if item else "A line"
            raise AppError(
                f"{name} is not in your price list any more.", code="changed", status=409
            )
        if item.price_minor != line.price_minor:
            now = format_money(item.price_minor, company.currency)
            before = format_money(line.price_minor, company.currency)
            raise AppError(
                f"You changed the price of {item.name}: it was {before} and is {now} now.",
                code="price_changed",
                status=409,
            )
    return Impact()


def _items(company_id: uuid.UUID, wanted: QuoteIn) -> dict[uuid.UUID, PriceItem]:
    ids = [line.item_id for line in wanted.lines]
    query = scoped(PriceItem, company_id).where(PriceItem.id.in_(ids))
    return {
        item.id: item
        for item in db.session.scalars(query.execution_options(populate_existing=True))
    }


def send_quote(
    company_id: uuid.UUID, wanted: QuoteIn, actor: Actor, *, on: date | None = None
) -> dict[str, Any]:
    """Save the quote with its number. "Send" is what the owner does with the letter.
    ``on`` is a day in the past, for made-up records."""
    with transaction():
        company = get_company(company_id)
        # Two requests for one enquiry: the second one waits here and finds the first quote
        enquiry = db.session.scalar(
            scoped(Enquiry, company_id).where(Enquiry.id == wanted.enquiry_id).with_for_update()
        )
        check_quote(company_id, wanted, on)
        for old in db.session.scalars(
            scoped(Quote, company_id).where(Quote.enquiry_id == enquiry.id, Quote.status == "sent")
        ):
            old.status = "replaced"
        db.session.flush()
        items = _items(company_id, wanted)
        origin = origin_for(company, actor)
        quote = Quote(
            id=uuid.uuid4(),
            company_id=company_id,
            number=next_number(company_id, Quote.number),
            enquiry_id=enquiry.id,
            contact_id=enquiry.contact_id,
            quoted_on=on or today_in(company),
            valid_until=wanted.valid_until,
            discount_percent=wanted.discount_percent,
            total_minor=wanted.total_minor,
            letter=wanted.letter,
            payment_way=wanted.payment_way,
            status="sent",
            data_origin=origin,
        )
        db.session.add(quote)
        db.session.flush()
        for position, line in enumerate(wanted.lines, 1):
            item = items[line.item_id]
            db.session.add(
                QuoteLine(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    quote_id=quote.id,
                    position=position,
                    price_item_id=item.id,
                    name=item.name,
                    unit=item.unit,
                    quantity=line.quantity,
                    price_minor=line.price_minor,
                    data_origin=origin,
                )
            )
        for position, part in enumerate(wanted.parts, 1):
            db.session.add(
                JobPart(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    quote_id=quote.id,
                    position=position,
                    key=part.key,
                    amount_minor=part.amount_minor,
                    data_origin=origin,
                )
            )
        db.session.flush()
        details = {
            "number": quote.number,
            "enquiry_id": enquiry.id,
            "total_minor": quote.total_minor,
            "discount_percent": quote.discount_percent,
        }
        note(company_id, "cw.quote_saved", QUOTE, quote.id, actor, details)
        client = get_contact(company_id, enquiry.contact_id)
    total = format_money(wanted.total_minor, company.currency)
    return {
        "headline": f"Quote {quote.number} for {client.name} over {total} is ready. Copy the "
        "letter and send it yourself.",
        "quote_id": str(quote.id),
        "letter": wanted.letter,
    }


def next_number(company_id: uuid.UUID, column: Any) -> int:
    """The next one without a gap. The row of the pack is the lock for all numbers: whoever
    comes second waits until the first number is saved, or given back."""
    db.session.execute(
        select(CompanyPack.id)
        .where(CompanyPack.company_id == company_id, CompanyPack.pack_key == PACK)
        .with_for_update()
    )
    model = column.class_
    last = db.session.scalar(select(func.max(column)).where(model.company_id == company_id))
    return (last or 0) + 1


# --- Reading ------------------------------------------------------------------------------


def get_quote(company_id: uuid.UUID, quote_id: uuid.UUID, *, lock: bool = False) -> Quote:
    query = scoped(Quote, company_id).where(Quote.id == quote_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    quote = db.session.scalar(query)
    if quote is None:
        raise NotFoundError("We could not find that quote.", code="quote_not_found")
    return quote


def current_quote(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> Quote | None:
    """The quote that still counts: accepted, or sent and not too old."""
    today = today_in(get_company(company_id))
    query = scoped(Quote, company_id).where(
        Quote.enquiry_id == enquiry_id, Quote.status.in_(("sent", "accepted"))
    )
    quote = db.session.scalar(query)
    return quote if quote and (quote.status == "accepted" or not too_old(quote, today)) else None


def too_old(quote: Quote, today: date) -> bool:
    return quote.status == "sent" and quote.valid_until < today


def lines_of(company_id: uuid.UUID, quote_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[QuoteLine]]:
    found: dict[uuid.UUID, list[QuoteLine]] = {each: [] for each in quote_ids}
    query = scoped(QuoteLine, company_id).where(QuoteLine.quote_id.in_(quote_ids))
    for line in db.session.scalars(query.order_by(QuoteLine.position)):
        found[line.quote_id].append(line)
    return found


def expired_text(quote: Quote) -> str:
    return f"Quote {quote.number} was valid until {spoken_date(quote.valid_until)}."


SEND_QUOTE_ACTION = Action(
    name=SEND_QUOTE,
    label="Give a quote to a client",
    allows="Prepare a quote for a client, after you say yes",
    arguments=QuoteIn,
    impact=check_quote,
    carry_out=send_quote,
    pack=PACK,
)
