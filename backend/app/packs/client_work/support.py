"""A message from a client that nobody was waiting for (S33-04).

The owner pastes it in one box. Code decides where it goes before any AI reads it: an answer to
the finished work goes to the Delivery manager, an answer to the Receptionist's questions goes
back to the Receptionist, anything else is for the Support agent. A complaint or a refund wish
reaches the owner and the AI writes no answer to it. Nothing is sent from the app (D103)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.packs.client_work import deliveries, orders
from app.packs.client_work.history import note
from app.packs.client_work.models import Delivery, Enquiry, OrderDetail, Quote, SupportItem
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records.contacts import get_contact

ITEM = "cw_support_item"
WROTE, SORTED = "cw.client_wrote", "cw.support_sorted"
LONGEST_WORDS = 2000


def get_item(company_id: uuid.UUID, item_id: uuid.UUID, *, lock: bool = False) -> SupportItem:
    query = scoped(SupportItem, company_id).where(SupportItem.id == item_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    item = db.session.scalar(query)
    if item is None:
        raise AppError("We could not find that message.", code="support_not_found", status=404)
    return item


def list_items(company_id: uuid.UUID, *, only_open: bool = False) -> list[SupportItem]:
    query = scoped(SupportItem, company_id).order_by(SupportItem.seq.desc()).limit(100)
    if only_open:
        query = query.where(SupportItem.state.in_(("open", "answered")))
    return list(db.session.scalars(query))


def _waiting_delivery(company_id: uuid.UUID, contact_id: uuid.UUID) -> Delivery | None:
    return db.session.scalar(
        scoped(Delivery, company_id)
        .join(Quote, Quote.id == Delivery.quote_id)
        .where(Quote.contact_id == contact_id, Delivery.state.in_(("sent", "no_answer")))
        .order_by(Delivery.sent_on.desc().nulls_last(), Delivery.seq.desc())
        .limit(1)
    )


def _waiting_order(company_id: uuid.UUID, contact_id: uuid.UUID) -> Enquiry | None:
    return db.session.scalar(
        scoped(Enquiry, company_id)
        .join(OrderDetail, OrderDetail.enquiry_id == Enquiry.id)
        .where(Enquiry.contact_id == contact_id, OrderDetail.state == "waiting_for_client")
        .order_by(Enquiry.received_on.desc(), Enquiry.seq.desc())
        .limit(1)
    )


def route(
    company_id: uuid.UUID, contact_id: uuid.UUID, text: str, *, actor: Actor
) -> dict[str, Any]:
    """Where a pasted message goes. Code decides, in this order, from the records."""
    text = text.strip()
    if not text:
        raise ValidationFailedError("Paste what the client wrote.")
    if len(text.split()) > LONGEST_WORDS:
        raise ValidationFailedError("This is too long. Paste the part that matters.")
    get_contact(company_id, contact_id)
    delivery = _waiting_delivery(company_id, contact_id)
    if delivery is not None:
        deliveries.client_answered(company_id, delivery.id, text, actor=actor)
        return {"to": "delivery", "id": delivery.id, "quote_id": delivery.quote_id}
    enquiry = _waiting_order(company_id, contact_id)
    if enquiry is not None:
        orders.add_client_answer(company_id, enquiry.id, text, actor=actor)
        return {"to": "order", "id": enquiry.id}
    with transaction():
        company = get_company(company_id)
        item = SupportItem(
            id=uuid.uuid4(),
            company_id=company_id,
            contact_id=contact_id,
            text=text,
            written_on=today_in(company),
            data_origin=origin_for(company, actor),
        )
        db.session.add(item)
        db.session.flush()
        note(company_id, WROTE, ITEM, item.id, actor, {})
    return {"to": "support", "id": item.id}


def mark(company_id: uuid.UUID, item_id: uuid.UUID, state: str, *, actor: Actor) -> SupportItem:
    """The owner sent the answer ("sent") or dealt with the message ("done")."""
    if state not in ("sent", "done"):
        raise ValidationFailedError("Say sent or done.")
    with transaction():
        item = get_item(company_id, item_id, lock=True)
        if item.state in ("sent", "done"):
            return item
        item.state = state
        db.session.flush()
        note(company_id, f"cw.support_{state}", ITEM, item.id, actor, {})
    return item


def jobs_of_contact(company_id: uuid.UUID, contact_id: uuid.UUID) -> list[Quote]:
    return list(
        db.session.scalars(
            select(Quote)
            .where(
                Quote.company_id == company_id,
                Quote.contact_id == contact_id,
                Quote.status.in_(("accepted", "sent")),
            )
            .order_by(Quote.number.desc())
            .limit(10)
        )
    )
