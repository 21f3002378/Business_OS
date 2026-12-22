"""Enquiries: what a client wrote, and how far the work on it is."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.dialects.postgresql import insert

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.delegation import held_up_by
from app.extensions import db
from app.models.contact import Contact
from app.models.work import Task
from app.packs.client_work.history import note
from app.packs.client_work.models import Enquiry, JobPart, OrderDetail, Quote
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records.contacts import create_contact, get_contact_for_order
from app.services.work import tasks

ENQUIRY = "cw_enquiry"
QUOTE_WORK = "cw.quote"
# Who can be a client of a new enquiry. An imported customer is one too
CLIENT_KINDS = ("client", "customer")
LONGEST_TEXT = 4000


@dataclass(frozen=True)
class NewClient:
    name: str
    email: str | None = None
    phone: str | None = None


def add_enquiry(
    company_id: uuid.UUID,
    *,
    client: uuid.UUID | NewClient,
    text: str,
    actor: Actor,
    request_id: uuid.UUID | None = None,
    on: date | None = None,
) -> tuple[Enquiry, bool]:
    """The enquiry, and whether it is new. The same ``request_id`` gives the first one."""
    text = text.strip()
    if not text:
        raise ValidationFailedError(
            "Paste what the client wrote.", fields=[{"field": "text", "message": "It is empty."}]
        )
    if len(text) > LONGEST_TEXT:
        raise ValidationFailedError(
            f"This text is too long. Keep the part about the work, at most {LONGEST_TEXT} "
            "characters.",
            fields=[{"field": "text", "message": "Too long."}],
        )
    with transaction():
        company = get_company(company_id)
        if request_id and (same := _by_request(company_id, request_id)):
            return same, False
        if isinstance(client, NewClient):
            contact = _client_called(company_id, client) or create_contact(
                company_id,
                kind="client",
                name=client.name,
                email=client.email,
                phone=client.phone,
                actor=actor,
            )
        else:
            contact = get_contact_for_order(company_id, client, CLIENT_KINDS)
        enquiry_id = db.session.scalar(
            insert(Enquiry)
            .values(
                id=uuid.uuid4(),
                company_id=company_id,
                contact_id=contact.id,
                text=text,
                received_on=on or today_in(company),
                request_id=request_id,
                data_origin=origin_for(company, actor),
            )
            .on_conflict_do_nothing(index_elements=["company_id", "request_id"])
            .returning(Enquiry.id)
        )
        if enquiry_id is None:
            return _by_request(company_id, request_id), False
        details = {"contact_id": contact.id, "characters": len(text)}
        note(company_id, "cw.enquiry_added", ENQUIRY, enquiry_id, actor, details)
        return get_enquiry(company_id, enquiry_id), True


INTERNAL_WORDS = "Work asked for by another team."


def make_internal_order(
    company_id: uuid.UUID, settings: Mapping[str, Any], parent: Mapping[str, str]
) -> dict[str, str]:
    """The subject of a child run that one team asks of another: an order whose client is the
    company itself (S36-06). It has a title and the run that asked for it; it never gets a
    quote, an invoice or a payment."""
    actor = Actor.system()
    with transaction():
        company = get_company(company_id)
        name = f"{company.name} (our own teams)"
        contact = _client_called(company_id, NewClient(name)) or create_contact(
            company_id, kind="client", name=name, email=None, phone=None, actor=actor
        )
        title = str(settings.get("title") or INTERNAL_WORDS)[:LONGEST_TEXT]
        enquiry = Enquiry(
            id=uuid.uuid4(),
            company_id=company_id,
            contact_id=contact.id,
            text=title,
            received_on=today_in(company),
            internal=True,
            data_origin=origin_for(company, actor),
        )
        db.session.add(enquiry)
        db.session.flush()
        details = {"contact_id": contact.id, "internal": True, "asked_by": dict(parent)}
        note(company_id, "cw.internal_order_made", ENQUIRY, enquiry.id, actor, details)
    return {"enquiry_id": str(enquiry.id)}


def _by_request(company_id: uuid.UUID, request_id: uuid.UUID) -> Enquiry | None:
    return db.session.scalar(scoped(Enquiry, company_id).where(Enquiry.request_id == request_id))


def _client_called(company_id: uuid.UUID, client: NewClient) -> Contact | None:
    """A client who is known with the same name and the same phone or email, if any was given.
    Two people can share a name, so a name alone is not enough when the details differ."""
    name = " ".join(client.name.split()).casefold()
    query = scoped(Contact, company_id).where(
        Contact.kind.in_(CLIENT_KINDS), Contact.status == "active"
    )
    return next(
        (
            contact
            for contact in db.session.scalars(query.order_by(Contact.created_at, Contact.id))
            if contact.name.casefold() == name
            and (client.email or None) in (None, contact.email)
            and (client.phone or None) in (None, contact.phone)
        ),
        None,
    )


def get_enquiry(company_id: uuid.UUID, enquiry_id: uuid.UUID) -> Enquiry:
    enquiry = db.session.scalar(scoped(Enquiry, company_id).where(Enquiry.id == enquiry_id))
    if enquiry is None:
        raise NotFoundError("We could not find that enquiry.", code="enquiry_not_found")
    return enquiry


def list_enquiries(
    company_id: uuid.UUID, *, cursor: str | None = None, limit: int | None = None
) -> Page:
    query = scoped(Enquiry, company_id)
    return paginate(query, [Enquiry.seq], cursor=cursor, limit=limit, newest_first=True)


# --- How far is it? -----------------------------------------------------------------------


@dataclass(frozen=True)
class Progress:
    """``stage`` is the next thing that has to happen, for the page of the owner."""

    stage: str
    quote: Quote | None = None
    parts: tuple[JobPart, ...] = ()
    # The open work on a quote, and what holds it up
    task: Task | None = None
    stuck: Task | None = None


def progress_of(company_id: uuid.UUID, enquiries: list[Enquiry]) -> dict[uuid.UUID, Progress]:
    """Calculated from the tasks, the quotes and the parts every time, never stored."""
    ids = [enquiry.id for enquiry in enquiries]
    quotes: dict[uuid.UUID, Quote] = {}
    query = scoped(Quote, company_id).where(Quote.enquiry_id.in_(ids)).order_by(Quote.number)
    for quote in db.session.scalars(query):
        # The newest counts
        quotes[quote.enquiry_id] = quote
    parts: dict[uuid.UUID, list[JobPart]] = {}
    quote_ids = [quote.id for quote in quotes.values()]
    query = scoped(JobPart, company_id).where(JobPart.quote_id.in_(quote_ids))
    for part in db.session.scalars(query.order_by(JobPart.position)):
        parts.setdefault(part.quote_id, []).append(part)
    about = Task.input["enquiry_id"].astext
    work = {
        uuid.UUID(task.input["enquiry_id"]): task
        for task in db.session.scalars(
            scoped(Task, company_id).where(
                Task.type == QUOTE_WORK,
                about.in_([str(each) for each in ids]),
                Task.status.not_in(tasks.FINISHED),
            )
        )
    }
    stuck = held_up_by(company_id, [task.id for task in work.values()])
    reading = {
        row.enquiry_id: row.state
        for row in db.session.scalars(
            scoped(OrderDetail, company_id).where(OrderDetail.enquiry_id.in_(ids))
        )
    }
    return {
        each: _progress(
            quotes.get(each),
            tuple(parts.get(quotes[each].id, ())) if each in quotes else (),
            work.get(each),
            stuck,
            reading.get(each),
        )
        for each in ids
    }


def _progress(
    quote: Quote | None,
    parts: tuple[JobPart, ...],
    task: Task | None,
    stuck: dict[uuid.UUID, Any],
    order_state: str | None = None,
) -> Progress:
    if task:
        held_up = task if task.status in ("needs_help", "failed") else stuck.get(task.id)
        if held_up and held_up.status != "retry_scheduled":
            return Progress("needs_help", quote, parts, task, held_up)
        waits = task.status == "waiting_approval"
        return Progress("to_approve" if waits else "preparing", quote, parts, task)
    if quote is None:
        # Before the quote: what the Receptionist found out (S31-02)
        if order_state in ("reading", "waiting_for_client", "needs_owner"):
            return Progress(order_state)
        return Progress("new")
    if quote.status != "accepted":
        return Progress("quoted" if quote.status == "sent" else quote.status, quote, parts)
    finished = all(part.done_on for part in parts)
    return Progress("finished" if finished else "job", quote, parts)
