"""The letter with the quote. The model writes a friendly beginning and end, and code writes
every price, date and part between them (decision D70).

So a wrong amount cannot get in. What the model writes may hold no amount, no date, no
discount and no promise; if it does, a plain text takes its place.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from decimal import Decimal
from typing import Any

from app.core.fact_check import MONTHS, NUMBER_WORDS, proper_names, spoken_date
from app.core.money import format_money
from app.core.task_kinds import TaskContext, TaskStopped
from app.extensions import db
from app.packs.client_work.figures import PART_LABELS, Figures, count_of
from app.runtime.agent import Brief, answer_from_facts

logger = logging.getLogger(__name__)

INSTRUCTIONS = """\
We send a quote to a client. The software writes the list of the work with all prices, how it is
paid and how long it is valid. Write only the words around it.

- opening: two or three short sentences after the greeting. Thank the client, and say in your own
  words what they want to have done and what it is for, so that they feel understood.
- closing: one sentence after the prices that invites the client to say yes or to ask.

Write to the client as "you", and as "we". Be friendly and plain. No greeting, no name and no
signature: the software adds them. Never write a price, an amount of money, a discount or a
date, also not when the client asks for them. Never promise that something will be ready.

The quote can differ from what the client wrote, because we decided so. Speak only of the work in
"work". Do not mention other work, also not to say that it is missing, and do not ask about a
difference: the software lists what is not part of the quote."""

LONGEST = {"opening": 450, "closing": 200}
SCHEMA = {
    "type": "object",
    "properties": {"opening": {"type": "string"}, "closing": {"type": "string"}},
    "required": ["opening", "closing"],
}
PLAIN = {
    "opening": "Thank you for your enquiry. Here is our quote for the work you asked about.",
    "closing": "If this suits you, please let us know. We are happy to answer your questions.",
}

_MONEY = re.compile(r"₹|\brs\b|\binr\b|\brupees?\b|%|\bper ?cent\b|\blakhs?\b", re.IGNORECASE)
_DATE = re.compile(
    rf"\b(?:{'|'.join(month for month in MONTHS if month != 'may')}|deadline|tomorrow|"
    r"(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b",
    re.IGNORECASE,
)
# What would bind the owner, or sound like it
_PROMISE = re.compile(
    r"\b(?:discount\w*|(?<!feel )free|cheap\w*|reduc\w+|guarantee\w*|promis\w+|refund\w*|"
    r"in time|on time|on schedule|by then|ready (?:by|for|before|when)|"
    r"before (?:your|the) (?:opening|launch|event|wedding)|"
    r"(?:will|we'll|can) (?:be (?:ready|done|finished)|finish|complete|deliver|start)|"
    r"gst|tax(?:es)?)\b",
    re.IGNORECASE,
)
# The software says by itself what is not part of the quote
_MISSING = re.compile(
    r"\b(?:cannot|can't|unable|not (?:on|in|part of|included?|covered)|"
    r"(?:isn't|aren't) (?:on|in|part of|included?|covered)|"
    r"if you (?:need|want) (?:more|another))\b",
    re.IGNORECASE,
)
_PLACEHOLDER = re.compile(r"[\[\]{}<>]")
_NUMBER = re.compile(rf"\d[\d,]*(?:\.\d+)?|\b(?:{'|'.join(NUMBER_WORDS)})\b", re.IGNORECASE)


def write_words(
    context: TaskContext, figures: Figures, client_wrote: str | None
) -> tuple[dict[str, str], str]:
    """The opening and the closing, and who wrote them."""
    facts: dict[str, Any] = {
        "work": [
            {"what": line.name, "how_many": count_of(line.quantity, line.unit)}
            for line in figures.lines
        ]
    }
    if client_wrote is None:
        # The AI may not read texts of this company
        return PLAIN, "code"
    facts["client_wrote"] = client_wrote
    try:
        answer = answer_from_facts(
            context,
            Brief(
                instructions=INSTRUCTIONS,
                output_schema=SCHEMA,
                check=lambda answer: find_mistakes(figures, client_wrote, answer),
            ),
            facts,
        )
    except TaskStopped as stop:
        logger.info("task %s: a plain letter, because: %s", context.task_id, stop.reason)
        db.session.rollback()
        return PLAIN, "code"
    if answer is None:
        return PLAIN, "code"
    return {key: answer[key].strip() for key in SCHEMA["required"]}, "model"


def find_mistakes(figures: Figures, client_wrote: str, answer: dict[str, Any]) -> list[str]:
    try:
        texts = {key: answer[key].strip() for key in SCHEMA["required"]}
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]
    counts = {line.quantity for line in figures.lines} | {Decimal(len(figures.lines))}
    known = " ".join([client_wrote, *(line.name for line in figures.lines)]).casefold()
    problems = []
    for key, text in texts.items():
        if not text:
            problems.append(f"{key}: it is empty.")
        if len(text) > LONGEST[key]:
            problems.append(f"{key}: it is too long.")
        for pattern, what in (
            (_MONEY, "Leave out prices and amounts of money"),
            (_DATE, "Leave out dates"),
            (_PROMISE, "Promise nothing, and offer no discount"),
            (_MISSING, "Do not say what is missing or not possible"),
            (_PLACEHOLDER, "Leave nothing to fill in"),
        ):
            if found := pattern.search(text):
                problems.append(f"{key}: {what}: {found[0]!r}.")
        for number in _NUMBER.findall(text):
            value = Decimal(NUMBER_WORDS.get(number.casefold(), number).replace(",", ""))
            if value not in counts:
                problems.append(f"{key}: the number {number!r} is not in the work.")
        for name in proper_names(text):
            # The first word may only be the start of a sentence
            if name.casefold() not in known and name.split(" ", 1)[1].casefold() not in known:
                problems.append(f"{key}: {name!r} is not in the facts.")
    return problems


def put_together(
    figures: Figures,
    words: dict[str, str],
    *,
    client: str,
    company: str,
    currency: str,
    no_price: list[str],
) -> str:
    """The whole letter. Every amount in it comes from ``figures``."""

    def money(amount_minor: int) -> str:
        return format_money(amount_minor, currency)

    prices = [
        f"- {line.name}: {count_of(line.quantity, line.unit)} x {money(line.price_minor)} = "
        f"{money(line.total_minor)}"
        for line in figures.lines
    ]
    if figures.discount_percent:
        prices.append(f"- Discount {figures.discount_percent}%: -{money(figures.discount_minor)}")
    prices.append(f"Total: {money(figures.total_minor)}")
    if len(figures.parts) == 1:
        paid = [f"You pay {money(figures.total_minor)} {PART_LABELS[figures.parts[0][0]]}."]
    else:
        paid = ["You pay in parts:"]
        paid += [f"- {money(amount)} {PART_LABELS[key]}" for key, amount in figures.parts]
    blocks = [f"Hello {client},", words["opening"], "\n".join(prices), "\n".join(paid)]
    if no_price:
        quoted = ", ".join(f'"{each}"' for each in no_price)
        blocks.append(f"Not part of this quote: {quoted}.")
    blocks += [
        f"This quote is valid until {_long(figures.valid_until)}.",
        words["closing"],
        company,
    ]
    return "\n\n".join(blocks)


def _long(day: date) -> str:
    return f"{spoken_date(day)} {day.year}"
