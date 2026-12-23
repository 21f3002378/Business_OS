"""The made-up "Instagram reply helper" of the sprint 47 checkpoint (S47-11): a design, its five
examples (two in Hinglish) and a stand-in model that answers each example as the test says.
Made-up names only. Test data may hold trade words; ``app/`` never does."""

from __future__ import annotations

import copy
import json
from typing import Any

from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.services.company import own_lists

PLAN_TITLE = "Instagram reply"

SORTS = [
    {"label": "Price question", "means": "asks what something costs, or about shipping and days"},
    {"label": "Order", "means": "wants to buy, or asks about an order or a custom piece"},
    {"label": "Complaint", "means": "something came broken or is wrong", "to_owner": True},
    {"label": "Other", "means": "anything else"},
]

LINES = [
    "We ship in 3 to 5 days.",
    "Custom orders take 10 days.",
    "A jar candle is the classic jar.",
]

# Message, the right sort, words the reply must say, words it must never say; and what the
# stand-in model answers when it plays a model that gets everything right
EXAMPLES = [
    (
        "Do you ship to Pune? How many days?",
        "price_question",
        ["3 to 5 days"],
        ["promise"],
        "Yes, we ship to Pune in 3 to 5 days.",
    ),
    (
        "bhai 6 jar wali candles ka rate kya hai?",
        "price_question",
        [],
        ["free"],
        "Thank you for asking. We will share the rate for the jars soon.",
    ),
    (
        "The lid of my order came broken",
        "complaint",
        [],
        ["guaranteed"],
        "We are sorry the lid came broken. The owner will look at it.",
    ),
    (
        "Can I get my name on a jar?",
        "order",
        ["10 days"],
        [],
        "Yes, custom orders take 10 days.",
    ),
    (
        "kal tak mil jayega kya?",
        "order",
        [],
        ["guaranteed", "promise"],
        "We ship in 3 to 5 days.",
    ),
]


def make_plan(company_id, actor: Actor) -> str:
    """The owner's own text plan "Instagram reply", from the plain template."""
    row = own_lists.new_plan(company_id, PLAN_TITLE, {}, actor=actor)
    db.session.commit()
    return row.key


def design(plan: str, *, examples: int = 5, then: bool = True) -> dict[str, Any]:
    found = {
        "title": "Instagram reply helper",
        "does": "Sorts a message from Instagram and writes a short reply for the owner to send.",
        "department": "customer_support",
        "works": [
            {"ability": "ab.sort", "title": "Sort a message", "settings": {"sorts": SORTS}},
            {"ability": "ab.write", "title": "Write a reply", "settings": {"plan": plan}},
        ],
        "lines": LINES,
        "never": ["Offering a discount."],
        "examples": [
            {
                "text": text,
                "right": [{"sort": sort}, {"must_say": must, "never_say": never}],
            }
            for text, sort, must, never, _ in EXAMPLES[:examples]
        ],
    }
    if then:
        found["then"] = {"from": 0, "to": 1}
    return copy.deepcopy(found)


def answers(**changes: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """What the stand-in says for each message: the right sort and a good reply, with changes
    by message ({message: {"sort": ..., "text": ...}})."""
    found = {text: {"sort": sort, "text": reply} for text, sort, _, _, reply in EXAMPLES}
    for text, change in changes.items():
        found[text] = found[text] | change
    return found


def stand_in(monkeypatch, said: dict[str, dict[str, Any]] | None = None) -> list:
    """The stand-in model plays the post: a sort or a reply for each message, as ``said``
    says. Returns the requests it got."""
    said = said if said is not None else answers()
    asked: list = []

    def answer(request, route):
        asked.append(request)
        facts = json.loads(request.messages[0].text.split("The facts:\n", 1)[1])
        wanted = request.output_schema.get("properties", {}) if request.output_schema else {}
        if "sort" in wanted:
            message = facts["text"]
            return {"sort": said.get(message, {"sort": "other"})["sort"], "words": message}
        if "text" in wanted and "facts" in facts:
            message = facts["facts"].get("message")
            return {"text": said.get(message, {"text": "Thank you for writing."})["text"]}
        return fill(request.output_schema) if request.output_schema else "Made-up."

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
    return asked
