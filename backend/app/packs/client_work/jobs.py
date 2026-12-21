"""A job: an accepted quote. The client's answer and "this part is done" come from the owner;
each of them makes Rohan prepare the invoice on the same day (research cards IT-4 and A8).
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any, Literal

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.workflows import members_by_role
from app.extensions import db
from app.models.history import Event
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.models.work import Task
from app.packs.client_work.figures import END, PART_LABELS, START
from app.packs.client_work.history import note
from app.packs.client_work.models import JobPart, Quote
from app.packs.client_work.quotes import QUOTE, expired_text, get_quote, too_old
from app.services.company.companies import get_company, today_in
from app.services.records import ledger
from app.services.records.contacts import get_contact
from app.services.records.ledger import Source
from app.services.work import tasks

INVOICE_WORK = "cw.invoice"
JOB_PART = "cw_job_part"
WHO_INVOICES = "finance_manager"

Answer = Literal["accepted", "declined"]


def _who_invoices(company_id: uuid.UUID):
    """The Finance manager. Without one the bill waits: say which post is missing (D124)."""
    member = members_by_role(company_id).get(WHO_INVOICES)
    if member is None:
        from app.core.errors import PostMissingError
        from app.services.company.posts import title_of

        raise PostMissingError(
            f"Nobody writes bills yet: there is no {title_of(WHO_INVOICES)}. "
            "Add one under Control, Team."
        )
    return member


def answer_quote(
    company_id: uuid.UUID,
    quote_id: uuid.UUID,
    answer: Answer,
    *,
    actor: Actor,
    even_if_late: bool = False,
    on: date | None = None,
) -> Quote:
    """What the client said. The same answer twice changes nothing.

    ``on`` is a day in the past, for made-up records: nobody starts to work because of it.
    """
    with transaction():
        quote = get_quote(company_id, quote_id, lock=True)
        if quote.status == answer:
            return quote
        if quote.status != "sent":
            told = {
                "accepted": "The client said yes to this already, so the job is running.",
                "declined": "The client said no to this. Prepare a new quote.",
                "replaced": "There is a newer quote for this enquiry.",
            }
            raise AppError(told[quote.status], code="already_answered", status=409)
        today = on or today_in(get_company(company_id))
        if answer == "accepted" and too_old(quote, today) and not even_if_late:
            raise AppError(
                f"{expired_text(quote)} Prepare a new quote, or say that you still accept it.",
                code="quote_too_old",
                status=409,
            )
        quote.status, quote.answered_on = answer, today
        details = {"number": quote.number, "on": today, "late": too_old(quote, today)}
        note(company_id, f"cw.quote_{answer}", QUOTE, quote.id, actor, details)
        if answer == "accepted":
            first = parts_of(company_id, quote.id)[0]
            if first.key == START:
                # The client's yes to the quote is also the yes to the start
                first.done_on = first.client_ok_on = today
                db.session.flush()
                if on is None:
                    _ask_for_invoice(company_id, quote, first, actor=actor)
    return quote


def mark_part_done(
    company_id: uuid.UUID, part_id: uuid.UUID, *, actor: Actor, on: date | None = None
) -> JobPart:
    """Half of the work, or all of it, is done. Twice counts once. ``on``: see above."""
    with transaction():
        part, quote = lock_part(company_id, part_id)
        if quote.status != "accepted":
            raise AppError("The client has not said yes yet.", code="no_job", status=409)
        if part.done_on:
            return part
        before = [p for p in parts_of(company_id, quote.id) if p.position < part.position]
        if not all(each.done_on for each in before):
            raise AppError("Another part comes first.", code="not_yet", status=409)
        for each in before:
            if each.client_ok_on is None:
                if on is None:
                    raise AppError(
                        "The client has not said yes to the part before. Write it down first.",
                        code="client_not_ok",
                        status=409,
                    )
                # A made-up record of a day in the past: nobody waits for anybody
                each.client_ok_on = on
        part.done_on = on or today_in(get_company(company_id))
        db.session.flush()
        details = {"quote_id": quote.id, "part": part.key, "on": part.done_on}
        note(company_id, "cw.part_done", JOB_PART, part.id, actor, details)
        if part.key == END:
            earn_what_is_held(company_id, quote, actor=actor, on=on)
        if on is None:
            _ask_for_invoice(company_id, quote, part, actor=actor)
    return part


def client_said_yes(
    company_id: uuid.UUID,
    part_id: uuid.UUID,
    *,
    actor: Actor,
    user_id: int | None = None,
    on: date | None = None,
) -> JobPart:
    """The client looked at a part of the work and said yes; the owner writes it down. Only
    after that may the next part start (S20-05). Twice is once."""
    with transaction():
        part, quote = lock_part(company_id, part_id)
        if quote.status != "accepted":
            raise AppError("The client has not said yes to the job yet.", code="no_job", status=409)
        if part.done_on is None:
            raise AppError("This part is not done yet.", code="not_done", status=409)
        if part.client_ok_on:
            return part
        today = today_in(get_company(company_id))
        day = on or today
        if day > today:
            raise AppError("This day is in the future.", code="future", status=422)
        part.client_ok_on, part.client_ok_by = day, user_id
        db.session.flush()
        note(
            company_id,
            "cw.part_client_ok",
            JOB_PART,
            part.id,
            actor,
            {"quote_id": quote.id, "part": part.key, "on": day},
        )
    return part


def prepare_invoice(company_id: uuid.UUID, part_id: uuid.UUID, *, actor: Actor) -> Task:
    """Once more, for example after the owner said no to the first one."""
    with transaction():
        part, quote = lock_part(company_id, part_id)
        return _ask_for_invoice(company_id, quote, part, actor=actor)


def _ask_for_invoice(company_id: uuid.UUID, quote: Quote, part: JobPart, *, actor: Actor) -> Task:
    """The caller holds the lock on the quote, so there is never more than one open task."""
    if not part.done_on:
        raise AppError("This part is not done yet.", code="not_yet", status=409)
    if part.invoice_number:
        raise AppError(
            f"Invoice {part.invoice_number} is there for this.", code="already_invoiced", status=409
        )
    earlier = invoice_tasks(company_id, [part.id]).get(part.id, [])
    still_open = [task for task in earlier if task.status not in tasks.FINISHED]
    if still_open:
        task = still_open[0]
        if task.status == "needs_help":
            return tasks.try_again(company_id, task.id, actor=actor)
        return task
    client = get_contact(company_id, quote.contact_id)
    task, _ = tasks.create_task(
        company_id,
        type=INVOICE_WORK,
        title=f"Invoice for {client.name}, {PART_LABELS[part.key]}",
        member=_who_invoices(company_id),
        actor=actor,
        input={"part_id": str(part.id)},
        idempotency_key=f"invoice:{part.id}:{len(earlier) + 1}",
    )
    return task


# --- Money for the start ------------------------------------------------------------------


def earn_what_is_held(
    company_id: uuid.UUID, quote: Quote, *, actor: Actor, on: date | None = None
) -> int:
    """The job is finished, so what the client paid before the start is the owner's now (D18)."""
    parts = parts_of(company_id, quote.id)
    if not all(part.done_on for part in parts):
        return 0
    earned = 0
    with transaction():
        for part in parts:
            source = Source(JOB_PART, part.id)
            held = ledger.held_for(company_id, contact_id=quote.contact_id, source=source)
            if held > 0:
                ledger.earn_advance(
                    company_id,
                    held,
                    contact_id=quote.contact_id,
                    on=on or today_in(get_company(company_id)),
                    description=f"The job of quote {quote.number} is finished",
                    actor=actor,
                    source=source,
                )
                earned += held
    return earned


