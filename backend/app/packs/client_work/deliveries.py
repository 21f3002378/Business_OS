"""The finished work on its way to the client, and the rounds of changes after it (S33-02).

The app sends nothing (D103): the Delivery manager writes the message, the owner copies it and
says "I sent it". The client's answer is pasted in, sorted by the Delivery manager, and the
owner presses the next step: "The client said yes" (the last bill is prepared) or "Give the
changes" (a new piece of work for the editor). Nothing moves by a sentence alone (D81).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import date, timedelta

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.abilities.calendar import add_working_days
from app.extensions import db
from app.packs.client_work import jobs
from app.packs.client_work.chatting import room_of
from app.packs.client_work.history import note
from app.packs.client_work.models import Delivery, JobPart, JobPiece, Quote
from app.packs.client_work.pieces import pieces_of, work_status
from app.packs.client_work.quotes import get_quote
from app.services.company import people_work
from app.services.company.companies import get_company, origin_for, today_in
from app.services.talk import chat

QUOTE = "quote"
# Packs add lines that code puts after the model's message: reader(company_id, quote_id) -> lines
_extra_readers: list[Callable[[uuid.UUID, uuid.UUID], list[str]]] = []


def register_extra_lines(reader: Callable[[uuid.UUID, uuid.UUID], list[str]]) -> None:
    if reader not in _extra_readers:
        _extra_readers.append(reader)


def extra_lines(company_id: uuid.UUID, quote_id: uuid.UUID) -> list[str]:
    return [line for reader in _extra_readers for line in reader(company_id, quote_id)]


DELIVERY = "cw_delivery"
READY, ANSWERED = "cw.job_ready", "cw.delivery_answered"
# How long the client has before the Delivery manager says nobody answered
WAIT_DAYS = 3
LONGEST_WORDS = 2000
# The work of a round of changes, in working days
ROUND_DAYS = 2


def deliveries_of(company_id: uuid.UUID, quote_ids: list[uuid.UUID]) -> list[Delivery]:
    return list(
        db.session.scalars(
            scoped(Delivery, company_id)
            .where(Delivery.quote_id.in_(quote_ids))
            .order_by(Delivery.quote_id, Delivery.round)
        )
    )


def get_delivery(company_id: uuid.UUID, delivery_id: uuid.UUID, *, lock: bool = False) -> Delivery:
    query = scoped(Delivery, company_id).where(Delivery.id == delivery_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    delivery = db.session.scalar(query)
    if delivery is None:
        raise AppError("We could not find that delivery.", code="delivery_not_found", status=404)
    return delivery


def newest(company_id: uuid.UUID, quote_id: uuid.UUID) -> Delivery | None:
    return db.session.scalar(
        scoped(Delivery, company_id)
        .where(Delivery.quote_id == quote_id)
        .order_by(Delivery.round.desc())
        .limit(1)
    )


def waits_for_delivery(company_id: uuid.UUID, quote_id: uuid.UUID) -> bool:
    """No text is out yet for the work that is finished: the last round is closed or none is
    made. A round of changes opens the next one."""
    last = newest(company_id, quote_id)
    return last is None or last.state == "changes"


def all_done(company_id: uuid.UUID, quote_id: uuid.UUID) -> bool:
    pieces = pieces_of(company_id, quote_id)
    if not pieces or any(piece.task_id is None for piece in pieces):
        return False
    status = work_status(company_id, [piece.task_id for piece in pieces if piece.task_id])
    return all(status.get(piece.task_id) == "done" for piece in pieces)


def job_ready(company_id: uuid.UUID, quote_id: uuid.UUID, *, actor: Actor, force: bool = False):
    """The work is finished: the Delivery manager writes the message. Told twice, it counts
    once. ``force``: the owner says the work is finished (the pieces may say otherwise)."""
    with transaction():
        quote = get_quote(company_id, quote_id, lock=True)
        if quote.status != "accepted":
            raise AppError("The client has not said yes to the job.", code="no_job", status=409)
        if not waits_for_delivery(company_id, quote_id):
            if force:
                raise AppError("The work was delivered already.", code="delivered", status=409)
            return False
        if not force and not all_done(company_id, quote_id):
            return False
        note(company_id, READY, QUOTE, quote_id, actor, {})
    return True


def work_accepted(event) -> None:
    """A person's work was accepted: when it was the last piece of the job, the job is ready."""
    try:
        task_id = uuid.UUID(str(event.payload["task_id"]))
    except (KeyError, ValueError):
        return
    piece = db.session.scalar(scoped(JobPiece, event.company_id).where(JobPiece.task_id == task_id))
    if piece is not None:
        job_ready(event.company_id, piece.quote_id, actor=Actor.system())


