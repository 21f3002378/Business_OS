"""The stock report: code calculates it, the Inventory Manager explains it (decision D31).

The tables come straight from the calculation. The model only writes sentences and the
order of urgency, and every number and item in them is compared with the calculation
before anyone sees the report.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from app.core.task_kinds import TaskContext, TaskKind
from app.packs.inventory.position import (
    Buildable,
    ItemPosition,
    StockPosition,
    stock_position,
)
from app.packs.inventory.units import UNITS, plain
from app.runtime.agent import Brief, run_agent
from app.runtime.steps import record
from app.services.companies import get_company

STOCK_REPORT = "inv.stock_report"

INSTRUCTIONS = """\
Write today's stock report for the owner. Why it is written now: {because}.

First look up what has to be reordered and what can still be made. Then answer:
- headline: one sentence with the most important news.
- to_reorder: every item that has to be reordered, the most urgent first. For each, one or two
  short sentences in "why": how many days it lasts, which product it stops if it stops one, and
  what is already on order, if anything is.
- production: one or two sentences about the products that will stop first and the material that
  stops them.

Give times in days, as you find them. Do not write numbers as words. Do not count things."""

MAX_LENGTHS = {"headline": 250, "why": 350, "production": 500}


def run_stock_report(context: TaskContext) -> dict[str, Any]:
    with record(context, "code", "calculate_stock") as step:
        position = stock_position(get_company(context.company_id))
        tables = _tables(position)
        step.output = tables
    if not position.items and not position.products:
        return tables | _plain_words(position)

    because = context.input.get("because") or "the owner asked for it"
    words = run_agent(
        context,
        Brief(
            instructions=INSTRUCTIONS.format(because=because),
            output_schema=answer_schema(position),
            check=lambda answer: find_mistakes(position, answer),
        ),
    )
    return _in_the_models_order(tables, words) if words else tables | _plain_words(position)


# --- The tables ---------------------------------------------------------------------------


def _tables(position: StockPosition) -> dict[str, Any]:
    return {
        "day": position.day.isoformat(),
        "to_reorder": [_row(item) for item in position.low],
        "enough": [_row(item) for item in position.fine],
        "can_make": [
            {
                "item_id": str(product.item_id),
                "name": product.name,
                "unit": product.unit,
                "quantity": product.quantity,
                "limited_by": list(product.limited_by),
            }
            for product in position.products
        ],
    }


def _row(item: ItemPosition) -> dict[str, Any]:
    coming = item.on_order
    return {
        "item_id": str(item.item_id),
        "name": item.name,
        "unit": item.unit,
        "on_hand": plain(item.on_hand),
        "days_left": item.days_left,
        "reorder_days": item.reorder_days,
        "on_order": plain(coming.quantity) if coming else None,
        "expected_on": coming.expected_on.isoformat() if coming and coming.expected_on else None,
    }


def _in_the_models_order(tables: dict[str, Any], words: dict[str, Any]) -> dict[str, Any]:
    rows = {row["name"]: row for row in tables["to_reorder"]}
    return tables | {
        "headline": words["headline"].strip(),
        "to_reorder": [
            rows[entry["item"]] | {"why": entry["why"].strip()}
            for entry in words.get("to_reorder", [])
        ],
        "production": words.get("production", "").strip(),
        "words_by": "model",
    }


def _plain_words(position: StockPosition) -> dict[str, Any]:
    """A summary without any model, for when its answer could not be trusted."""
    low = position.low
    if not position.items and not position.products:
        headline = "There is no stock to check yet."
    elif not low:
        headline = "Nothing has to be reordered today."
    else:
        one = len(low) == 1
        headline = f"{len(low)} {'item has' if one else 'items have'} to be reordered."
        if low[0].days_left is not None:
            headline += f" {low[0].name} runs out first, in {_days(low[0].days_left)}."
    production = ""
    if position.products:
        first = position.products[0]
        production = (
            f"{first.name} stops first: {first.quantity} {first.unit} can still be made, "
            f"then {' and '.join(first.limited_by)} "
            f"{'is' if len(first.limited_by) == 1 else 'are'} used up."
        )
    return {
        "headline": headline,
        "to_reorder": [_row(item) | {"why": _plain_why(item)} for item in low],
        "production": production,
        "words_by": "code",
    }


def _plain_why(item: ItemPosition) -> str:
    if item.days_left is None:
        return "None is left."
    return f"Lasts {_days(item.days_left)}; the reorder level is {_days(item.reorder_days)}."


def _days(count: int) -> str:
    return f"{count} day" if count == 1 else f"{count} days"


# --- What the model answers, and whether it is true ---------------------------------------


def answer_schema(position: StockPosition) -> dict[str, Any]:
    """Only items that really are low can be named in the list."""
    properties: dict[str, Any] = {"headline": {"type": "string"}}
    if position.low:
        properties["to_reorder"] = {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item": {"type": "string", "enum": [item.name for item in position.low]},
                    "why": {"type": "string"},
                },
                "required": ["item", "why"],
            },
        }
    if position.products:
        properties["production"] = {"type": "string"}
    return {"type": "object", "properties": properties, "required": list(properties)}


def find_mistakes(position: StockPosition, answer: dict[str, Any]) -> list[str]:
    """Compare every item and number in the model's answer with the calculation."""
    try:
        headline = _text(answer["headline"])
        entries = [(_text(e["item"]), _text(e["why"])) for e in answer.get("to_reorder") or []]
        production = _text(answer.get("production") or "")
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]

    problems = []
    if not headline:
        problems.append("headline: it is empty.")
    low = {item.name: item for item in position.low}
    named = [name for name, _ in entries]
    for name in dict.fromkeys(named):
        if name not in low:
            problems.append(f"to_reorder: {name!r} is not an item that has to be reordered.")
        elif named.count(name) > 1:
            problems.append(f"to_reorder: {name} is listed more than once.")
    problems += [f"to_reorder: {name} is missing." for name in low if name not in named]

    facts = _Facts(position)
    problems += facts.check("headline", headline)
    problems += facts.check("production", production)
    for name, why in entries:
        if name in low:
            problems += facts.check("why", why, about=name)
    return problems


