"""The owner's "Change" to a quote, in their own words, turned into exact lines (D70).

The model says which line is meant and what the sentence says about it. Code checks that the
words and numbers are the owner's, and works out the new quote. A discount is only ever given
here, by the owner. Whatever is not clear is asked again.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from app.core.quantities import plain
from app.core.spoken_numbers import in_digits
from app.core.task_kinds import TaskContext
from app.core.words import GROUP_WORDS, list_words, speaks_of, words_of
from app.packs.client_work.figures import MOST_OF_ONE
from app.packs.client_work.models import PriceItem
from app.packs.client_work.reading import as_number, numbers_in
from app.runtime.agent import Brief, answer_from_facts
from app.runtime.data_rule import ai_may_read

INSTRUCTIONS = """\
You sent the owner this quote for a client. The owner answered with the text in "owner_wrote",
in English, Hindi or a mix of both. Say what the owner wants, so that the software can work out
the new quote.

- meaning:
  - "change": the owner wants other quantities, to leave a line out, to add a line of the price
    list, or to give a discount in percent, and says clearly which and how much.
  - "something_else": the text asks for anything else, even if it also asks for one of these. For
    example another price, a discount in rupees, work that is not in the price list, other
    words in the letter, or another date.
  - "unclear": the text does not say which line or how much.
- changes: only for "change", one entry for each line that changes. Leave out what stays.
  - how: "set_to" when the text says how many there should be, "more_by" or "less_by" when it
    says how many to add or take away, "leave_out" when the line is not wanted.
  - number: copied from the text. For "leave_out" give 0.
- discount: "give" if the text gives the client a percentage, "remove" if the text says that there
  should be none, else "not_said".
- discount_percent: the number from the text, or 0.

