"""The process "Quote" as the CEO leads it: hand out the parts, put them on one card, and ask
the owner. The CEO asks no model, except to understand the owner's "Change" (decision D69)."""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Any

from app.core.errors import AppError
from app.core.history import Actor
from app.core.money import format_money
from app.core.task_kinds import AskOwner, HandOut, NeedsHelp, TaskContext, TaskKind
from app.core.transaction import transaction
from app.engine.delegation import parts_of
from app.engine.steps import record
from app.engine.workflows import ask_again, next_parts, start_workflow, what_colleagues_say
from app.models.work import Task
from app.packs.client_work.change import read_change, what_is_different
from app.packs.client_work.drafting import READING
from app.packs.client_work.enquiries import QUOTE_WORK, get_enquiry
from app.packs.client_work.figures import check_quantity
from app.packs.client_work.prices import price_list
from app.packs.client_work.quotes import SEND_QUOTE, current_quote
from app.services.records.contacts import get_contact, without_people
from app.services.work import tasks

WORKFLOW = "quote"
# The other keys of the workflow's steps whose results are read here
CLIENT, DRAFT = "client", "draft"


# --- Starting -----------------------------------------------------------------------------


def prepare_quote(
    company_id: uuid.UUID,
    enquiry_id: uuid.UUID,
    *,
    actor: Actor,
    lines: list[dict[str, Any]] | None = None,
    payment_way: str = "parts",
    order: dict[str, Any] | None = None,
) -> tuple[Task, bool]:
    """Start the work on a quote, or give back the work that is going on.

    ``lines`` are those the owner ticked in the price list. Then nobody has to read the text,
    also when an employee got stuck with it.
    """
    with transaction():
        enquiry = get_enquiry(company_id, enquiry_id)
        quote = current_quote(company_id, enquiry.id)
        if quote:
            raise AppError(
                f"Quote {quote.number} is there for this enquiry.",
                code="already_quoted",
                status=409,
            )
        chosen = _checked_lines(company_id, lines) if lines else None
        if not price_list(company_id):
            raise AppError(
                "Your price list is empty. Add what you sell first.",
                code="no_prices",
                status=409,
            )
        client = get_contact(company_id, enquiry.contact_id)
        task, is_new = start_workflow(
            company_id,
            WORKFLOW,
            actor=actor,
            about=enquiry.id,
            title=f"Quote for {client.name}",
            more=({"lines": chosen} if chosen else {})
            | ({"payment_way": payment_way} if payment_way != "parts" else {})
            | ({"order": order} if order else {}),
        )
        if is_new:
            return task, True
        if chosen:
            _take_over(company_id, task, chosen)
        return ask_again(company_id, task, actor=actor), False


