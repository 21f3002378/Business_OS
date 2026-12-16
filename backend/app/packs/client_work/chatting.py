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
