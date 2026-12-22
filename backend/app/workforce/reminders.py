"""Payment reminders: code finds who is late, the model writes a polite text for each.

Nothing is sent. The owner reads the texts; saying yes writes down that these customers are
reminded today, and the owner copies and sends the texts (decision D50). Customers are
"Customer A" and "Customer B" for the model (decision D27).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import replace
from decimal import Decimal
from string import ascii_uppercase
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.fact_check import FactBook, spoken_date
from app.core.hide import hide_names
from app.core.history import Actor
from app.core.money import format_money
from app.core.scope import scoped
from app.core.task_kinds import AskOwner, TaskContext, TaskKind
from app.engine.agent import Brief, answer_from_facts, look_up
from app.engine.steps import record
from app.engine.tools.registry import Action, Impact, Tool
from app.extensions import db
from app.models.contact import Contact
from app.services.company.companies import get_company
from app.services.records.receivables import (
    REMIND_AGAIN_AFTER_DAYS,
    WHO_PAYS,
    LateCustomer,
    LatePayments,
    check_still_late,
    late_payments,
    note_reminders,
)

PAYMENT_REMINDERS = "fin.payment_reminders"
LATE_PAYMENTS = "fin_late_payments"
NOTE_REMINDERS = "fin_note_reminders"

ALIAS = "Customer"
# More than this at once nobody reads with care; the others come next time
MOST_AT_ONCE = 5
LONGEST_TEXT = 500

INSTRUCTIONS = """\
Write one short payment reminder for every customer in the facts. The owner will read them and
send them.

- reminders: one entry for each customer. "text" is the message to that customer:
  - Start with "Hello" and the customer, written exactly as in the facts.
  - Say how much is late and the date of the sale. If the facts name a bill, name it too. Ask
    to pay soon, and thank them.
  - Be friendly. Never threaten, and never offer a discount or more time.
  - Two to four sentences. No subject line, no signature and nothing in brackets.
- leave_out: customers the owner does not want to remind. Empty, unless the owner said so."""
CHANGE = """\