def _checked_lines(company_id: uuid.UUID, lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = {item.id: item for item in price_list(company_id)}
    found = {}
    for line in lines:
        item = items.get(line["item_id"])
        if item is None:
            raise AppError(
                "One of the lines is not in your price list any more.", code="changed", status=409
            )
        if item.id in found:
            raise AppError(f"{item.name} is there twice.", code="line_twice", status=409)
        quantity = check_quantity(line["quantity"])
        found[item.id] = {
            "item_id": str(item.id),
            "name": item.name,
            "quantity": format(quantity.normalize(), "f"),
        }
    return list(found.values())


def _take_over(company_id: uuid.UUID, task: Task, chosen: list[dict[str, Any]]) -> None:
    """The owner read the text instead of the employee who got stuck."""
    for part in parts_of(company_id, task.id):
        if part.input["part"] != READING:
            continue
        if part.input.get("lines") == chosen:
            # A second click
            return
        if part.status in ("needs_help", "failed"):
            locked = tasks.lock_task(part.id)
            locked.input = locked.input | {"lines": chosen}
            return
    raise AppError(
        "Your employees are working on this enquiry already.", code="already_working", status=409
    )


# --- Leading ------------------------------------------------------------------------------


def run_quote(context: TaskContext) -> dict[str, Any]:
    if context.checkpoint.get("handed_out") != context.round:
        _hand_out(context)
    raise _ask_owner(context)


def _hand_out(context: TaskContext) -> None:
    """The first round needs everybody. A later one only a new draft, because the client's text
    and what the client owes were looked at already."""
    if context.workflow_run_id is None:
        raise NeedsHelp("This has to be started from an enquiry, not as a task of its own.")
    # With several quotes at once, the owner has to see whose part got stuck
    enquiry = get_enquiry(context.company_id, uuid.UUID(context.input["enquiry_id"]))
    client = get_contact(context.company_id, enquiry.contact_id)
    parts = [replace(part, title=f"{part.title}: {client.name}") for part in next_parts(context)]
    state: dict[str, Any] = {"round": context.round, "handed_out": context.round}
    if context.round > 1:
        reading, _, draft = _what_colleagues_found(context)
        wanted = {
            "wanted": [
                {key: line[key] for key in ("item_id", "name", "quantity", "assumed")}
                for line in draft["lines"]
            ],
            "discount_percent": draft["discount_percent"],
        }
        note = context.checkpoint.get("note")
        if note:
            change = read_change(
                context,
                price_list(context.company_id),
                draft,
                without_people(context.company_id, note),
            )
            with record(context, "code", "change_quote") as step:
                step.output = {
                    "lines": change.lines,
                    "discount_percent": change.discount_percent,
                    "question": change.question,
                }
            if change.question:
                raise _ask_owner(context, question=change.question)
            wanted = {
                "wanted": list(change.lines),
                "discount_percent": change.discount_percent,
            }
        state["before"] = {key: draft[key] for key in ("lines", "discount_percent")}
        more = wanted | {"no_price": reading["no_price"]}
        parts = [
            replace(part, input=part.input | more) if part.key == DRAFT else part for part in parts
        ]
    raise HandOut(parts, context.checkpoint | state)


def _what_colleagues_found(context: TaskContext) -> tuple[dict, dict | None, dict]:
    results = {key: part.result for key, part in context.parts.items()}
    if READING not in results or DRAFT not in results:
        raise NeedsHelp("Nobody wrote a quote.")
    return results[READING], results.get(CLIENT), results[DRAFT]


def _ask_owner(context: TaskContext, *, question: str | None = None) -> AskOwner:
    reading, client_check, draft = _what_colleagues_found(context)
    enquiry = get_enquiry(context.company_id, uuid.UUID(context.input["enquiry_id"]))
    client = get_contact(context.company_id, enquiry.contact_id)
    with record(context, "code", "put_together") as step:
        warnings = _warnings(reading, client_check, draft)
        # Only compares with the quote of the round before, not while asking again
        changes = [] if question else what_is_different(context.checkpoint.get("before"), draft)
        step.output = {"warnings": warnings, "changes": changes}
    total = format_money(draft["total_minor"], draft["currency"])
    headline = f"Quote for {client.name}: {total}."
    shown = (
        "lines", "subtotal_minor", "discount_percent", "discount_minor", "total_minor", "parts",
        "payment_way", "valid_until", "letter",
    )  # fmt: skip
    quote = {key: draft[key] for key in shown} | {
        "client": client.name,
        "client_wrote": enquiry.text,
        "no_price": draft["no_price"],
    }
    result = {
        "headline": headline,
        "quote": quote,
        "warnings": warnings,
        "currency": draft["currency"],
        "words_by": draft["words_by"],
        "enquiry_id": str(enquiry.id),
    }
    note = context.checkpoint.get("note")
    card = result | {
        "colleagues": what_colleagues_say(context),
        "because": f'You asked: "{note}"' if note else context.checkpoint.get("why"),
        "changes": changes,
        "question": question,
    }
    return AskOwner(
        SEND_QUOTE,
        {
            "enquiry_id": str(enquiry.id),
            "lines": [
                {key: line[key] for key in ("item_id", "quantity", "price_minor")}
                for line in draft["lines"]
            ],
            "discount_percent": draft["discount_percent"],
            "total_minor": draft["total_minor"],
            "parts": draft["parts"],
            "payment_way": draft.get("payment_way", "parts"),
            "valid_until": draft["valid_until"],
            "letter": draft["letter"],
        },
        summary=headline,
        card=card,
        result=result,
    )


def _warnings(
    reading: dict[str, Any], client: dict[str, Any] | None, draft: dict[str, Any]
) -> list[str]:
    """What the owner must not miss. Everything the client asked for is in the quote or here."""
    found = [f'You have no price for this: "{each}".' for each in draft["no_price"]]
    found += [f"{name} is not in your price list any more." for name in draft["gone"]]
    if client and client["late_minor"]:
        found.append(client["headline"])
    if reading["asks_discount"] and not draft["discount_percent"]:
        found.append(
            f'The client asks for a lower price: "{reading["asks_discount"]}". None is given. With '
            '"Change" you can give one, for example "10 percent less".'
        )
    if reading["asks_date"]:
        found.append(
            f'The client writes about a date: "{reading["asks_date"]}". The quote promises none.'
        )
    found += [
        f"The client wrote no number for {line['name']}, so it is 1."
        for line in draft["lines"]
        if line["assumed"] and line["quantity"] == "1"
    ]
    return found


QUOTE_KIND = TaskKind(
    QUOTE_WORK,
    run_quote,
    step_labels={
        "change_quote": "Worked out the change you asked for",
        "put_together": "Put together what the colleagues found",
    },
    owner_only=True,
    plans_again=True,
    takes_changes=True,
    replaces_older=False,
)