def add_draft(
    company_id: uuid.UUID, quote_id: uuid.UUID, *, text: str, link: str, plain: bool, actor: Actor
) -> Delivery | None:
    """The message of the next round, as the Delivery manager wrote it, with the lines of the
    packs after it. None while the last round still waits for the client."""
    with transaction():
        if not waits_for_delivery(company_id, quote_id):
            return None
        last = newest(company_id, quote_id)
        delivery = Delivery(
            id=uuid.uuid4(),
            company_id=company_id,
            quote_id=quote_id,
            round=(last.round if last else 0) + 1,
            link=link,
            text="\n\n".join([text, *extra_lines(company_id, quote_id)]),
            plain=plain,
            data_origin=origin_for(get_company(company_id), actor),
        )
        db.session.add(delivery)
        db.session.flush()
        note(
            company_id,
            "cw.delivery_drafted",
            DELIVERY,
            delivery.id,
            actor,
            {"round": delivery.round},
        )
    return delivery


def mark_sent(
    company_id: uuid.UUID,
    delivery_id: uuid.UUID,
    *,
    actor: Actor,
    text: str | None = None,
    link: str | None = None,
    on: date | None = None,
) -> Delivery:
    """The owner sent the message to the client, outside the app. Twice counts once.

    ``on`` is a day in the past, for made-up records."""
    with transaction():
        delivery = get_delivery(company_id, delivery_id, lock=True)
        if delivery.state != "drafted":
            return delivery
        if text is not None:
            words = " ".join(text.split()) if "\n" not in text else text.strip()
            if not words:
                raise ValidationFailedError("Write the message.")
            delivery.text = words[:4000]
        if link is not None:
            delivery.link = link.strip()[:500]
        delivery.state, delivery.sent_on = "sent", on or today_in(get_company(company_id))
        db.session.flush()
        note(
            company_id, "cw.delivery_sent", DELIVERY, delivery.id, actor, {"round": delivery.round}
        )
    return delivery


def client_answered(
    company_id: uuid.UUID, delivery_id: uuid.UUID, words: str, *, actor: Actor
) -> Delivery:
    """The owner pasted what the client wrote back. The Delivery manager sorts it."""
    words = words.strip()
    if not words:
        raise ValidationFailedError("Paste what the client wrote.")
    if len(words.split()) > LONGEST_WORDS:
        raise ValidationFailedError("This is too long. Paste the part that is about the work.")
    with transaction():
        delivery = get_delivery(company_id, delivery_id, lock=True)
        if delivery.state not in ("sent", "no_answer"):
            raise AppError("Nothing was sent to the client yet.", code="not_sent", status=409)
        delivery.client_words = words
        delivery.answered_on = today_in(get_company(company_id))
        delivery.sorted_as = None
        db.session.flush()
        note(company_id, ANSWERED, DELIVERY, delivery.id, actor, {"round": delivery.round})
    return delivery


def _last_part(company_id: uuid.UUID, quote_id: uuid.UUID) -> JobPart | None:
    parts = jobs.parts_of(company_id, quote_id)
    return parts[-1] if parts else None


def write_down_ok(
    company_id: uuid.UUID,
    delivery_id: uuid.UUID,
    *,
    actor: Actor,
    user_id: int,
    on: date | None = None,
) -> Delivery:
    """The owner presses "The client said yes": the last part is done and its bill is made.

    ``on`` is a day in the past, for made-up records: the bill is then not asked for here."""
    with transaction():
        delivery = get_delivery(company_id, delivery_id, lock=True)
        if delivery.state == "ok":
            return delivery
        if delivery.state not in ("sent", "no_answer"):
            raise AppError("Nothing was sent to the client yet.", code="not_sent", status=409)
        part = _last_part(company_id, delivery.quote_id)
        if part is not None:
            jobs.mark_part_done(company_id, part.id, actor=actor, on=on)
            jobs.client_said_yes(company_id, part.id, actor=actor, user_id=user_id, on=on)
        delivery.state = "ok"
        # The day of the client's yes, also when nothing was pasted: the weekly look counts the
        # orders finished lately by it (S45-13)
        if delivery.answered_on is None:
            delivery.answered_on = on or today_in(get_company(company_id))
        db.session.flush()
        note(company_id, "cw.delivery_ok", DELIVERY, delivery.id, actor, {"round": delivery.round})
    return delivery


