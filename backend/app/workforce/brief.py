"""The morning brief (decision D51): code collects what happened, the CEO says what matters.

It costs one model call. There is always a brief: when the model is busy, over the limit or
wrong, the software writes a plain one.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from app.core.fact_check import FactBook, proper_names, spoken_date
from app.core.task_kinds import TaskContext, TaskKind, TaskStopped
from app.engine.agent import Brief, answer_from_facts
from app.engine.steps import record
from app.extensions import db
from app.services.company import first_steps
from app.services.company.companies import get_company
from app.services.records.contacts import without_people
from app.services.talk.briefs import (
    MORNING_BRIEF,
    MOST_LINES,
    Line,
    Morning,
    look_at_morning,
    todays_brief,
)

logger = logging.getLogger(__name__)

INSTRUCTIONS = """\
Write the owner's morning brief. The owner reads it in half a minute, before the day starts.

- headline: one sentence with the most important thing of this morning. What waits for the owner
  comes before everything else.
- What was done without asking the owner must be told: the owner hears of it here first.
- advice: two or three short sentences: what the team did, what the numbers say, and what the
  owner should do first.

Say only what is in the facts. If nothing waits and nothing happened, say that it is quiet. Do not
greet, and do not praise."""
MAX_LENGTHS = {"headline": 250, "advice": 600}
SCHEMA = {
    "type": "object",
    "properties": {"headline": {"type": "string"}, "advice": {"type": "string"}},
    "required": ["headline", "advice"],
}


def run_morning_brief(context: TaskContext) -> dict[str, Any]:
    company = get_company(context.company_id)
    already = todays_brief(company)
    if already and "event" in context.input:
        # The app was off for a while, so two schedules came on one day
        return already.result
    with record(context, "code", "look_at_morning") as step:
        morning = look_at_morning(company)
        tables = _tables(morning)
        step.output = tables
    return tables | (_ask_model(context, morning) or plain_words(morning))


def _ask_model(context: TaskContext, morning: Morning) -> dict[str, Any] | None:
    facts = describe_morning(context.company_id, morning)
    try:
        answer = answer_from_facts(
            context,
            Brief(
                instructions=INSTRUCTIONS,
                output_schema=SCHEMA,
                check=lambda answer: find_mistakes(morning, facts, answer),
                corrections=0,
            ),
            facts,
        )
    except TaskStopped as stop:
        logger.info("task %s: a plain brief, because: %s", context.task_id, stop.reason)
        db.session.rollback()
        return None
    if answer is None:
        return None
    return {key: answer[key].strip() for key in SCHEMA["required"]} | {"words_by": "model"}


def _tables(morning: Morning) -> dict[str, Any]:
    def lines(which: list[Line]) -> dict[str, Any]:
        first = [asdict(line) | {"task_id": str(line.task_id)} for line in which[:MOST_LINES]]
        return {"total": len(which), "first": first}

    return {
        "day": morning.day.isoformat(),
        "waiting": lines(morning.waiting),
        "done": lines(morning.done),
        "told": lines(morning.told),
        "numbers": [
            {"label": number.label, "value": morning.value(number), "note": number.note}
            for number in morning.numbers
        ],
    }


def describe_morning(company_id: uuid.UUID, morning: Morning) -> dict[str, Any]:
    def lines(which: list[Line]) -> dict[str, Any]:
        texts = [f"{line.who}: {line.text}" for line in which[:MOST_LINES]]
        # Colleagues' sentences can name customers and suppliers (decision D27)
        return {"how_many": len(which), "first": [without_people(company_id, t) for t in texts]}

    stops = without_people(company_id, first_steps.what_stops(company_id))
    return {
        "today": f"{morning.day:%A}, {spoken_date(morning.day)}",
        # The owner's own words from the start, so that the brief helps with what stops them
        **({"what_stops_the_owner": stops} if stops else {}),
        "waits_for_the_owner": lines(morning.waiting),
        "finished_since_yesterday": lines(morning.done),
        "done_without_asking_the_owner": lines(morning.told),
        "numbers": {
            number.label: ". ".join(filter(None, (morning.value(number), number.note)))
            for number in morning.numbers
        },
    }


def find_mistakes(morning: Morning, facts: dict[str, Any], answer: dict[str, Any]) -> list[str]:
    """Every number and name must stand in the facts; an amount of money among the key numbers
    only next to the words that say what it is."""
    try:
        texts = {key: answer[key].strip() for key in SCHEMA["required"]}
    except (KeyError, TypeError, AttributeError):
        return ["The answer does not have the asked fields."]
    said = [
        *facts["waits_for_the_owner"]["first"],
        *facts["finished_since_yesterday"]["first"],
        *facts["done_without_asking_the_owner"]["first"],
        facts.get("what_stops_the_owner", ""),
    ]
    book = FactBook()
    book.general.dates.add(morning.day)
    book.counts |= {Decimal(len(each)) for each in (morning.waiting, morning.done, morning.told)}
    for text in said:
        book.learn(text, year=morning.day.year)
    for number in morning.numbers:
        book.learn(number.note or "", year=morning.day.year, money_next_to=_words(number.note))
        if number.unit == "money":
            book.label(number.value, *_words(number.label))
        elif number.unit == "days":
            book.general.days.add(Decimal(number.value))
        else:
            book.counts.add(Decimal(number.value))

    problems = [f"{key}: it is empty." for key, text in texts.items() if not text]
    known = " ".join([*said, *facts["numbers"], *facts["numbers"].values(), facts["today"]])
    for key, text in texts.items():
        problems += book.check(key, text, longest=MAX_LENGTHS[key])
        problems += [
            f"{key}: {name!r} is not in the facts."
            for name in proper_names(text)
            if not _is_known(name, known)
        ]
    return problems


def _is_known(name: str, known: str) -> bool:
    """The first word may only be the start of a sentence: "Ask Priya"."""
    _, rest = name.split(" ", 1)
    return any(re.search(rf"\b{re.escape(n)}\b", known, re.IGNORECASE) for n in (name, rest))


def _words(text: str | None) -> tuple[str, ...]:
    """The words of a label that say what its amount is."""
    return tuple(word for word in re.findall(r"[a-z]+", (text or "").casefold()) if len(word) > 3)


def plain_words(morning: Morning) -> dict[str, Any]:
    waiting, done = len(morning.waiting), len(morning.done)
    if not waiting:
        headline = "Nothing waits for you this morning."
    elif waiting == 1:
        headline = f"One thing waits for you: {_sentence(morning.waiting[0])}"
    else:
        headline = f"{waiting} things wait for you. The newest: {_sentence(morning.waiting[0])}"
    if done:
        tasks = "one task" if done == 1 else f"{done} tasks"
        advice = [f"Since yesterday your team finished {tasks}."]
    else:
        advice = [] if morning.told else ["Your team finished nothing since yesterday."]
    if morning.told:
        advice.append(f"Done without asking you: {_sentence(morning.told[0])}")
        if len(morning.told) > 1:
            advice.append(f"There are {len(morning.told) - 1} more like this on your home screen.")
    advice += [f"{number.label}: {morning.value(number)}." for number in morning.numbers]
    return {"headline": headline, "advice": " ".join(advice), "words_by": "code"}


def _sentence(line: Line) -> str:
    text = line.text.strip()
    return text if text[-1:] in ".!?" else f"{text}."


MORNING_BRIEF_KIND = TaskKind(
    MORNING_BRIEF,
    run_morning_brief,
    step_labels={"look_at_morning": "Collected what waits for you and what the team did"},
    owner_only=True,
)
