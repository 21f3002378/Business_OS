"""Where the Studio lead's work goes (S32-03): the brief, the steps, the check of a hand-in and
the morning list. Each receiver knows the records of this pack; the abilities know none.

Nothing here gives work to a person: the plan waits for "Yes, give the work" (D81, D104). An
accepted quote that is told twice gives one brief and one plan."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from typing import Any

from app.core.history import Actor
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.work import Task
from app.packs.client_work import orders
from app.packs.client_work.history import note
from app.packs.client_work.models import JobBrief, JobPiece, OrderDetail
from app.packs.client_work.morning_list import late_work
from app.packs.client_work.pieces import Wanted, pieces_of, save_plan
from app.packs.client_work.quotes import get_quote, lines_of
from app.packs.client_work.takers import taken_by_a_workflow
from app.services.company.companies import get_company, origin_for, today_in
from app.services.records import forms
from app.services.records.contacts import without_people

BRIEF, STEPS, HAND_IN, LATE = (
    "cw.job_brief",
    "cw.job_pieces",
    "cw.hand_in_check",
    "cw.late_pieces",
)
# The details that are the client's wishes: each one is a point of the check of the hand-in
WISHES = ("length", "style", "music", "captions", "language")


def _actor(context: TaskContext) -> Actor:
    return Actor(kind="member", id=str(context.member_id))


def _quote_id(context: TaskContext) -> uuid.UUID:
    return uuid.UUID(str(context.input["event"]["id"]))


def _order_of_quote(company_id: uuid.UUID, quote_id: uuid.UUID) -> OrderDetail | None:
    quote = get_quote(company_id, quote_id)
    return orders.order_of(company_id, quote.enquiry_id)


def brief_of(company_id: uuid.UUID, quote_id: uuid.UUID) -> JobBrief | None:
    return db.session.scalar(scoped(JobBrief, company_id).where(JobBrief.quote_id == quote_id))


def must_haves(order: OrderDetail | None) -> list[str]:
    """The client's wishes, one line each, from the words the client used."""
    if order is None:
        return []
    return [
        f"{key.capitalize()}: {order.details[key]['words']}"
        for key in WISHES
        if key in order.details
    ]


# --- The brief ------------------------------------------------------------------------------


def _brief_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    quote_id = _quote_id(context)
    if brief_of(context.company_id, quote_id) is not None:
        return None
    quote = get_quote(context.company_id, quote_id)
    # A workflow of another pack has taken this order: no brief for a person (S38-08)
    if taken_by_a_workflow(context.company_id, quote.enquiry_id):
        return None
    order = orders.order_of(context.company_id, quote.enquiry_id)
    lines = [each.name for each in lines_of(context.company_id, [quote.id])[quote.id]]
    if order is not None and order.details:
        facts = {key: each["words"] for key, each in order.details.items()}
    else:
        facts = {"what": ", ".join(lines)}
    return {"facts": {k: without_people(context.company_id, str(v)) for k, v in facts.items()}}


