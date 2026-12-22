"""API of the finished work, the client's answers and the messages that nobody was waiting for
(S33-02, S33-04). Owner only, like all of the pack: the amounts are the owner's (D29)."""

from __future__ import annotations

import uuid
from datetime import date

from flask import g, request
from flask_security import auth_required
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.spec import spec
from app.core.scope import company_access, scoped
from app.engine.packs import pack_required
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work import deliveries, support
from app.packs.client_work.api import _ERRORS, BASE, TAGS, _actor, bp
from app.packs.client_work.enquiries import get_enquiry
from app.packs.client_work.models import Delivery, Quote, SupportItem
from app.packs.client_work.quotes import PACK, get_quote
from app.services.company.companies import get_company, today_in


class _In(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class DeliveryOut(BaseModel):
    id: uuid.UUID
    round: int
    label: str
    text: str
    plain: bool
    link: str
    state: str
    sent_on: date | None
    answered_on: date | None
    client_words: str
    sorted_as: str | None
    nudge: str
    waiting_days: int


class DeliveryPanelOut(BaseModel):
    quote_id: uuid.UUID | None
    rounds_included: int
    can_deliver_now: bool
    deliveries: list[DeliveryOut]


class SentIn(_In):
    text: str | None = Field(default=None, max_length=4000)
    link: str | None = Field(default=None, max_length=500)


class AnswerTextIn(_In):
    text: str = Field(min_length=1, max_length=12000)


class ChangesIn(_In):
    free: bool = False
    extra_minor: int | None = Field(default=None, ge=1, le=100_000_000_00)


class SupportIn(_In):
    contact_id: uuid.UUID
    text: str = Field(min_length=1, max_length=12000)


class SupportMarkIn(_In):
    state: str = Field(pattern="^(sent|done)$")


class SupportItemOut(BaseModel):
    id: uuid.UUID
    contact_id: uuid.UUID
    client: str
    text: str
    written_on: date
    sorted_as: str | None
    for_the_owner: bool
    answer: str | None
    not_known: bool
    state: str


class SupportListOut(BaseModel):
    items: list[SupportItemOut]


class RoutedOut(BaseModel):
    to: str = Field(description="delivery, order or support")
    id: uuid.UUID
    quote_id: uuid.UUID | None = None


def label_of(number: int) -> str:
    return "First cut" if number == 1 else f"Changes, round {number - 1}"


def _delivery_out(delivery: Delivery, today: date) -> DeliveryOut:
    return DeliveryOut(
        id=delivery.id,
        round=delivery.round,
        label=label_of(delivery.round),
        text=delivery.text,
        plain=delivery.plain,
        link=delivery.link,
        state=delivery.state,
        sent_on=delivery.sent_on,
        answered_on=delivery.answered_on,
        client_words=delivery.client_words,
        sorted_as=delivery.sorted_as,
        nudge=str(delivery.attributes.get("nudge", "")),
        waiting_days=deliveries.waiting_since(delivery, today) if delivery.state != "ok" else 0,
    )


def _panel(quote: Quote | None) -> DeliveryPanelOut:
    if quote is None or quote.status != "accepted":
        return DeliveryPanelOut(
            quote_id=None, rounds_included=0, can_deliver_now=False, deliveries=[]
        )
    today = today_in(get_company(g.company_id))
    found = deliveries.deliveries_of(g.company_id, [quote.id])
    return DeliveryPanelOut(
        quote_id=quote.id,
        rounds_included=quote.rounds_included,
        can_deliver_now=deliveries.waits_for_delivery(g.company_id, quote.id),
        deliveries=[_delivery_out(each, today) for each in found],
    )


def _panel_of_delivery(delivery_id: uuid.UUID) -> DeliveryPanelOut:
    delivery = deliveries.get_delivery(g.company_id, delivery_id)
    return _panel(get_quote(g.company_id, delivery.quote_id))


@bp.get(f"{BASE}/enquiries/<uuid:enquiry_id>/delivery")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=DeliveryPanelOut, **_ERRORS), tags=TAGS)
def delivery_panel(company_id, enquiry_id):
    """The finished work of this job and the rounds after it."""
    from app.packs.client_work.quotes import current_quote

    get_enquiry(g.company_id, enquiry_id)
    return _panel(current_quote(g.company_id, enquiry_id))


