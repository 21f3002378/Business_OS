"""The order on an enquiry: what Meera read from the client's texts, what is still missing, and
what the client answered (S31-02).

Every write is one transaction with its audit row and its event (``history.note``). The owner's
own correction of a detail is the owner's entry and needs no approval (D81); nothing here sends
anything out of the app (D103)."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from typing import Any

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.abilities.forms import Form
from app.engine.abilities.values import read_value
from app.extensions import db
from app.packs.client_work.enquiries import LONGEST_TEXT, get_enquiry
from app.packs.client_work.history import note
from app.packs.client_work.models import Enquiry, EnquiryMessage, OrderDetail
from app.services.company.companies import get_company, origin_for, today_in

ENQUIRY = "cw_enquiry"


def order_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> OrderDetail | None:
    return db.session.scalar(
        scoped(OrderDetail, company_id).where(OrderDetail.enquiry_id == enquiry_id)
    )


def orders_of(company_id: uuid.UUID, enquiry_ids: list[uuid.UUID]) -> dict[uuid.UUID, OrderDetail]:
    found = db.session.scalars(
        scoped(OrderDetail, company_id).where(OrderDetail.enquiry_id.in_(enquiry_ids))
    )
    return {row.enquiry_id: row for row in found}


def messages_of(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> list[EnquiryMessage]:
    return list(
        db.session.scalars(
            scoped(EnquiryMessage, company_id)
            .where(EnquiryMessage.enquiry_id == enquiry_id)
            .order_by(EnquiryMessage.seq)
        )
    )


def texts_of(enquiry: Enquiry, messages: list[EnquiryMessage]) -> list[dict[str, Any]]:
    """The client's first text and everything after it, in the order it was written."""
    first = {"by": "client", "text": enquiry.text, "on": enquiry.received_on.isoformat()}
    return [
        first,
        *(
            {"by": each.by, "text": each.text, "on": each.written_on.isoformat()}
            for each in messages
        ),
    ]


def hash_of(texts: list[dict[str, Any]]) -> str:
    return hashlib.sha256(json.dumps(texts, sort_keys=True).encode()).hexdigest()


def _clean(text: str, what: str) -> str:
    text = text.strip()
    if not text:
        raise ValidationFailedError(
            f"Paste {what}.", fields=[{"field": "text", "message": "It is empty."}]
        )
    if len(text) > LONGEST_TEXT:
        raise ValidationFailedError(
            f"This text is too long. At most {LONGEST_TEXT} characters.",
            fields=[{"field": "text", "message": "Too long."}],
        )
    return text


def add_client_answer(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, text: str, *, actor: Actor, on: date | None = None
) -> EnquiryMessage:
    """What the client answered. It is read again by the Receptionist (event cw.client_answered)."""
    text = _clean(text, "what the client answered")
    with transaction():
        company = get_company(company_id)
        enquiry = get_enquiry(company_id, enquiry_id)
        message = EnquiryMessage(
            id=uuid.uuid4(),
            company_id=company_id,
            enquiry_id=enquiry.id,
            by="client",
            text=text,
            written_on=on or today_in(company),
            data_origin=origin_for(company, actor),
        )
        db.session.add(message)
        order = order_of(company_id, enquiry.id)
        if order is not None and order.state != "complete":
            order.state = "reading"
            order.reason = None
        db.session.flush()
        note(
            company_id,
            "cw.client_answered",
            ENQUIRY,
            enquiry.id,
            actor,
            {"message_id": message.id, "characters": len(text)},
        )
        return message


def questions_text(order: OrderDetail) -> str:
    """One text for the client, to copy into WhatsApp. The app sends nothing (D103)."""
    return "\n".join(f"• {question}" for question in order.questions.values())


def mark_questions_sent(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor, on: date | None = None
) -> EnquiryMessage:
    """The owner says they sent the questions: they become a message of the business."""
    with transaction():
        company = get_company(company_id)
        enquiry = get_enquiry(company_id, enquiry_id)
        order = order_of(company_id, enquiry.id)
        if order is None or not order.questions:
            raise AppError("There are no questions to send.", code="no_questions", status=409)
        if any(
            each.by == "business" and each.text == questions_text(order)
            for each in messages_of(company_id, enquiry.id)
        ):
            raise AppError("You said so already.", code="already_sent", status=409)
        message = EnquiryMessage(
            id=uuid.uuid4(),
            company_id=company_id,
            enquiry_id=enquiry.id,
            by="business",
            text=questions_text(order),
            written_on=on or today_in(company),
            data_origin=origin_for(company, actor),
        )
        db.session.add(message)
        db.session.flush()
        note(
            company_id,
            "cw.questions_sent",
            ENQUIRY,
            enquiry.id,
            actor,
            {"message_id": message.id, "questions": len(order.questions)},
        )
        return message


def change_value(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    field: str,
    words: str,
    *,
    form: Form,
    actor: Actor,
    option: str = "",
) -> OrderDetail:
    """The owner's own entry for one detail. It counts at once; the quote may start from it."""
    words = words.strip()
    with transaction():
        enquiry = get_enquiry(company_id, enquiry_id)
        order = order_of(company_id, enquiry.id)
        spec = form.field(field)
        if order is None or spec is None:
            raise AppError("There is no such detail on this order.", code="no_detail", status=404)
        today = today_in(get_company(company_id))
        value, wrong = read_value(spec, words, option, today) if words else (None, None)
        if wrong:
            raise ValidationFailedError(
                wrong.split(": ", 1)[-1], fields=[{"field": "words", "message": wrong}]
            )
        details = dict(order.details)
        if words:
            details[field] = {"words": words, "value": value, "by": "owner"}
        else:
            details.pop(field, None)
        order.details = details
        order.missing = [
            each.key for each in form.fields if each.required and each.key not in details
        ]
        order.questions = {key: q for key, q in order.questions.items() if key in order.missing}
        db.session.flush()
        note(
            company_id,
            "cw.order_changed",
            ENQUIRY,
            enquiry.id,
            actor,
            {"field": field, "by": "owner"},
        )
        return order