The owner has read the first texts and wants a change. It is in "owner_wrote". Follow it only
where it is about the wording of the texts, or about customers to leave out."""

_PLACEHOLDER = re.compile(r"[\[\]{}<>]")


def run_payment_reminders(context: TaskContext) -> dict[str, Any]:
    company = get_company(context.company_id)
    with record(context, "code", "find_late_payments") as step:
        late = _without_those_asked_elsewhere(late_payments(company), context)
        step.output = _tables(late)
    if not late.to_remind:
        headline = "Nobody is late with paying."
        if late.reminded:
            headline = (
                f"Everybody who is late was reminded in the last {REMIND_AGAIN_AFTER_DAYS} days."
            )
        return _tables(late) | {"headline": headline, "reminders": [], "words_by": "code"}

    customers = in_this_go(late)
    facts = look_up(context, LATE_PAYMENTS)
    note = context.checkpoint.get("note")
    instructions = INSTRUCTIONS
    if note:
        facts = facts | {"owner_wrote": hide_customers(note, customers, _names(context.company_id))}
        instructions += CHANGE
    answer = answer_from_facts(
        context,
        Brief(
            instructions=instructions,
            output_schema=answer_schema(list(customers)),
            check=lambda answer: find_mistakes(late, answer, note=facts.get("owner_wrote")),
        ),
        facts,
    )
    question = None
    if answer is None and note:
        question = "I could not do what you asked, so these are plain texts."
    elif answer and len(answer["leave_out"]) == len(customers):
        question = "That leaves nobody to remind. If you want no reminders, please say no."
        answer = None
    texts = _texts(late, answer)
    raise _ask_owner(context, late, texts, by_model=answer is not None, question=question)


def _without_those_asked_elsewhere(late: LatePayments, context: TaskContext) -> LatePayments:
    """A customer who stands in a list that waits for the owner (of anybody) is left to that
    list: two employees never remind the same customer (S17-07)."""
    from app.models.control import Approval

    waiting = db.session.scalars(
        scoped(Approval, context.company_id)
        .with_only_columns(Approval.card)
        .where(Approval.status == "pending", Approval.task_id != context.task_id)
        .where(Approval.action["tool"].astext == NOTE_REMINDERS)
    )
    taken = {row["contact_id"] for card in waiting for row in card.get("reminders", [])}
    kept = tuple(who for who in late.to_remind if str(who.contact_id) not in taken)
    return replace(late, to_remind=kept)


def in_this_go(late: LatePayments) -> dict[str, LateCustomer]:
    """The customers of one round, by the name the model knows them by."""
    letters = ascii_uppercase[:MOST_AT_ONCE]
    return {f"{ALIAS} {a}": who for a, who in zip(letters, late.to_remind, strict=False)}


def _ask_owner(
    context: TaskContext,
    late: LatePayments,
    texts: list[tuple[LateCustomer, str]],
    *,
    by_model: bool,
    question: str | None,
) -> AskOwner:
    total = sum(customer.late_minor for customer, _ in texts)
    who = "1 customer" if len(texts) == 1 else f"{len(texts)} customers"
    headline = f"Remind {who} to pay {format_money(total, late.currency)}."
    reminders = [_row(customer) | {"text": text} for customer, text in texts]
    note = context.checkpoint.get("note")
    later = len(late.to_remind) - len(in_this_go(late))
    card = {
        "headline": headline,
        "reminders": reminders,
        "total_minor": total,
        "later": later,
        "because": f'You asked: "{note}"' if note else context.checkpoint.get("why"),
        "question": question,
    }
    return AskOwner(
        NOTE_REMINDERS,
        {
            "reminders": [
                {
                    "contact_id": str(customer.contact_id),
                    "late_minor": customer.late_minor,
                    "text": text,
                }
                for customer, text in texts
            ]
        },
        summary=headline,
        card=card,
        result={
            "headline": headline,
            "reminders": reminders,
            "day": late.day.isoformat(),
            "currency": late.currency,
            "words_by": "model" if by_model else "code",
        },
    )


def _texts(late: LatePayments, answer: dict[str, Any] | None) -> list[tuple[LateCustomer, str]]:
    customers = in_this_go(late)
    if answer is None:
        return [(who, plain_text(who, late.currency)) for who in customers.values()]
    any_alias = re.compile("|".join(rf"\b{alias}\b" for alias in customers))
    said = {entry["customer"]: entry["text"].strip() for entry in answer["reminders"]}
    return [
        (who, any_alias.sub(lambda found: customers[found[0]].name, said[alias]))
        for alias, who in customers.items()
        if alias not in answer["leave_out"]
    ]


def plain_text(customer: LateCustomer, currency: str) -> str:
    amount = format_money(customer.late_minor, currency)
    bills = f" ({', '.join(customer.references)})" if customer.references else ""
    return (
        f"Hello {customer.name}, a friendly reminder: {amount} from "
        f"{spoken_date(customer.since)}{bills} is not paid yet. Could you please pay it soon? "
        "Thank you!"
    )


def _row(customer: LateCustomer) -> dict[str, Any]:
    return {
        "contact_id": str(customer.contact_id),
        "name": customer.name,
        "late_minor": customer.late_minor,
        "since": customer.since.isoformat(),
        "agreed_days": customer.agreed_days,
        "days_late": customer.days_late,
        "references": list(customer.references),
    }


def _tables(late: LatePayments) -> dict[str, Any]:
    return {
        "day": late.day.isoformat(),
        "currency": late.currency,
        "late": [_row(customer) for customer in late.to_remind],
        "reminded": [_row(customer) for customer in late.reminded],
    }


# --- What the model sees and answers ------------------------------------------------------


def describe_late_payments(company_id: uuid.UUID, _: Any) -> dict[str, Any]:
    late = late_payments(get_company(company_id))
    return {
        "customers": [
            {
                "customer": alias,
                "is_late_with": format_money(who.late_minor, late.currency),
                "date_of_the_sale": spoken_date(who.since),
                "days_late": who.days_late,
            }
            | ({"bills": ", ".join(who.references)} if who.references else {})
            for alias, who in in_this_go(late).items()
        ]
    }


def answer_schema(aliases: list[str]) -> dict[str, Any]:
    entry = {
        "customer": {"type": "string", "enum": aliases},
        "text": {"type": "string"},
    }
    return {
        "type": "object",
        "properties": {
            "reminders": {
                "type": "array",
                "items": {"type": "object", "properties": entry, "required": list(entry)},
            },
            "leave_out": {"type": "array", "items": {"type": "string", "enum": aliases}},
        },
        "required": ["reminders", "leave_out"],
    }


def find_mistakes(
    late: LatePayments, answer: dict[str, Any], *, note: str | None = None
) -> list[str]:
    try:
        texts = [(entry["customer"], entry["text"].strip()) for entry in answer["reminders"]]
        leave_out = list(answer["leave_out"])
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]
    customers = in_this_go(late)
    named = [alias for alias, _ in texts]
    problems = [
        f"leave_out: there is no {alias!r}." for alias in leave_out if alias not in customers
    ]
    problems += [
        f"leave_out: the owner did not speak of {alias}."
        for alias in leave_out
        if alias in customers and not re.search(rf"\b{alias}\b", note or "")
    ]
    for alias in dict.fromkeys(named):
        if alias not in customers:
            problems.append(f"reminders: there is no {alias!r}.")
        elif named.count(alias) > 1:
            problems.append(f"reminders: {alias} is listed more than once.")
    problems += [
        f"reminders: {alias} is missing."
        for alias in customers
        if alias not in named and alias not in leave_out
    ]
    for alias, text in texts:
        if alias in customers and alias not in leave_out:
            problems += _wrong_in_text(late, customers, alias, text)
    return problems


def _wrong_in_text(
    late: LatePayments, customers: dict[str, LateCustomer], alias: str, text: str
) -> list[str]:
    who = customers[alias]
    # Only this customer is in the book, so another one's name or amount is a mistake
    book = FactBook(alias=ALIAS, names_only=True)
    facts = book.about(alias)
    facts.money_minor.add(who.late_minor)
    facts.dates.add(who.since)
    facts.days |= {Decimal(who.days_late), Decimal(who.days_late + who.agreed_days)}
    for reference in who.references:
        # Its number is no claim about money or days
        book.about(reference)
    where = f"text for {alias}"
    problems = book.check(where, text, longest=LONGEST_TEXT, about=alias)
    if not re.search(rf"\b{alias}\b", text):
        problems.append(f"{where}: greet the customer as {alias}.")
    if not any(char.isdigit() for char in text):
        problems.append(f"{where}: say that {format_money(who.late_minor, late.currency)} is late.")
    problems += [
        f"{where}: name {reference}."
        for reference in who.references
        if reference.casefold() not in text.casefold()
    ]
    if _PLACEHOLDER.search(text):
        problems.append(f"{where}: leave nothing to fill in.")
    return problems


def _names(company_id: uuid.UUID) -> list[str]:
    query = scoped(Contact, company_id).where(Contact.kind.in_(WHO_PAYS))
    return [contact.name for contact in db.session.scalars(query)]


def hide_customers(note: str, customers: dict[str, LateCustomer], everybody: list[str]) -> str:
    """The owner's words without customers' names, also when only the first one is written.
    "Joseph" means the one of this round, if there are two."""
    names = {who.name: alias for alias, who in customers.items()}
    names |= {name: "another customer" for name in everybody if name not in names}
    return hide_names(note, names, least_words=1)


# --- The action ---------------------------------------------------------------------------


class ReminderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_id: uuid.UUID
    late_minor: int = Field(gt=0)
    text: str = Field(min_length=1, max_length=2 * LONGEST_TEXT)


class NoteRemindersIn(BaseModel):
    """Exactly the texts the owner read."""

    model_config = ConfigDict(extra="forbid")

    reminders: list[ReminderIn] = Field(min_length=1)

    @model_validator(mode="after")
    def once_each(self) -> NoteRemindersIn:
        if len({each.contact_id for each in self.reminders}) < len(self.reminders):
            raise ValueError("a customer is named twice")
        return self


def _still_true(company_id: uuid.UUID, wanted: NoteRemindersIn) -> Impact:
    check_still_late(company_id, {each.contact_id: each.late_minor for each in wanted.reminders})
    return Impact()


def _note(company_id: uuid.UUID, wanted: NoteRemindersIn, actor: Actor) -> dict[str, Any]:
    texts = {each.contact_id: each.text for each in wanted.reminders}
    note_reminders(company_id, texts, actor=actor)
    if len(texts) == 1:
        headline = "1 reminder is ready. Copy the text and send it yourself."
    else:
        headline = f"{len(texts)} reminders are ready. Copy each text and send it yourself."
    reminders = [each.model_dump(mode="json") for each in wanted.reminders]
    return {"headline": headline, "reminders": reminders}


LATE_PAYMENTS_TOOL = Tool(
    name=LATE_PAYMENTS,
    description="The customers who are late with paying: how much, since when.",
    label="Looked up who is late with paying",
    allows="See which customers owe money, how much and since when",
    run=describe_late_payments,
)
NOTE_REMINDERS_ACTION = Action(
    name=NOTE_REMINDERS,
    label="Note that customers are reminded",
    allows="Note that a customer was reminded, after you say yes",
    arguments=NoteRemindersIn,
    impact=_still_true,
    carry_out=_note,
)
PAYMENT_REMINDERS_KIND = TaskKind(
    PAYMENT_REMINDERS,
    run_payment_reminders,
    step_labels={"find_late_payments": "Found out who is late with paying"},
    owner_only=True,
    plans_again=True,
    takes_changes=True,
)