def notice_late_start_money(event: Event) -> None:
    """The client paid for the start after the work was finished: nothing has to be held."""
    if (event.payload.get("kind"), event.payload.get("category")) != ("income", CUSTOMER_ADVANCE):
        return
    entry = db.session.scalar(
        scoped(LedgerEntry, event.company_id).where(
            LedgerEntry.id == uuid.UUID(event.payload["entry_id"]),
            LedgerEntry.source_type == JOB_PART,
        )
    )
    if entry:
        _, quote = lock_part(event.company_id, entry.source_id)
        earn_what_is_held(event.company_id, quote, actor=Actor.system())


# --- Reading ------------------------------------------------------------------------------


def parts_of(company_id: uuid.UUID, quote_id: uuid.UUID) -> list[JobPart]:
    query = scoped(JobPart, company_id).where(JobPart.quote_id == quote_id)
    return list(db.session.scalars(query.order_by(JobPart.position)))


def get_part(company_id: uuid.UUID, part_id: uuid.UUID) -> JobPart:
    part = db.session.scalar(
        scoped(JobPart, company_id)
        .where(JobPart.id == part_id)
        .execution_options(populate_existing=True)
    )
    if part is None:
        raise NotFoundError("We could not find that part of a job.", code="part_not_found")
    return part


def lock_part(company_id: uuid.UUID, part_id: uuid.UUID) -> tuple[JobPart, Quote]:
    """The quote is the lock for its parts, so the part is read again behind it."""
    quote = get_quote(company_id, get_part(company_id, part_id).quote_id, lock=True)
    return get_part(company_id, part_id), quote


def invoice_tasks(company_id: uuid.UUID, part_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[Task]]:
    """All work on the invoices of these parts, the newest first."""
    about = Task.input["part_id"].astext
    query = scoped(Task, company_id).where(
        Task.type == INVOICE_WORK, about.in_([str(each) for each in part_ids])
    )
    found: dict[uuid.UUID, list[Task]] = {}
    for task in db.session.scalars(query.order_by(Task.created_at.desc())):
        found.setdefault(uuid.UUID(task.input["part_id"]), []).append(task)
    return found


def is_advance(part: JobPart, parts: list[JobPart]) -> bool:
    """Money for the start belongs to the client until the job is finished."""
    return part.key == START and not all(each.done_on for each in parts)


def bills_for(company_id: uuid.UUID, part_ids: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
    """The receivable behind each invoice, and what is still open of it."""
    entries = db.session.scalars(
        scoped(LedgerEntry, company_id).where(
            LedgerEntry.kind == "receivable",
            LedgerEntry.status == "posted",
            LedgerEntry.source_type == JOB_PART,
            LedgerEntry.source_id.in_(part_ids),
        )
    )
    still_open = ledger.open_by_source(company_id, "receivable", JOB_PART, part_ids)
    return {
        entry.source_id: {"bill_id": entry.id, "open_minor": still_open[entry.source_id]}
        for entry in entries
    }
