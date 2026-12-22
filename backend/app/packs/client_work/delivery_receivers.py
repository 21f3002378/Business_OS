"""Where the Delivery manager's work goes (S33-03): the message with the finished work, the
sorting of the client's answer and the nudge when nobody answers.

Nothing here sends a message (D103) or says yes for the client (D81): the owner copies the
text, says that it was sent, pastes the answer and presses the next step."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.history import Actor
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.work import Task
from app.packs.client_work import deliveries
from app.packs.client_work.history import note
from app.packs.client_work.models import Delivery
from app.packs.client_work.pieces import pieces_of
from app.packs.client_work.quotes import get_quote, lines_of
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records.contacts import without_people

TEXT, ANSWER, NUDGE = "cw.delivery_text", "cw.delivery_answer", "cw.delivery_nudge"


def _actor(context: TaskContext) -> Actor:
    return Actor(kind="member", id=str(context.member_id))


def _event_id(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["event"]["id"]))


def _link_of(company_id: uuid.UUID, quote_id: uuid.UUID) -> str:
    """The link the editor gave with the last hand-in."""
    for piece in reversed(pieces_of(company_id, quote_id)):
        task = db.session.get(Task, piece.task_id) if piece.task_id else None
        if task is not None and task.input.get("link"):
            return str(task.input["link"])
    return ""


def _round_label(number: int) -> str:
    return "the first cut" if number == 1 else f"changes, round {number - 1}"


# --- The message ----------------------------------------------------------------------------


def _text_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    quote_id = _event_id(context)
    if not deliveries.waits_for_delivery(context.company_id, quote_id):
        return None
    last = deliveries.newest(context.company_id, quote_id)
    number = (last.round if last else 0) + 1
    quote = get_quote(context.company_id, quote_id)
    lines = [
        f"{each.quantity:g} {each.name}"
        for each in lines_of(context.company_id, [quote.id])[quote.id]
    ]
    return {"facts": {"what": ", ".join(lines), "round_label": _round_label(number)}}


def _keep_text(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    quote_id = _event_id(context)
    with transaction():
        if not deliveries.waits_for_delivery(context.company_id, quote_id):
            return {}
        last = deliveries.newest(context.company_id, quote_id)
        number = (last.round if last else 0) + 1
        company = get_company(context.company_id)
        delivery = Delivery(
            id=uuid.uuid4(),
            company_id=context.company_id,
            quote_id=quote_id,
            round=number,
            link=_link_of(context.company_id, quote_id),
            text="\n\n".join(
                [result["text"], *deliveries.extra_lines(context.company_id, quote_id)]
            ),
            plain=bool(result.get("plain")),
            data_origin=origin_for(company, _actor(context)),
        )
        db.session.add(delivery)
        db.session.flush()
        note(
            context.company_id,
            "cw.delivery_drafted",
            deliveries.DELIVERY,
            delivery.id,
            _actor(context),
            {"round": number},
        )
    return {
        "quote_id": str(quote_id),
        "headline": f"The message for {_round_label(number)} is ready. Read it, then send it.",
    }


# --- The client's answer --------------------------------------------------------------------


def _answer_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    delivery = deliveries.get_delivery(context.company_id, _event_id(context))
    if not delivery.client_words:
        return None
    return {
        "text": without_people(context.company_id, delivery.client_words),
        "about": "the client's answer to the finished work that was sent",
    }


def _keep_answer(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    with transaction():
        delivery = deliveries.get_delivery(context.company_id, _event_id(context), lock=True)
        delivery.sorted_as = result["sort"]
        delivery.attributes = {**delivery.attributes, "sorted_by_cue": result["by_cue"]}
        db.session.flush()
        note(
            context.company_id,
            "cw.delivery_sorted",
            deliveries.DELIVERY,
            delivery.id,
            _actor(context),
            {"sort": result["sort"]},
        )
    return {"sort": result["sort"], "owner": result["owner"]}


# --- The nudge ------------------------------------------------------------------------------


def _nudge_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    today = today_in(get_company(context.company_id))
    late = []
    for delivery in deliveries.due_for_a_nudge(context.company_id, today):
        quote = get_quote(context.company_id, delivery.quote_id)
        days = deliveries.waiting_since(delivery, today)
        late.append(
            {
                "id": str(delivery.id),
                "who": f"Job {quote.number}",
                "what": f"the answer for job {quote.number}",
                "days_late": days,
                "plain_line": f"Job {quote.number}: no answer from the client for {days} days.",
                "plain_message": (
                    "Hello! Did you get time to look at the work we sent? "
                    "Please tell us if it is good or what should change."
                ),
            }
        )
    return {"late": late, "today": today.isoformat()} if late else None


def _keep_nudge(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    today = today_in(get_company(context.company_id))
    said = {each["who"]: each["text"] for each in result["messages"]}
    with transaction():
        for each in result["lines"]:
            delivery = deliveries.get_delivery(context.company_id, uuid.UUID(each["id"]), lock=True)
            if delivery.state != "sent":
                continue
            delivery.state, delivery.reminded_on = "no_answer", today
            delivery.attributes = {
                **delivery.attributes,
                "nudge": said.get(each["who"], ""),
                "nudge_line": each["line"],
            }
            db.session.flush()
            note(
                context.company_id,
                "cw.delivery_nudged",
                deliveries.DELIVERY,
                delivery.id,
                _actor(context),
                {"round": delivery.round},
            )
    return {"headline": f"{len(result['lines'])} cut(s) wait for an answer."}


RECEIVERS = (
    Receiver(TEXT, _text_facts, _keep_text),
    Receiver(ANSWER, _answer_facts, _keep_answer),
    Receiver(NUDGE, _nudge_facts, _keep_nudge),
)