@bp.post(f"{BASE}/quotes/<uuid:quote_id>/deliver-now")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=DeliveryPanelOut, **_ERRORS), tags=TAGS)
def deliver_now(company_id, quote_id):
    """The owner says that the work is finished, whatever the pieces say."""
    deliveries.job_ready(g.company_id, quote_id, actor=_actor(), force=True)
    return _panel(get_quote(g.company_id, quote_id))


@bp.post(f"{BASE}/deliveries/<uuid:delivery_id>/sent")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=SentIn, resp=Response(HTTP_200=DeliveryPanelOut, **_ERRORS), tags=TAGS)
def delivery_sent(company_id, delivery_id):
    """The owner sent the message to the client, outside the app."""
    body: SentIn = request.context.json
    deliveries.mark_sent(g.company_id, delivery_id, actor=_actor(), text=body.text, link=body.link)
    return _panel_of_delivery(delivery_id)


@bp.post(f"{BASE}/deliveries/<uuid:delivery_id>/answer")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=AnswerTextIn, resp=Response(HTTP_200=DeliveryPanelOut, **_ERRORS), tags=TAGS)
def delivery_answer(company_id, delivery_id):
    """What the client wrote back, pasted by the owner. The Delivery manager sorts it."""
    body: AnswerTextIn = request.context.json
    deliveries.client_answered(g.company_id, delivery_id, body.text, actor=_actor())
    return _panel_of_delivery(delivery_id)


@bp.post(f"{BASE}/deliveries/<uuid:delivery_id>/client-ok")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=DeliveryPanelOut, **_ERRORS), tags=TAGS)
def delivery_ok(company_id, delivery_id):
    """The client said yes to the finished work; the owner writes it down."""
    from flask_security import current_user

    deliveries.write_down_ok(g.company_id, delivery_id, actor=_actor(), user_id=current_user.id)
    return _panel_of_delivery(delivery_id)


@bp.post(f"{BASE}/deliveries/<uuid:delivery_id>/changes")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=ChangesIn, resp=Response(HTTP_200=DeliveryPanelOut, **_ERRORS), tags=TAGS)
def delivery_changes(company_id, delivery_id):
    """The client wants changes: the editor gets a new piece of work at once."""
    from flask_security import current_user

    body: ChangesIn = request.context.json
    deliveries.give_round(
        g.company_id,
        delivery_id,
        actor=_actor(),
        user_id=current_user.id,
        free=body.free,
        extra_minor=body.extra_minor,
    )
    return _panel_of_delivery(delivery_id)


# --- Messages that nobody was waiting for ---------------------------------------------------


def _item_out(item: SupportItem, names: dict[uuid.UUID, str]) -> SupportItemOut:
    return SupportItemOut(
        id=item.id,
        contact_id=item.contact_id,
        client=names.get(item.contact_id, ""),
        text=item.text,
        written_on=item.written_on,
        sorted_as=item.sorted_as,
        for_the_owner=item.for_the_owner,
        answer=item.answer,
        not_known=item.not_known,
        state=item.state,
    )


def _list() -> SupportListOut:
    items = support.list_items(g.company_id)
    names = {
        contact.id: contact.name
        for contact in db.session.scalars(
            scoped(Contact, g.company_id).where(Contact.id.in_({each.contact_id for each in items}))
        )
    }
    return SupportListOut(items=[_item_out(each, names) for each in items])


@bp.get(f"{BASE}/support")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=SupportListOut, **_ERRORS), tags=TAGS)
def support_list(company_id):
    """What clients wrote after the sale, newest first."""
    return _list()


@bp.post(f"{BASE}/support")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=SupportIn, resp=Response(HTTP_201=RoutedOut, **_ERRORS), tags=TAGS)
def support_add(company_id):
    """Paste what a client wrote. Code decides where it goes."""
    body: SupportIn = request.context.json
    routed = support.route(g.company_id, body.contact_id, body.text, actor=_actor())
    return RoutedOut(**routed), 201


@bp.post(f"{BASE}/support/<uuid:item_id>/mark")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=SupportMarkIn, resp=Response(HTTP_200=SupportListOut, **_ERRORS), tags=TAGS)
def support_mark(company_id, item_id):
    """The owner sent the answer, or dealt with the message."""
    body: SupportMarkIn = request.context.json
    support.mark(g.company_id, item_id, body.state, actor=_actor())
    return _list()
