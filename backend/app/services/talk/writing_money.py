"""Money that the owner writes down: spent something, money came in (sprint 11)."""

from __future__ import annotations

from typing import Any

from app.core.day_words import day_in_words
from app.core.history import Actor
from app.core.money import format_money
from app.core.scope import scoped
from app.core.sentences import say
from app.core.writing import (
    Field,
    Question,
    Understood,
    WriteKind,
    amount_of,
    day_of,
    pick,
    text_of,
)
from app.core.writing_local import register as register_local
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.ledger import CUSTOMER_ADVANCE, LEDGER_CATEGORIES
from app.services.company.companies import today_in
from app.services.records import ledger
from app.services.records.receivables import money_came_in

SPEND_CATEGORIES = tuple(
    category
    for category in LEDGER_CATEGORIES
    if category not in (CUSTOMER_ADVANCE, "owner_funds", "sales")
)
CAME_IN_CATEGORIES = ("sales", "owner_funds", "other")
ENTRY = "ledger_entry"


def _entries(*entries: Any) -> list[dict[str, str]]:
    return [{"type": ENTRY, "id": str(entry.id)} for entry in entries]


# --- Spent ------------------------------------------------------------------------------------


def look_spent(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    problems: list[str] = []
    today = today_in(company)
    amount = amount_of(data, "amount_minor", problems, label="amount")
    day = day_of(data, today, problems)
    category = data.get("category") or "other"
    if category not in SPEND_CATEGORIES:
        category = "other"
    what = text_of(data, "what") or category.replace("_", " ")
    to = text_of(data, "to", limit=80)
    words = f"You spent {format_money(amount, company.currency)} on {what}"
    words += f" to {to}" if to else ""
    words += f" {day_in_words(day, today)}."
    cleaned = {
        "amount_minor": amount,
        "category": category,
        "what": what,
        "to": to,
        "on": day.isoformat(),
    }
    return Understood("spent", cleaned, words if amount else "", problems=problems)


def save_spent(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    data = found.data
    entry = ledger.record_expense(
        company.id,
        data["amount_minor"],
        category=data["category"],
        on=_day(data),
        description=(data["what"] + (f" ({data['to']})" if data["to"] else ""))[:200],
        actor=actor,
    )
    return _entries(entry)


# --- Came in ----------------------------------------------------------------------------------


def look_came_in(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    problems: list[str] = []
    questions: list[Question] = []
    notes: list[str] = []
    today = today_in(company)
    amount = amount_of(data, "amount_minor", problems, label="amount")
    day = day_of(data, today, problems)
    category = data.get("category") or "sales"
    if category not in CAME_IN_CATEGORIES:
        category = "sales"
    name = text_of(data, "from", limit=80)
    what = text_of(data, "what")
    money = format_money(amount, company.currency)

    # A customer with bills open: the money goes against the oldest bill first
    bills: list[dict[str, Any]] = []
    rest = amount
    if name and category == "sales" and amount:
        people = {
            contact.id: contact.name
            for contact in db.session.scalars(
                scoped(Contact, company.id).where(Contact.kind.in_(("customer", "client")))
            )
        }
        who, _ = pick("customer", name, people, answers, questions)
        if who is not None:
            open_ones = sorted(
                (
                    each
                    for each in ledger.open_entries(company.id, "receivable")
                    if each.contact_id == who and each.entry_date <= day
                ),
                key=lambda each: (each.entry_date, str(each.id)),
            )
            for each in open_ones:
                if not rest:
                    break
                paid = min(rest, each.open_minor)
                bills.append(
                    {
                        "bill_id": str(each.id),
                        "amount_minor": paid,
                        "bill": each.reference or each.description,
                        "bill_open_minor": each.open_minor,
                    }
                )
                rest -= paid
    words = f"{money} came in"
    if name:
        words += f" from {name}"
    if what:
        words += f" for {what}"
    words += f" {day_in_words(day, today)}."
    for bill in bills:
        left = bill["bill_open_minor"] - bill["amount_minor"]
        paid = format_money(bill["amount_minor"], company.currency)
        notes.append(
            f"{paid} goes against “{bill['bill']}”"
            + (
                f"; {format_money(left, company.currency)} is still open."
                if left
                else "; that bill is paid then."
            )
        )
    if bills and rest:
        notes.append(
            f"{format_money(rest, company.currency)} is more than they owed: it is income."
        )
    cleaned = {
        "amount_minor": amount,
        "from": name,
        "what": what,
        "category": category,
        "on": day.isoformat(),
        "pays": bills,
        "rest_minor": rest if amount else 0,
    }
    # Which bills it pays is part of what the owner sees, so it is part of the words saved against
    if notes:
        words += " " + " ".join(notes)
    return Understood(
        "came_in",
        cleaned,
        words if amount else "",
        notes=[],
        questions=questions,
        problems=problems,
    )


def save_came_in(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    import uuid

    data = found.data
    day = _day(data)
    made = []
    for bill in data["pays"]:
        made.append(
            money_came_in(
                company.id, uuid.UUID(bill["bill_id"]), bill["amount_minor"], on=day, actor=actor
            )
        )
    if data["rest_minor"]:
        description = " ".join(
            part for part in (data["what"], f"from {data['from']}" if data["from"] else "") if part
        )
        made.append(
            ledger.record_income(
                company.id,
                data["rest_minor"],
                category=data["category"],
                on=day,
                description=(description or "Money came in")[:200],
                actor=actor,
            )
        )
    return _entries(*made)


def undo_entries(company: Company, refs: list[dict[str, str]], actor: Actor) -> None:
    import uuid

    for ref in refs:
        if ref["type"] == ENTRY:
            ledger.undo_entry(company.id, uuid.UUID(ref["id"]), actor=actor)


def _day(data: dict[str, Any]):
    from datetime import date

    return date.fromisoformat(data["on"])


MONEY_KINDS = (
    WriteKind(
        key="spent",
        label="Spent money",
        fields=(
            Field("amount_minor", "How much", "money"),
            Field("what", "On what", "text", required=False),
            Field("to", "Paid to", "text", required=False),
            Field("category", "Kind of cost", "choice", required=False, choices=SPEND_CATEGORIES),
            Field("on", "Which day", "date", required=False),
        ),
        look=look_spent,
        save=save_spent,
        undo=undo_entries,
    ),
    WriteKind(
        key="came_in",
        label="Money came in",
        fields=(
            Field("amount_minor", "How much", "money"),
            Field("from", "From whom", "text", required=False),
            Field("what", "For what", "text", required=False),
            Field("category", "Kind", "choice", required=False, choices=CAME_IN_CATEGORIES),
            Field("on", "Which day", "date", required=False),
        ),
        look=look_came_in,
        save=save_came_in,
        undo=undo_entries,
    ),
)


# --- In the owner's language, and what changes (S20-03) ---------------------------------------


def _day_words(company: Company, data: dict[str, Any]) -> str:
    from datetime import date

    from app.core.day_words import day_in_hindi

    return day_in_hindi(date.fromisoformat(data["on"]), today_in(company))


def cash_change(company: Company, minus: int = 0, plus: int = 0) -> dict[str, str]:
    """Cash before and after, from the ledger as it stands now."""
    now = ledger.totals(company.id).cash_minor
    return {
        "what": "cash",
        "name": "",
        "before": format_money(now, company.currency),
        "after": format_money(now - minus + plus, company.currency),
    }


def words_spent(company: Company, data: dict[str, Any], language: str) -> str | None:
    if language != "hi":
        return None
    to = say("w_spent_to", "hi", to=data["to"]) if data["to"] else ""
    return say(
        "w_spent",
        "hi",
        when=_day_words(company, data),
        what=data["what"],
        money=format_money(data["amount_minor"], company.currency),
        to=to,
    )


def words_came_in(company: Company, data: dict[str, Any], language: str) -> str | None:
    if language != "hi":
        return None
    return say(
        "w_came_in",
        "hi",
        when=_day_words(company, data),
        money=format_money(data["amount_minor"], company.currency),
        from_=say("w_from", "hi", name=data["from"]) if data["from"] else "",
        for_=say("w_for", "hi", what=data["what"]) if data["what"] else "",
    )


register_local(
    "spent",
    words=words_spent,
    changes=lambda company, data: [cash_change(company, minus=data["amount_minor"])],
)
register_local(
    "came_in",
    words=words_came_in,
    changes=lambda company, data: [cash_change(company, plus=data["amount_minor"])],
)
