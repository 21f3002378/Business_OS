"""The receiver ``cw.enquiry_order`` (S31-03): where the Receptionist's reading goes.

``gather`` collects the client's texts (names hidden). ``keep`` writes the order and decides what
happens next: a complete order starts Kabir's quote, an incomplete one waits for the client with
the questions ready for the owner, anything else is for the owner to look at. A client's text is
data and never an instruction; nothing here sends anything out of the app (D103)."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.errors import AppError
from app.core.hide import hide_names
from app.core.history import Actor
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.contact import Contact
from app.packs.client_work import orders
from app.packs.client_work.enquiries import get_enquiry, progress_of
from app.packs.client_work.history import note
from app.packs.client_work.leading import prepare_quote
from app.packs.client_work.models import OrderDetail
from app.packs.client_work.prices import price_list
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records.contacts import without_people

KEY = "cw.enquiry_order"
THE_CLIENT = "the client"
NO_PRICES = "Add your prices first; then the quote starts."
NOT_AN_ORDER = "This does not look like an order."


def _enquiry_id(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["event"]["id"]))


def _texts(context: TaskContext) -> tuple[list[dict[str, Any]], str]:
    """The texts as the model reads them, and the hash of the texts as they were written."""
    enquiry = get_enquiry(context.company_id, _enquiry_id(context))
    written = orders.texts_of(enquiry, orders.messages_of(context.company_id, enquiry.id))
    client = db.session.get_one(Contact, enquiry.contact_id)
    shown = [
        each
        | {
            "text": without_people(
                context.company_id,
                hide_names(each["text"], {client.name: THE_CLIENT}, least_words=1),
            )
        }
        for each in written
    ]
    return shown, orders.hash_of(written)


def gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    texts, digest = _texts(context)
    before = orders.order_of(context.company_id, _enquiry_id(context))
    # The same texts are never read twice
    if before is not None and before.texts_hash == digest and before.state != "reading":
        return None
    company = get_company(context.company_id)
    return {"texts": texts, "today": today_in(company).isoformat()}


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    enquiry_id = _enquiry_id(context)
    _, digest = _texts(context)
    actor = Actor(kind="member", id=str(context.member_id))
    reason: str | None = None
    if result.get("is_it") == "other":
        state, reason = "needs_owner", NOT_AN_ORDER
    elif result.get("for_the_owner") or result.get("dropped"):
        state = "needs_owner"
        reason = (
            "The client asked for something that only you can answer."
            if result.get("for_the_owner")
            else "Part of the reading could not be checked."
        )
    elif result["complete"]:
        state = "complete"
    else:
        state = "waiting_for_client"
    with transaction():
        company = get_company(context.company_id)
        order = orders.order_of(context.company_id, enquiry_id)
        if order is None:
            order = OrderDetail(
                id=uuid.uuid4(),
                company_id=context.company_id,
                enquiry_id=enquiry_id,
                form_key=result["form"],
                form_version=result["form_version"],
                details={},
                missing=[],
                questions={},
                texts_hash=digest,
                state=state,
                data_origin=origin_for(company, actor),
            )
            db.session.add(order)
        # What the owner wrote by hand stays, whatever a later reading says
        kept = {k: v for k, v in order.details.items() if v.get("by") == "owner"}
        order.form_key = result["form"]
        order.form_version = result["form_version"]
        order.details = result["values"] | kept
        order.missing = [key for key in result["missing"] if key not in kept]
        order.questions = {k: q for k, q in result["questions"].items() if k in order.missing}
        order.for_the_owner = result.get("for_the_owner") or ""
        order.language = result["language"]
        order.texts_hash = digest
        order.reason = reason
        order.state = "complete" if state == "waiting_for_client" and not order.missing else state
        db.session.flush()
        note(
            context.company_id,
            "cw.order_read",
            orders.ENQUIRY,
            enquiry_id,
            actor,
            {
                "details": len(order.details),
                "missing": len(order.missing),
                "state": order.state,
            },
        )
        if order.state == "complete":
            _start_the_quote(context.company_id, enquiry_id, order, actor)
    return {"state": order.state, "reason": order.reason}


def _start_the_quote(
    company_id: uuid.UUID, enquiry_id: uuid.UUID, order: OrderDetail, actor: Actor
) -> None:
    """Kabir's quote starts by itself, once. No prices: the owner is told what to do."""
    enquiry = get_enquiry(company_id, enquiry_id)
    if progress_of(company_id, [enquiry])[enquiry.id].stage != "new":
        # A quote is on its way, or there is one: it starts exactly once
        return
    if not price_list(company_id):
        order.state, order.reason = "needs_owner", NO_PRICES
        return
    try:
        prepare_quote(
            company_id,
            enquiry_id,
            actor=actor,
            order={key: value["words"] for key, value in order.details.items()},
        )
    except AppError as error:
        if error.code == "no_prices":
            order.state, order.reason = "needs_owner", NO_PRICES
        elif error.code != "already_quoted":
            raise


def stopped(context: TaskContext, settings: Any, reason: str) -> None:
    """The reading cannot be done: the order says so, and does not stay "being read"."""
    with transaction():
        company = get_company(context.company_id)
        enquiry_id = _enquiry_id(context)
        order = orders.order_of(context.company_id, enquiry_id)
        if order is None:
            texts, digest = _texts(context)
            order = OrderDetail(
                id=uuid.uuid4(),
                company_id=context.company_id,
                enquiry_id=enquiry_id,
                form_key=getattr(settings, "form", "order"),
                form_version=1,
                texts_hash=digest,
                state="needs_owner",
                data_origin=origin_for(company, Actor.system()),
            )
            db.session.add(order)
        order.state, order.reason = "needs_owner", reason
        db.session.flush()
        note(
            context.company_id,
            "cw.order_stopped",
            orders.ENQUIRY,
            enquiry_id,
            Actor(kind="member", id=str(context.member_id)),
            {"state": "needs_owner"},
        )


RECEIVER = Receiver(KEY, gather, keep, stopped)


def finish_if_complete(company_id: uuid.UUID, enquiry_id: uuid.UUID, *, actor: Actor) -> None:
    """The owner corrected a detail by hand: when nothing is missing now, the order is complete
    and the quote starts, as after a reading."""
    with transaction():
        order = orders.order_of(company_id, enquiry_id)
        if order is None or order.missing or order.state in ("complete", "reading"):
            return
        order.state, order.reason = "complete", None
        _start_the_quote(company_id, enquiry_id, order, actor)
