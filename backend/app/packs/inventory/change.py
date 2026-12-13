"""The owner's "Change" in their own words, turned into exact quantities (decision D39).

The model only says which item is meant and how much less of it. Code checks that the
sentence really says so, calculates the quantities, and never buys more than the owner saw.
Whatever is not clear is asked again. The result is always a new request, never an order.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, Decimal, InvalidOperation
from typing import Any

from app.core.errors import ValidationFailedError
from app.core.fact_check import NUMBER_WORDS
from app.core.task_kinds import TaskContext
from app.packs.inventory.units import UNITS, plain, to_item_unit
from app.runtime.agent import Brief, answer_from_facts

INSTRUCTIONS = """\
You sent the owner this purchase plan. The owner answered with the text in "owner_wrote".
Say what the owner wants, so that the software can calculate the new quantities.

- meaning:
  - "less": the owner wants to buy less of something, or to leave something out, and the text
    says of what and how much.
  - "more": the owner wants more of something than the plan has.
  - "something_else": the text asks for anything else, even if it also asks for less. For
    example another supplier, price or day, an item that is not in the plan, or a task for you.
  - "unclear": the text does not say which item or how much.
- changes: only for "less", one entry for every item that changes. Leave out items that stay
  as they are.
  - how: "buy_only" when the text says how much to buy, "less_by" when it says how much to take
    away, "leave_out" when nothing of the item is wanted.
  - number and unit: copied from the text. Half is 50 percent. For "leave_out" give 0 percent.

Examples: "only half the flour" is flour, buy_only, 50, percent; everything else stays. "Flour
10 kg less" is flour, less_by, 10, kg. "Only the bags" leaves out every item but the bags."""

PERCENT = "percent"
MEANINGS = ("unclear", "less", "more", "something_else")
HOW = ("buy_only", "less_by", "leave_out")
FRACTIONS = {
    "three quarters": 75,
    "three-quarters": 75,
    "two thirds": 67,
    "two-thirds": 67,
    "half": 50,
    "1/2": 50,
    "½": 50,
    "third": 33,
    "1/3": 33,
    "quarter": 25,
    "1/4": 25,
    "¼": 25,
}
UNIT_WORDS = {
    **{unit: unit for unit in UNITS},
    **dict.fromkeys(("%", "percent", "per cent"), PERCENT),
    **dict.fromkeys(("kgs", "kilo", "kilos", "kilogram", "kilograms"), "kg"),
    **dict.fromkeys(("gm", "gms", "gram", "grams"), "g"),
    **dict.fromkeys(("litre", "litres", "liter", "liters", "ltr"), "l"),
    **dict.fromkeys(("pc", "piece", "pieces"), "pcs"),
}
# With one of these, the text also speaks of items it does not name
GROUP_WORDS = {"all", "everything", "each", "every", "both", "only", "just", "rest", "other"}

_FRACTION = re.compile(
    "|".join(rf"(?<!\w){re.escape(word)}(?!\w)" for word in FRACTIONS), re.IGNORECASE
)
_AMOUNT = re.compile(
    rf"(?<![\w.,/])(\d[\d,]*(?:\.\d+)?|{'|'.join(NUMBER_WORDS)})(?![\d/])\s*"
    rf"({'|'.join(sorted(map(re.escape, UNIT_WORDS), key=len, reverse=True))})?(?![a-z])",
    re.IGNORECASE,
)

NOT_CHANGED = "So this is the same request as before."


@dataclass(frozen=True)
class Change:
    # Why the owner is asked again, or None when the sentence is clear
    question: str | None = None
    # The exact quantity of every item of the plan; 0 leaves it out
    wanted: dict[str, str] = field(default_factory=dict)


def read_change(context: TaskContext, lines: dict[str, list[dict[str, Any]]], note: str) -> Change:
    """``lines`` are those of the plan the owner saw, by the made-up name of the supplier.
    ``note`` has no names of suppliers any more."""
    answer = answer_from_facts(
        context,
        Brief(
            instructions=INSTRUCTIONS,
            output_schema=answer_schema([line["name"] for line in _all(lines)]),
            check=lambda answer: find_mistakes(lines, note, answer),
        ),
        {
            "plan": [
                {
                    "item": line["name"],
                    "buy": f"{line['quantity']} {line['unit']}",
                    "supplier": supplier,
                }
                for supplier, its_lines in lines.items()
                for line in its_lines
            ],
            "owner_wrote": note,
        },
    )
    return new_quantities(_all(lines), answer)


def answer_schema(items: list[str]) -> dict[str, Any]:
    change = {
        "item": {"type": "string", "enum": items},
        "how": {"type": "string", "enum": list(HOW)},
        "number": {"type": "number"},
        "unit": {"type": "string", "enum": [PERCENT, *UNITS]},
    }
    return {
        "type": "object",
        "properties": {
            "meaning": {"type": "string", "enum": list(MEANINGS)},
            "changes": {
                "type": "array",
                "items": {"type": "object", "properties": change, "required": list(change)},
            },
        },
        "required": ["meaning", "changes"],
    }


# --- Does the sentence say that? ----------------------------------------------------------


