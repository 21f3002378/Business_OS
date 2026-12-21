"""The room of an accepted job in the company chat (S19-02)."""

from __future__ import annotations

import uuid

from app.core.scope import scoped
from app.extensions import db
from app.models.chat import ChatRoom
from app.models.contact import Contact
from app.models.history import Event
from app.packs.client_work.quotes import get_quote
from app.services.talk import chat


def room_of(company_id: uuid.UUID, quote_id: uuid.UUID) -> ChatRoom:
    """The room of this job; it is made the first time somebody needs it."""
    quote = get_quote(company_id, quote_id)
    who = db.session.scalar(scoped(Contact, company_id).where(Contact.id == quote.contact_id))
    title = f"Job {quote.number}" + (f": {who.name}" if who else "")
    return chat.job_room(company_id, quote.id, title)


def open_job_room(event: Event) -> None:
    """The client said yes: the job gets a room."""
    room_of(event.company_id, uuid.UUID(str(event.payload["id"])))


# --- What the Receptionist did, in words the owner reads (S31-04) -------------------------


def order_line(event: Event) -> None:
    """One line in the chat from a saved event of an order, said by the Receptionist. It names
    the client and counts details; it never holds a price, a date or what the client wrote."""
    from app.packs.client_work.enquiries import get_enquiry
    from app.packs.client_work.models import OrderDetail
    from app.services.company import posts

    company_id, enquiry_id = event.company_id, uuid.UUID(str(event.payload["id"]))
    enquiry = get_enquiry(company_id, enquiry_id)
    client = db.session.get(Contact, enquiry.contact_id)
    name = client.name if client else "the client"
    order = db.session.scalar(
        scoped(OrderDetail, company_id).where(OrderDetail.enquiry_id == enquiry_id)
    )
    holder = posts.holder_of(company_id, "receptionist")
    if holder is None:
        return
    if event.type == "cw.order_read" and order is not None:
        text = f"{holder.display_name} read the order of {name}: {len(order.details)} details"
        text += f", {len(order.missing)} missing." if order.missing else ", nothing missing."
    elif event.type == "cw.questions_sent":
        text = f"The questions for {name} were sent."
    else:
        text = f"{name} answered a question."
    chat.post_line(
        company_id,
        chat.room_for_key(company_id, None, holder),
        text,
        by_member_id=holder.id if event.type == "cw.order_read" else None,
        owner_only=True,
        dedupe_key=f"{event.type}:{event.id}",
        details={"event": event.type},
    )


# --- What the Delivery manager and the Support agent did (S34-05) ----------------------------


def _client_name(company_id: uuid.UUID, contact_id: uuid.UUID | None) -> str:
    client = db.session.get(Contact, contact_id) if contact_id else None
    return client.name if client and client.company_id == company_id else "the client"


def _line(event: Event, holder, text: str) -> None:
    chat.post_line(
        event.company_id,
        chat.room_for_key(event.company_id, None, holder),
        text,
        by_member_id=holder.id,
        owner_only=True,
        dedupe_key=f"{event.type}:{event.id}",
        details={"event": event.type},
    )


def delivery_line(event: Event) -> None:
    """The message for the finished work is written. No amount, no text of the message."""
    from app.packs.client_work import deliveries
    from app.services.company import posts

    company_id = event.company_id
    holder = posts.holder_of(company_id, "delivery_manager")
    if holder is None:
        return
    delivery = deliveries.get_delivery(company_id, uuid.UUID(str(event.payload["id"])))
    quote = get_quote(company_id, delivery.quote_id)
    text = (
        f"{holder.display_name} wrote the message for the finished work of "
        f"{_client_name(company_id, quote.contact_id)}"
    )
    text += f", round {delivery.round}." if delivery.round > 1 else "."
    _line(event, holder, text)


def support_line(event: Event) -> None:
    """A client's message is sorted. What the client wrote stays on the card."""
    from app.packs.client_work import support
    from app.services.company import posts
    from app.services.company.specs import get_job

    company_id = event.company_id
    holder = posts.holder_of(company_id, "support_agent")
    if holder is None:
        return
    item = support.get_item(company_id, uuid.UUID(str(event.payload["id"])))
    labels = {
        each["key"]: each["label"]
        for work in get_job(holder.role_key or "support_agent").task_types
        for each in (work.settings or {}).get("sorts", [])
    }
    label = labels.get(item.sorted_as or "", item.sorted_as or "")
    text = (
        f"{holder.display_name} sorted a message from "
        f"{_client_name(company_id, item.contact_id)}: {label.lower()}."
    )
    if item.for_the_owner:
        text += " It is for you."
    _line(event, holder, text)