def _editor_of(company_id: uuid.UUID, quote_id: uuid.UUID) -> uuid.UUID:
    for piece in reversed(pieces_of(company_id, quote_id)):
        if piece.person_id is not None:
            return piece.person_id
    raise AppError("Nobody did the work, so nobody can change it.", code="no_person", status=409)


def charge_round(
    company_id: uuid.UUID, quote: Quote, amount_minor: int, *, actor: Actor, delivery_round: int
) -> None:
    """A round beyond the quote is paid for: the owner's amount goes to the last bill, as long
    as it is not made yet."""
    if amount_minor <= 0:
        raise ValidationFailedError("The amount must be more than nothing.")
    part = _last_part(company_id, quote.id)
    if part is None or part.invoice_number is not None:
        raise AppError(
            "The last bill was made already, so the extra work cannot be added to it.",
            code="already_invoiced",
            status=409,
        )
    part.amount_minor += amount_minor
    audit(
        company_id,
        "cw.extra_round_charged",
        actor=actor,
        target_type=QUOTE,
        target_id=quote.id,
        details={"round": delivery_round, "amount_minor": amount_minor},
    )


def give_round(
    company_id: uuid.UUID,
    delivery_id: uuid.UUID,
    *,
    actor: Actor,
    user_id: int,
    free: bool = False,
    extra_minor: int | None = None,
    on: date | None = None,
) -> JobPiece:
    """The client wants changes: a new piece of work for the editor, given at once. Beyond the
    rounds of the quote the owner says first whether it is free or paid for.

    ``on`` is a day in the past, for made-up records."""
    with transaction():
        delivery = get_delivery(company_id, delivery_id, lock=True)
        if delivery.state not in ("sent", "no_answer"):
            raise AppError("Nothing was sent to the client yet.", code="not_sent", status=409)
        quote = get_quote(company_id, delivery.quote_id, lock=True)
        if delivery.round >= quote.rounds_included:
            if not free and not extra_minor:
                raise AppError(
                    "This is more rounds than the quote has. Say if it is free or paid for.",
                    code="round_costs",
                    status=409,
                )
            if extra_minor and not free:
                charge_round(
                    company_id, quote, extra_minor, actor=actor, delivery_round=delivery.round
                )
        number = delivery.round + 1
        pieces = pieces_of(company_id, quote.id)
        person = _editor_of(company_id, quote.id)
        today = on or today_in(get_company(company_id))
        wish = " ".join(delivery.client_words.split())[:600]
        task = people_work.give_work(
            company_id,
            person,
            title=f"Changes, round {delivery.round}",
            note=f"The client asked for changes: {wish}"
            if wish
            else "The client asked for changes.",
            user_id=user_id,
            due_on=add_working_days(today, ROUND_DAYS),
        )
        piece = JobPiece(
            id=uuid.uuid4(),
            company_id=company_id,
            quote_id=quote.id,
            position=max((p.position for p in pieces), default=0) + 1,
            title=f"Changes, round {delivery.round}",
            skill="",
            source="changes",
            created_by=f"user:{user_id}",
            person_id=person,
            days=ROUND_DAYS,
            status="given",
            task_id=task.id,
            starts_on=today,
            due_on=add_working_days(today, ROUND_DAYS),
            data_origin=task.data_origin,
        )
        db.session.add(piece)
        room = room_of(company_id, quote.id)
        task.input = {**task.input, "chat_room": room.key}
        chat.add_to_job_room(company_id, room, person)
        delivery.state = "changes"
        db.session.flush()
        note(
            company_id,
            "cw.round_given",
            DELIVERY,
            delivery.id,
            actor,
            {"round": number, "free": bool(free)},
        )
    return piece


def waiting_since(delivery: Delivery, today: date) -> int:
    return (today - delivery.sent_on).days if delivery.sent_on else 0


def due_for_a_nudge(company_id: uuid.UUID, today: date) -> list[Delivery]:
    """Sent, not answered, and the client had enough days (nothing counted on weekends)."""
    sent = scoped(Delivery, company_id).where(
        Delivery.state == "sent", Delivery.sent_on <= today - timedelta(days=WAIT_DAYS)
    )
    return list(db.session.scalars(sent.order_by(Delivery.sent_on)))