def find_mistakes(
    lines: dict[str, list[dict[str, Any]]], note: str, answer: dict[str, Any]
) -> list[str]:
    try:
        meaning = answer["meaning"]
        changes = [
            (c["item"], c["how"], _number(c["number"]), c["unit"]) for c in answer["changes"]
        ]
    except (KeyError, TypeError, InvalidOperation):
        return ["The answer does not have the asked fields."]
    if meaning not in MEANINGS:
        return [f"meaning: use one of {', '.join(MEANINGS)}."]
    if meaning != "less":
        return []
    if not changes:
        return ['changes: they are missing. If the text is not clear, the meaning is "unclear".']

    units = {line["name"]: line["unit"] for line in _all(lines)}
    spoken_of = _items_spoken_of(lines, note)
    if not spoken_of and {name for name, *_ in changes} == set(units):
        # "Buy half": the same for everything
        spoken_of = set(units) if len({change[1:] for change in changes}) == 1 else set()
    problems = []
    names = [name for name, *_ in changes]
    for name, how, number, unit in changes:
        if name not in units or how not in HOW:
            problems.append(f"changes: {name!r} or {how!r} is not allowed.")
        elif names.count(name) > 1:
            problems.append(f"changes: {name} is listed more than once.")
        elif name not in spoken_of:
            problems.append(f"changes: the text does not speak of {name}.")
        elif how != "leave_out" and not _is_written(note, number, unit, units[name]):
            problems.append(
                f"changes: {plain(number)} {unit} for {name} is not in the text. If the text "
                'does not say how much, the meaning is "unclear".'
            )
    return list(dict.fromkeys(problems))


def _items_spoken_of(lines: dict[str, list[dict[str, Any]]], note: str) -> set[str]:
    """Items that the text names, also by a part of the name or by their supplier."""
    words = _words(note)
    if words & GROUP_WORDS:
        return {line["name"] for line in _all(lines)}
    return {
        line["name"]
        for supplier, its_lines in lines.items()
        for line in its_lines
        if _words(line["name"]) & words or re.search(rf"\b{supplier}\b", note)
    }


def _words(text: str) -> set[str]:
    found = {word for word in re.findall(r"[^\W\d_]+", text.casefold()) if len(word) > 2}
    # "Boxes" also means "box"
    return (
        found | {w[:-1] for w in found if w[-1] == "s"} | {w[:-2] for w in found if w[-2:] == "es"}
    )


def _is_written(note: str, number: Decimal, unit: str, item_unit: str) -> bool:
    if unit == PERCENT and number in {FRACTIONS[f.casefold()] for f in _FRACTION.findall(note)}:
        return True
    for written, word in _AMOUNT.findall(note):
        value = Decimal(NUMBER_WORDS.get(written.casefold(), written).replace(",", ""))
        if value == number and unit == (UNIT_WORDS[word.casefold()] if word else item_unit):
            return True
    return False


def _number(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise TypeError("not a number")
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise InvalidOperation
    return number


# --- The new quantities -------------------------------------------------------------------


def new_quantities(lines: list[dict[str, Any]], answer: dict[str, Any] | None) -> Change:
    example = (
        "Please write the item and how much of it, for example "
        f'"half the {lines[0]["name"]}" or "no {lines[-1]["name"]}".'
    )
    if answer is None or answer["meaning"] == "unclear":
        return Change(f"I am not sure what I should change. {NOT_CHANGED} {example}")
    if answer["meaning"] == "more":
        return Change(f"I can only buy less than planned here, not more. {NOT_CHANGED}")
    if answer["meaning"] == "something_else":
        return Change(
            "I can only change how much is bought, not the supplier, the price, the day or "
            f"anything else. {NOT_CHANGED} {example}"
        )

    planned = {line["name"]: line for line in lines}
    wanted = {line["name"]: Decimal(line["quantity"]) for line in lines}
    for change in answer["changes"]:
        name = change["item"]
        before, unit = wanted[name], planned[name]["unit"]
        try:
            after = _after(before, unit, change)
        except ValidationFailedError as error:
            return Change(f"{name}: {error.message} {NOT_CHANGED} {example}")
        if after > before:
            return Change(
                f"The plan has {plain(before)} {unit} of {name}. I can only buy less than that "
                f"here, not more. {NOT_CHANGED}"
            )
        if after < 0:
            return Change(
                f"The plan has only {plain(before)} {unit} of {name}, so I cannot take that much "
                f"away. {NOT_CHANGED}"
            )
        wanted[name] = after
    if not any(wanted.values()):
        return Change(
            f"That would leave nothing to buy. {NOT_CHANGED} If you want nothing, please reject it."
        )
    if all(wanted[name] == Decimal(line["quantity"]) for name, line in planned.items()):
        return Change(f"That is what the plan has already. {NOT_CHANGED}")
    return Change(
        wanted={planned[name]["item_id"]: plain(quantity) for name, quantity in wanted.items()}
    )


def _after(before: Decimal, unit: str, change: dict[str, Any]) -> Decimal:
    if change["how"] == "leave_out":
        return Decimal(0)
    number = _number(change["number"])
    if change["unit"] == PERCENT:
        share = number if change["how"] == "buy_only" else 100 - number
        # Whole units, as in the plan itself
        return (before * share / 100).to_integral_value(rounding=ROUND_CEILING)
    amount = to_item_unit(number, unit, change["unit"])
    return amount if change["how"] == "buy_only" else before - amount


def _all(lines: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [line for its_lines in lines.values() for line in its_lines]
