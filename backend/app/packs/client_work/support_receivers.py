"""Where the Support agent's work goes (S33-04): the sorting of a client's message and the
answer to a question. The answer is made from the client's own jobs and the files the company
allowed, nothing else. It is for the owner to copy; the app sends nothing (D103)."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.history import Actor
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.packs.client_work import deliveries, support
from app.packs.client_work.history import note
from app.packs.client_work.models import Quote
from app.packs.client_work.pieces import pieces_of, work_status
from app.packs.client_work.quotes import lines_of
from app.services.records import files
from app.services.records.contacts import without_people

SORT, ANSWER = "cw.support_sort", "cw.support_answer"
# What the answer is written for, and what it is not
ANSWERED_SORTS = ("question",)


def _actor(context: TaskContext) -> Actor:
    return Actor(kind="member", id=str(context.member_id))


def _item_id(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["event"]["id"]))


def _sort_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    item = support.get_item(context.company_id, _item_id(context))
    if item.sorted_as:
        return None
    return {
        "text": without_people(context.company_id, item.text),
        "about": "a message from a client after the sale",
    }


def _keep_sort(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    with transaction():
        item = support.get_item(context.company_id, _item_id(context), lock=True)
        if item.sorted_as:
            return {}
        item.sorted_as = result["sort"]
        # What the AI answers: a question. The rest is for the owner, or needs nothing
        item.for_the_owner = result["sort"] not in (*ANSWERED_SORTS, "thanks")
        if result["sort"] == "thanks":
            item.state = "done"
        db.session.flush()
        # For the chat line (S34-05), whatever the sort
        note(
            context.company_id,
            "cw.message_sorted",
            support.ITEM,
            item.id,
            _actor(context),
            {"sort": item.sorted_as},
        )
        if result["sort"] in ANSWERED_SORTS:
            note(context.company_id, support.SORTED, support.ITEM, item.id, _actor(context), {})
    return {"sort": result["sort"], "owner": item.for_the_owner}


def _state_of(company_id: uuid.UUID, quote: Quote) -> str:
    last = deliveries.newest(company_id, quote.id)
    if last is not None:
        return {
            "drafted": "the finished work is ready, not sent yet",
            "sent": "the finished work was sent and waits for the client's answer",
            "no_answer": "the finished work was sent and the client did not answer yet",
            "ok": "the client said yes to the finished work",
            "changes": "the client asked for changes and they are being made",
        }[last.state]
    pieces = pieces_of(company_id, quote.id)
    if not pieces:
        return "the work is being planned"
    status = work_status(company_id, [each.task_id for each in pieces if each.task_id])
    done = sum(status.get(each.task_id) == "done" for each in pieces)
    return f"the work is going on, {done} of {len(pieces)} steps are done"


def _answer_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    item = support.get_item(context.company_id, _item_id(context))
    if item.answer or item.sorted_as not in ANSWERED_SORTS:
        return None
    jobs = []
    for quote in support.jobs_of_contact(context.company_id, item.contact_id):
        lines = [
            f"{each.quantity:g} {each.name}"
            for each in lines_of(context.company_id, [quote.id])[quote.id]
        ]
        jobs.append(
            {
                "job": f"job {quote.number}",
                "what": ", ".join(lines),
                "state": _state_of(context.company_id, quote),
            }
        )
    pieces = []
    if getattr(settings, "files", False):
        pieces = [
            {"file": found.name, "text": found.text}
            for found in files.search(context.company_id, item.text)
        ]
    return {
        "question": without_people(context.company_id, item.text),
        "facts": {"jobs": jobs} if jobs else {},
        "pieces": pieces,
    }


def _keep_answer(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    with transaction():
        item = support.get_item(context.company_id, _item_id(context), lock=True)
        if item.answer or item.not_known:
            return {}
        item.not_known = bool(result["not_known"])
        item.for_the_owner = item.not_known
        item.answer = None if item.not_known else result["text"]
        item.state = "answered"
        db.session.flush()
        note(context.company_id, "cw.support_answered", support.ITEM, item.id, _actor(context), {})
    return {"not_known": result["not_known"]}


RECEIVERS = (Receiver(SORT, _sort_facts, _keep_sort), Receiver(ANSWER, _answer_facts, _keep_answer))