def _keep_brief(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    quote_id = _quote_id(context)
    with transaction():
        if brief_of(context.company_id, quote_id) is not None:
            return {}
        company = get_company(context.company_id)
        order = _order_of_quote(context.company_id, quote_id)
        db.session.add(
            JobBrief(
                id=uuid.uuid4(),
                company_id=context.company_id,
                quote_id=quote_id,
                text=result["text"],
                must_haves=must_haves(order),
                plain=bool(result.get("plain")),
                data_origin=origin_for(company, _actor(context)),
            )
        )
        db.session.flush()
        note(context.company_id, "cw.brief_written", "quote", quote_id, _actor(context), {})
    return {"quote_id": str(quote_id)}


# --- The steps ------------------------------------------------------------------------------


def _steps_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    quote_id = _quote_id(context)
    if pieces_of(context.company_id, quote_id):
        return None
    quote = get_quote(context.company_id, quote_id)
    order = orders.order_of(context.company_id, quote.enquiry_id)
    lines = [
        f"{each.quantity:g} {each.name}"
        for each in lines_of(context.company_id, [quote.id])[quote.id]
    ]
    details = {
        key: {"words": without_people(context.company_id, each["words"]), "value": each["value"]}
        for key, each in (order.details if order else {}).items()
    }
    due = None
    if order and "deadline" in order.details:
        value = str(order.details["deadline"].get("value") or "")
        due = value if _is_day(value) else None
    return {
        "order": details,
        "lines": lines,
        "due": due,
        "today": today_in(get_company(context.company_id)).isoformat(),
        "form": _form_file(context.company_id, order),
    }


def _form_file(company_id: uuid.UUID, order: OrderDetail | None) -> str:
    """The file of the order's form. A company's own copy ("order") is found by the file it was
    made from, so that its step list is found (S32-02)."""
    if order is None:
        return ""
    row = forms.form_row(company_id, order.form_key)
    return row.based_on if row is not None and row.based_on else order.form_key


def _is_day(value: str) -> bool:
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _keep_steps(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    quote_id = _quote_id(context)
    if not result["steps"] or pieces_of(context.company_id, quote_id):
        return {}
    wanted = [
        Wanted(
            title=step["title"],
            days=step["days"],
            skill=step["skill"],
            after=number if number else None,
            source=f"step:{step['key']}"[:40],
        )
        for number, step in enumerate(result["steps"])
    ]
    made = save_plan(
        context.company_id,
        quote_id,
        wanted,
        created_by=f"member:{context.member_id}",
        actor=_actor(context),
    )
    late = result["late_by"]
    return {
        "quote_id": str(quote_id),
        "pieces": [{"title": piece.title, "days": piece.days} for piece in made],
        "headline": f"{len(made)} steps planned. Please read them, then give the work."
        + (f" The plan ends {late} days after the due day." if late else ""),
    }


# --- The check of a hand-in -----------------------------------------------------------------


def _hand_in_of(context: TaskContext) -> tuple[JobPiece, Task] | None:
    task_id = uuid.UUID(str(context.input["event"]["task_id"]))
    piece = db.session.scalar(
        scoped(JobPiece, context.company_id).where(JobPiece.task_id == task_id)
    )
    task = db.session.get(Task, task_id)
    return (piece, task) if piece is not None and task is not None else None


def _handed(task: Task, piece: JobPiece) -> dict[str, Any]:
    notes = [each for each in task.input.get("notes", []) if each.get("step") == "hand_in"]
    return {
        "link": str(task.input.get("link") or ""),
        "note": str(notes[-1].get("text") or "") if notes else "",
        "ticks": dict(piece.ticks or {}),
    }


def _hash(hand_in: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(hand_in, sort_keys=True).encode()).hexdigest()[:16]


def _check_facts(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    found = _hand_in_of(context)
    if found is None:
        return None
    piece, task = found
    hand_in = _handed(task, piece)
    if piece.check and piece.check.get("for") == _hash(hand_in):
        return None
    brief = brief_of(context.company_id, piece.quote_id)
    return {
        "hand_in": {**hand_in, "note": without_people(context.company_id, hand_in["note"])},
        "brief": brief.text if brief else "",
        "must_haves": list(brief.must_haves) if brief else [],
    }


def _keep_check(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    found = _hand_in_of(context)
    if found is None:
        return {}
    piece, task = found
    with transaction():
        piece.check = {
            "items": result["items"],
            "all_done": result["all_done"],
            "for": _hash(_handed(task, piece)),
        }
        note(context.company_id, "cw.hand_in_checked", "task", task.id, _actor(context), {})
    return {}


# --- The morning list -----------------------------------------------------------------------


def _late_facts(context: TaskContext, settings: Any) -> dict[str, Any]:
    today = today_in(get_company(context.company_id))
    late, _ = late_work(context.company_id, today)
    return {
        "late": [
            {
                "id": str(each.piece.id),
                "who": each.person,
                "what": each.piece.title,
                "days_late": each.days,
            }
            for each in late
        ],
        "today": today.isoformat(),
    }


def _keep_morning(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {}


RECEIVERS = (
    Receiver(BRIEF, _brief_facts, _keep_brief),
    Receiver(STEPS, _steps_facts, _keep_steps),
    Receiver(HAND_IN, _check_facts, _keep_check),
    Receiver(LATE, _late_facts, _keep_morning),
)
