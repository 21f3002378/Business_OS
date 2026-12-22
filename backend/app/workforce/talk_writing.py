"""The head writes down what the owner tells (sprint 11).

Simple English sentences are read by code. For the rest one call of the model copies the words
out of the sentence (never a calculated number or date); ``core.reading`` turns the words into
paise, quantities and days, and ``services.writing.look`` makes the card. Nothing is saved
here: the card has buttons, and only the owner's press saves.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.errors import ValidationFailedError
from app.core.writing import write_kind
from app.core.writing_local import changes_for, words_for
from app.services.company.companies import get_company
from app.services.talk import writing
from app.workforce.reading import build

MOST_THINGS = writing.MAX_PER_TAP

HELP = {
    "spent": "they paid or spent money (rent, wages, tea, a bill)",
    "came_in": "money came in: a customer paid, or they put money in",
    "bought": "they bought goods or materials from somebody",
    "sold": "they sold goods to somebody",
    "made": "they made products from their materials",
    "used": "they used up or lost goods (not a sale)",
    "counted": "they counted what is in stock now",
}

READ = """\
The owner of this business told you what happened. Copy out what they said, so that it can be
written in the records. You only copy words. Never work out a number or a date, never add a
thing they did not say, never guess a name.

things: one for each thing that happened, at most five. Each has:
- kind: one of
{kinds}
- amount: the amount exactly as they wrote it, for example "₹2,000", "2k", "दो हज़ार", or "" when
  they gave none. For goods it is the amount of the whole thing, when they gave only one.
- what: what it was for, in their words ("rent", "tea"), or "".
- party: who was paid, who paid, who sold or who bought, as they wrote the name, or "".
- day: the day as they said it ("yesterday", "kal", "Monday", "12 December"), or "".
- paid: "yes" if they said it was paid, "no" if they said it is not paid yet (on credit, udhaar),
  "not_said" otherwise.
- items: the goods, for kinds that have goods; else an empty list. Each has name, quantity
  ("7", "2 kg", "500 g", "half kilo", as written), sum (the price of all of them together as
  written, or ""), each (the price of one as written, or "").

When the owner asks a question or tells you nothing to write down, give no things."""


def schema(kinds: list[str]) -> dict[str, Any]:
    text = {"type": "string"}
    item = {
        "type": "object",
        "properties": {"name": text, "quantity": text, "sum": text, "each": text},
        "required": ["name", "quantity", "sum", "each"],
    }
    thing = {
        "type": "object",
        "properties": {
            "kind": {"type": "string", "enum": kinds},
            "amount": text,
            "what": text,
            "party": text,
            "day": text,
            "paid": {"type": "string", "enum": ["yes", "no", "not_said"]},
            "items": {"type": "array", "items": item},
        },
        "required": ["kind", "amount", "what", "party", "day", "paid", "items"],
    }
    return {
        "type": "object",
        "properties": {"things": {"type": "array", "items": thing}},
        "required": ["things"],
    }


def instructions(company_id: uuid.UUID) -> tuple[str, list[str]]:
    kinds = writing.kinds_for(company_id)
    lines = "\n".join(f'  - "{kind.key}": {HELP.get(kind.key, kind.label)}' for kind in kinds)
    return READ.format(kinds=lines), [kind.key for kind in kinds]


def card_of(
    company_id: uuid.UUID,
    things: list[dict[str, Any]],
    today,
    sentence: str,
    language: str = "en",
) -> tuple[dict[str, Any] | None, int]:
    """The card for the things that were read (None when nothing could be made of them), and
    how many things were left out because this company does not keep that."""
    cards = []
    left_out = 0
    company = get_company(company_id)
    for kind_key, data in build(things[:MOST_THINGS], today):
        kind = write_kind(kind_key)
        try:
            _, found = writing.look(company_id, writing.Thing(kind_key, data))
        except ValidationFailedError:  # a kind this company does not have
            left_out += 1
            continue
        cards.append(
            {
                "kind": kind_key,
                "label": kind.label if kind else kind_key,
                "sentence": found.sentence,
                # The same sentence in the language of the question, and what changes (S20-03)
                "words": words_for(company, found, language),
                "changes": changes_for(company, found),
                "notes": found.notes,
                "questions": [
                    {
                        "key": q.key,
                        "text": q.text,
                        "options": [{"value": v, "label": t} for v, t in q.options],
                    }
                    for q in found.questions
                ],
                "problems": found.problems,
                "ready": found.ready,
                "data": found.data,
            }
        )
    if not cards:
        return None, left_out
    return {
        "group_id": str(uuid.uuid4()),
        "words": sentence,
        "things": cards,
        "ready": all(card["ready"] for card in cards),
    }, left_out
