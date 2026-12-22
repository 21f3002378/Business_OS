"""The funds check: code calculates what is left, the Finance Manager says what it means.

Money held for customers and money promised to suppliers is never shown as money to spend
(decision D35). The model gets the free amount only, so it cannot call the rest free.
"""

from __future__ import annotations

import re
import uuid
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.core.fact_check import FactBook
from app.core.money import format_money
from app.core.task_kinds import TaskContext, TaskKind
from app.engine.agent import Brief, answer_from_facts, look_up
from app.engine.steps import record
from app.engine.tools.registry import Tool
from app.services.company.companies import get_company
from app.services.records.finance import USUAL_DAYS, CashCheck, cash_after

FUNDS_CHECK = "fin.funds_check"
CASH_CHECK = "fin_cash_check"

INSTRUCTIONS = """\
A colleague wants to buy something. Say whether the business has the money for it. You do not
decide about the purchase; the CEO and the owner do.

- headline: one sentence: is there enough, and what is left afterwards.
- advice: one or two short sentences: what that means, next to what a usual month costs. If
  money is missing, say how much, and that this money belongs to customers or is promised to
  suppliers."""

MAX_LENGTHS = {"headline": 250, "advice": 400}
SCHEMA = {
    "type": "object",
    "properties": {"headline": {"type": "string"}, "advice": {"type": "string"}},
    "required": ["headline", "advice"],
}
_SAYS_KEEP = re.compile(r"\bkeep\b|\bkept\b|\bin hand\b|\breserve", re.IGNORECASE)
_SAYS_MISSING = re.compile(r"\bmissing\b|\bnot enough\b|\bshort\b|\btoo little\b", re.IGNORECASE)


class Purchase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    purchase_minor: int = Field(gt=0, description="What the purchase costs, in paise")


def run_funds_check(context: TaskContext) -> dict[str, Any]:
    """Checks what the parts it waited for would cost together."""
    purchase = sum(part.result.get("total_minor", 0) for part in context.parts.values())
    company = get_company(context.company_id)
    with record(context, "code", "calculate_cash", {"purchase_minor": purchase}) as step:
        check = cash_after(company, purchase)
        step.output = check.as_dict()
    result = check.as_dict() | {"currency": company.currency}
    if not purchase:
        return result | {
            "headline": "There is nothing to pay for.",
            "advice": "",
            "words_by": "code",
        }
    facts = look_up(context, CASH_CHECK, {"purchase_minor": purchase})
    words = answer_from_facts(
        context,
        Brief(
            instructions=INSTRUCTIONS,
            output_schema=SCHEMA,
            check=lambda answer: find_mistakes(check, answer),
        ),
        facts,
    )
    if words:
        said = {key: words[key].strip() for key in SCHEMA["required"]} | {"words_by": "model"}
    else:
        said = plain_words(check, company.currency)
    return result | said


def plain_words(check: CashCheck, currency: str) -> dict[str, Any]:
    def money(amount_minor: int) -> str:
        return format_money(amount_minor, currency)

    usual = f"A usual month costs {money(check.usual_month_minor)}."
    if check.verdict == "short":
        headline = f"There is not enough money: {money(-check.left_minor)} is missing."
        advice = "It would come out of money that belongs to customers or is promised to suppliers."
    elif check.verdict == "reserve":
        headline = (
            f"It can be paid, but it uses money you keep in hand: only {money(check.left_minor)} "
            f"is left."
        )
        advice = f"You keep {money(check.keep_minor)} in hand."
    elif check.verdict == "tight":
        headline = f"It can be paid, but only {money(check.left_minor)} is left."
        advice = f"That is less than a usual month costs ({money(check.usual_month_minor)})."
    else:
        headline = f"There is enough money: {money(check.left_minor)} is left afterwards."
        advice = usual
    return {"headline": headline, "advice": advice, "words_by": "code"}


def describe_cash(company_id: uuid.UUID, wanted: Purchase) -> dict[str, Any]:
    company = get_company(company_id)
    check = cash_after(company, wanted.purchase_minor)
    about = {
        "money_free_to_spend_now": format_money(free_minor(check), company.currency),
        "this_purchase": format_money(check.purchase_minor, company.currency),
        "a_usual_month_costs": format_money(check.usual_month_minor, company.currency),
        "result": check.verdict,
    }
    if check.left_minor < 0:
        about["missing"] = format_money(-check.left_minor, company.currency)
    else:
        about["left_afterwards"] = format_money(check.left_minor, company.currency)
    return about


def free_minor(check: CashCheck) -> int:
    """What may be spent before this purchase: without customers' and promised money."""
    return check.left_minor + check.purchase_minor


def add_cash(book: FactBook, check: CashCheck) -> None:
    """Teach a fact book the amounts of a check, each with the words that go with it."""
    book.label(free_minor(check), "free", "spend", "available", "have", "has", "now")
    book.label(check.purchase_minor, "purchase", "cost", "buy", "pay", "order", "spend", "total")
    book.label(check.usual_month_minor, "usual", "month")
    if check.keep_minor:
        book.label(check.keep_minor, "keep", "kept", "hand", "reserve", "stay", "always")
    if check.left_minor < 0:
        book.label(-check.left_minor, "missing", "short", "enough", "lack")
    else:
        book.label(check.left_minor, "left", "remain", "leave", "keep", "still")
    book.general.days.add(Decimal(USUAL_DAYS))


def hides_missing_money(check: CashCheck, *texts: str) -> bool:
    """Whether money is missing and none of the texts says so."""
    return check.verdict == "short" and not any(_SAYS_MISSING.search(text) for text in texts)


def find_mistakes(check: CashCheck, answer: dict[str, Any]) -> list[str]:
    try:
        texts = {key: answer[key].strip() for key in SCHEMA["required"]}
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]
    book = FactBook(names_only=True)
    add_cash(book, check)
    problems = [f"{key}: it is empty." for key, text in texts.items() if not text]
    for key, text in texts.items():
        problems += book.check(key, text, longest=MAX_LENGTHS[key])
    if hides_missing_money(check, texts["headline"]):
        problems.append("headline: say that money is missing.")
    if check.verdict == "reserve" and not _SAYS_KEEP.search(
        f"{texts['headline']} {texts['advice']}"
    ):
        problems.append("advice: say that it uses money the owner keeps in hand.")
    return problems


CASH_CHECK_TOOL = Tool(
    name=CASH_CHECK,
    description="What is free to spend, and what is left after a purchase.",
    label="Looked up what is free to spend",
    allows="See how much money is free to spend",
    run=describe_cash,
    arguments=Purchase,
)
FUNDS_CHECK_KIND = TaskKind(
    FUNDS_CHECK,
    run_funds_check,
    step_labels={"calculate_cash": "Calculated what is left after the purchase"},
    owner_only=True,
    asks="Please check if there is enough money for this.",
)