Examples: "10 percent less" is discount "give", 10. "Only 5 pages" is the line for the page, set_to,
5. "Without the logo" is the logo, leave_out."""

MEANINGS = ("unclear", "change", "something_else")
HOW = ("set_to", "more_by", "less_by", "leave_out")
DISCOUNTS = ("not_said", "give", "remove")
NOT_CHANGED = "So this is the same quote as before."
EXAMPLE = 'Please write for example "10 percent less", "only 5 pages" or "without the logo".'

_PERCENT = re.compile(
    r"(?<![\d.,])(\d+(?:\.\d+)?)\s*"
    r"(?:%|per ?cent\b|pratishat\b|प्रतिशत|फीसदी|फ़ीसदी|परसेंट|पर्सेंट|परसेन्ट|पर्सेन्ट)"
)
# "10 percent less, please" says nothing else, so no model has to read it
_AROUND_A_DISCOUNT = {
    "a", "an", "and", "by", "cheaper", "client", "discount", "down", "for", "give", "him", "her",
    "less", "lower", "make", "off", "on", "please", "price", "reduce", "the", "them", "this", "to",
    "total", "whole", "with", "it", "quote", "ok", "okay", "everything", "all", "of",
    "kam", "karo", "kar", "kijiye", "kardo", "do", "dijiye", "dena", "de", "se", "mein", "me", "ka",
    "chhoot", "chhut", "unko", "unhe",
    "कम", "करो", "कर", "कीजिए", "दो", "दीजिए", "देना", "दे", "से", "में", "का", "की", "छूट", "डिस्काउंट",
    "टोटल", "कुल", "उनको", "उन्हें", "कोटेशन",
}  # fmt: skip


@dataclass(frozen=True)
class Change:
    # Why the owner is asked again, or None when the sentence is clear
    question: str | None = None
    lines: tuple[dict[str, Any], ...] = ()
    discount_percent: int = 0


def read_change(
    context: TaskContext,
    items: list[PriceItem],
    draft: dict[str, Any],
    note: str,
) -> Change:
    """``draft`` is the quote the owner saw. ``note`` has no names of clients any more."""
    percent = only_a_discount(note)
    if percent is not None:
        return new_quote(items, draft, _just_a_discount(percent))
    tier = context.spec.task_type(context.type).tier
    if not ai_may_read(context.company_id, tier):
        return Change(
            "The AI may not read texts of this company, so I only understand a discount, for "
            f'example "10 percent less". {NOT_CHANGED} For anything else, say no and choose the '
            "lines again. You can allow the AI under Control, This company."
        )
    answer = answer_from_facts(
        context,
        Brief(
            instructions=INSTRUCTIONS,
            output_schema=answer_schema([item.name for item in items]),
            check=lambda answer: find_mistakes(items, draft, note, answer),
        ),
        {
            "quote": [
                {"line": line["name"], "how_many": line["quantity"], "unit": line["unit"]}
                for line in draft["lines"]
            ],
            "discount_percent_now": draft["discount_percent"],
            "price_list": [{"line": item.name, "unit": item.unit} for item in items],
            "owner_wrote": note,
        },
    )
    return new_quote(items, draft, answer)


def only_a_discount(note: str) -> Decimal | None:
    note = in_digits(note)
    found = _PERCENT.findall(note)
    rest = set(list_words(_PERCENT.sub(" ", note)))
    if len(found) == 1 and rest <= _AROUND_A_DISCOUNT:
        return Decimal(found[0])
    return None


def _just_a_discount(percent: Decimal) -> dict[str, Any]:
    return {
        "meaning": "change",
        "changes": [],
        "discount": "give",
        "discount_percent": percent,
    }


def answer_schema(items: list[str]) -> dict[str, Any]:
    change = {
        "line": {"type": "string", "enum": items},
        "how": {"type": "string", "enum": list(HOW)},
        "number": {"type": "number"},
    }
    return {
        "type": "object",
        "properties": {
            "meaning": {"type": "string", "enum": list(MEANINGS)},
            "changes": {
                "type": "array",
                "items": {"type": "object", "properties": change, "required": list(change)},
            },
            "discount": {"type": "string", "enum": list(DISCOUNTS)},
            "discount_percent": {"type": "number"},
        },
        "required": ["meaning", "changes", "discount", "discount_percent"],
    }


# --- Does the sentence say that? ----------------------------------------------------------


def find_mistakes(
    items: list[PriceItem], draft: dict[str, Any], note: str, answer: dict[str, Any]
) -> list[str]:
    try:
        meaning, discount = answer["meaning"], answer["discount"]
        percent = as_number(answer["discount_percent"])
        changes = [(c["line"], c["how"], as_number(c["number"])) for c in answer["changes"]]
    except (KeyError, TypeError, InvalidOperation):
        return ["The answer does not have the asked fields."]
    if meaning not in MEANINGS or discount not in DISCOUNTS:
        return ["meaning or discount: use one of the allowed words."]
    if meaning != "change":
        return []
    if not changes and discount == "not_said":
        return ['changes: they are missing. If the text is not clear, the meaning is "unclear".']

    problems = []
    if discount == "give" and percent not in {
        Decimal(p) for p in _PERCENT.findall(in_digits(note))
    }:
        problems.append(f"discount_percent: {plain(percent)} percent is not in the text.")
    known = {item.name: item for item in items}
    quoted = {line["name"] for line in draft["lines"]}
    spoken = words_of(note)
    names = [name for name, *_ in changes]
    for name, how, number in changes:
        if name not in known or how not in HOW:
            problems.append(f"changes: {name!r} or {how!r} is not allowed.")
            continue
        item = known[name]
        named = speaks_of(f"{item.name} {item.unit}", note)
        if names.count(name) > 1:
            problems.append(f"changes: {name} is listed more than once.")
        elif not named and not (name in quoted and spoken & _speaks_of_others(how)):
            problems.append(f"changes: the text does not speak of {name}.")
        elif how in ("leave_out", "less_by") and name not in quoted:
            problems.append(f"changes: {name} is not in the quote.")
        elif how != "leave_out" and number not in (
            numbers_in(note, item.unit, also_together=False) | {Decimal(1)}
        ):
            problems.append(
                f"changes: {plain(number)} for {name} is not in the text. If the text does not "
                'say how many, the meaning is "unclear".'
            )
    return list(dict.fromkeys(problems))


def _speaks_of_others(how: str) -> set[str]:
    """ "Only the logo" leaves the others out, but says no number for them."""
    return GROUP_WORDS if how == "leave_out" else GROUP_WORDS - {
        "only", "just", "rest", "other", "sirf", "baaki", "baki", "सिर्फ", "केवल", "बाकी", "बाक़ी"
    }  # fmt: skip


# --- The new quote ------------------------------------------------------------------------


def new_quote(
    items: list[PriceItem], draft: dict[str, Any], answer: dict[str, Any] | None
) -> Change:
    if answer is None or answer["meaning"] == "unclear":
        return Change(f"I am not sure what I should change. {NOT_CHANGED} {EXAMPLE}")
    if answer["meaning"] == "something_else":
        return Change(
            "I can change how much of each line is in the quote, add or leave out a line of the "
            f"price list, and give a discount in percent. Nothing else. {NOT_CHANGED} {EXAMPLE}"
        )
    percent = draft["discount_percent"]
    if answer["discount"] == "remove":
        percent = 0
    elif answer["discount"] == "give":
        wanted = as_number(answer["discount_percent"])
        if wanted != wanted.to_integral_value() or not 0 <= wanted < 100:
            return Change(f"A discount is a whole number from 0 to 99 percent. {NOT_CHANGED}")
        percent = int(wanted)

    known = {item.name: item for item in items}
    lines = {line["name"]: dict(line) for line in draft["lines"]}
    for change in answer["changes"]:
        item = known[change["line"]]
        before = Decimal(lines[item.name]["quantity"]) if item.name in lines else Decimal(0)
        after = _after(before, change["how"], as_number(change["number"]))
        if after < 0:
            return Change(
                f"The quote has only {plain(before)} of {item.name}, so I cannot take that much "
                f"away. {NOT_CHANGED}"
            )
        if after > MOST_OF_ONE:
            return Change(f"{plain(after)} of {item.name} is too much. {NOT_CHANGED}")
        if after == 0:
            lines.pop(item.name, None)
        else:
            lines[item.name] = {
                "item_id": str(item.id),
                "name": item.name,
                "quantity": plain(after),
            }
    if not lines:
        return Change(
            f"That would leave nothing in the quote. {NOT_CHANGED} If you want no quote, please "
            "say no."
        )
    new = tuple(
        {"item_id": line["item_id"], "name": name, "quantity": line["quantity"]}
        | {"assumed": line.get("assumed", False)}
        for name, line in lines.items()
    )
    if percent == draft["discount_percent"] and _same(new, draft["lines"]):
        return Change(f"That is what the quote has already. {NOT_CHANGED}")
    return Change(lines=new, discount_percent=percent)


def _after(before: Decimal, how: str, number: Decimal) -> Decimal:
    if how == "leave_out":
        return Decimal(0)
    if how == "set_to":
        return number
    return before + number if how == "more_by" else before - number


def _same(new: tuple[dict[str, Any], ...], old: list[dict[str, Any]]) -> bool:
    def amounts(lines: Any) -> dict[uuid.UUID, Decimal]:
        return {uuid.UUID(line["item_id"]): Decimal(line["quantity"]) for line in lines}

    return amounts(new) == amounts(old)


def what_is_different(before: dict[str, Any] | None, now: dict[str, Any]) -> list[str]:
    """Compares the two quotes, so it is true whatever the model read in the owner's words."""
    if before is None:
        return []
    old = {line["name"]: line["quantity"] for line in before["lines"]}
    new = {line["name"]: line["quantity"] for line in now["lines"]}
    found = [f"{name} is left out. It was {old[name]}." for name in old if name not in new]
    found += [f"{name} is new: {new[name]}." for name in new if name not in old]
    found += [
        f"{name}: {new[name]} instead of {old[name]}."
        for name in new
        if name in old and new[name] != old[name]
    ]
    if before["discount_percent"] != now["discount_percent"]:
        found.append(
            f"{now['discount_percent']}% discount instead of {before['discount_percent']}%."
            if before["discount_percent"]
            else f"{now['discount_percent']}% discount."
        )
    return found
