"""The room of an accepted job in the company chat (S19-02)."""

from __future__ import annotations

import uuid

from app.core.scope import scoped
from app.extensions import db
from app.models.chat import ChatRoom
from app.models.contact import Contact
from app.models.history import Event
from app.packs.client_work.quotes import get_quote
from app.services import chat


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
    from app.services import posts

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