def _text(value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError("not a text")
    return value.strip()


NUMBER_WORDS = {
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
}
_WORD = re.compile(rf"\b({'|'.join(NUMBER_WORDS)})\b", re.IGNORECASE)
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_NUMBER = re.compile(
    r"(?<![\w.,])(?P<number>\d[\d,]*(?:\.\d+)?)"
    rf"(?:[\s-]*(?P<unit>days?|weeks?|months?|hours?|pieces?|{'|'.join(UNITS)})\b)?",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")


class _Facts:
    """The numbers that are true for each item, and for the report as a whole."""

    def __init__(self, position: StockPosition) -> None:
        self.days: dict[str, set[Decimal]] = {}
        self.amounts: dict[str, set[tuple[Decimal, str]]] = {}
        self.dates: dict[str, set[str]] = {}
        for item in position.items:
            self._add_item(item)
        for product in position.products:
            self._add_product(product)
        self.counts = {
            Decimal(len(group))
            for group in (position.items, position.low, position.fine, position.products)
        }
        # Longest first: one name may be the start of another
        names = sorted({*self.days, *self.amounts}, key=len, reverse=True)
        self.names = {name.casefold(): name for name in names}
        self._any_name = re.compile(
            "|".join(rf"(?<!\w){re.escape(name)}(?!\w)" for name in names) or r"(?!)",
            re.IGNORECASE,
        )

    def _add_item(self, item: ItemPosition) -> None:
        days = {item.reorder_days}
        if item.days_left is not None:
            days.add(item.days_left)
        self.days.setdefault(item.name, set()).update(map(Decimal, days))
        amounts = self.amounts.setdefault(item.name, set())
        amounts.add((item.on_hand, item.unit))
        if item.on_order:
            amounts.add((item.on_order.quantity, item.unit))
            if item.on_order.expected_on:
                self.dates[item.name] = {item.on_order.expected_on.isoformat()}

    def _add_product(self, product: Buildable) -> None:
        amount = (Decimal(product.quantity), product.unit)
        # A sentence about a material may tell how many products it still allows
        for name in (product.name, *product.limited_by):
            self.amounts.setdefault(name, set()).add(amount)

    def check(self, field: str, text: str, *, about: str | None = None) -> list[str]:
        """What is wrong with one text. Each sentence answers for the items it names."""
        problems = []
        if len(text) > MAX_LENGTHS[field]:
            problems.append(f"{field}: it is too long. Use one or two short sentences.")
        if "inv_" in text:
            problems.append(f"{field}: do not mention tools.")
        known = [about] if about else []
        for sentence in _SENTENCE_END.split(text):
            names = [self.names[found.casefold()] for found in self._any_name.findall(sentence)]
            if names:
                known = [*([about] if about else []), *names]
            # Without the names: "pack of 6" is not a claim
            rest = self._any_name.sub(" ", sentence)
            problems += [f"{field}: {p}" for p in self._wrong_numbers(rest, known)]
        return problems

    def _wrong_numbers(self, sentence: str, names: list[str]) -> Iterable[str]:
        of = f"for {' or '.join(dict.fromkeys(names))}" if names else "here"
        for day in _DATE.findall(sentence):
            if not any(day in self.dates.get(name, ()) for name in names):
                yield f"the date {day} is not right {of}."
        sentence = _DATE.sub(" ", sentence)
        sentence = _WORD.sub(lambda word: NUMBER_WORDS[word[0].lower()], sentence)
        days = set().union(*(self.days.get(name, ()) for name in names))
        amounts = set().union(*(self.amounts.get(name, ()) for name in names))
        for match in _NUMBER.finditer(sentence):
            value = Decimal(match["number"].replace(",", ""))
            unit = (match["unit"] or "").lower()
            if unit.startswith("day"):
                right = value in days
            elif unit.startswith("piece"):
                right = (value, "pcs") in amounts
            elif unit in UNITS:
                right = (value, unit) in amounts
            elif unit:
                right = False
            else:
                right = value in self.counts | days | {amount for amount, _ in amounts}
            if not right:
                yield f"the number {match[0].strip()!r} is not right {of}."


STOCK_REPORT_KIND = TaskKind(
    STOCK_REPORT,
    run_stock_report,
    step_labels={"calculate_stock": "Calculated the stock and what can still be made"},
)
