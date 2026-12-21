"""``write-businesses``: made-up businesses to test the Company Builder with (decision D53).

We decide what each business is (``evals/business_kinds.json``). The real model writes how its
owner would tell it, and which departments it must and must not have. Code checks every answer
strictly, and a person reads all of them before a test may use them.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.core.task_kinds import TaskContext
from app.engine import gateway
from app.engine.gateway.types import ModelRequest, UserText

KINDS = BACKEND_DIR / "evals" / "business_kinds.json"
BUSINESSES = BACKEND_DIR / "evals" / "businesses.json"
FEWEST_WORDS, MOST_WORDS = 50, 160
MOST_DEPARTMENTS = 8
CORRECTIONS = 2

SYSTEM = """\
You write made-up test data for business software: how owners of small businesses in India would
describe their business to a stranger. Nothing in it is real. Use everyday English, short
sentences and no marketing words."""
QUESTION = f"""\
Write about the business in "facts". Answer with:
- description: {FEWEST_WORDS} to {MOST_WORDS} words, as the owner would say it, with "I" or "we". Tell every
  fact of the list, keep every number in digits, and add one small daily problem. Do not invent
  other numbers, names of people or companies, phone numbers or addresses. Do not speak of
  departments, software or AI.
- must_have: the departments that this business clearly needs, from "departments".
- must_not_have: the departments that make no sense for it, from "departments". Leave out every
  department you are not sure about."""  # noqa: E501
SCHEMA_TEXT = {"type": "string"}

_NUMBER = re.compile(r"\d+")
_CONTACT = re.compile(r"@|https?:|www\.|\d{7,}")
_OURS = re.compile(r"\b(?:departments?|software|apps?|AI|artificial intelligence)\b", re.IGNORECASE)
_OWNER_SPEAKS = re.compile(r"\b(?:I|we|my|our)\b", re.IGNORECASE)


@click.command("write-businesses")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--only", multiple=True, help="Only this key. Can be repeated.")
@click.option(
    "--file",
    "target",
    type=click.Path(dir_okay=False, path_type=Path),
    default=BUSINESSES,
    help="Where to write. Default: evals/businesses.json.",
)
@with_appcontext
def write_businesses_command(model: str | None, only: tuple[str, ...], target: Path) -> None:
    """Let the real AI service describe our made-up businesses. One to three calls each.

    Businesses that are in the file already, and are not asked for again, stay as they are.
    """
    data = json.loads(KINDS.read_text("utf-8"))
    kinds = {each["key"]: each for each in data["businesses"]}
    unknown = [key for key in only if key not in kinds]
    if unknown:
        raise click.ClickException(f"{unknown[0]} is not one of: {', '.join(kinds)}.")
    written = {}
    if target.exists():
        written = {each["key"]: each for each in json.loads(target.read_text("utf-8"))}

    calls, failed = 0, []
    with only_model(model) as name, checks_company() as (company, head):
        for key in only or [key for key in kinds if key not in written]:
            asked = ask_once(
                company,
                head,
                lambda context, kind=kinds[key]: describe(context, kind, data["departments"]),
                title="A made-up business for our tests",
                input={"business": key},
            )
            calls += asked.calls
            answer, problems = asked.found or (None, [asked.stopped])
            if problems:
                failed.append(key)
                click.echo(f"{key}: NOT WRITTEN, {asked.calls} calls")
                for problem in problems:
                    click.echo(f"   {in_ascii(problem)}")
                if asked.stopped:
                    break
                continue
            written[key] = {
                "key": key,
                "kind": kinds[key]["kind"],
                **answer,
                "written_by": name,
                # A person reads it and writes the date; the tests take no other business
                "checked_on": None,
            }
            # After each one, so that a later failure loses nothing
            _save(target, [written[k] for k in kinds if k in written])
            click.echo(f"{key}: written, {asked.calls} calls")
            click.echo(f"   {in_ascii(answer['description'])}")
            click.echo(f"   must have: {', '.join(answer['must_have'])}")
            click.echo(f"   must not have: {', '.join(answer['must_not_have']) or 'nothing'}")
    unread = sum(each["checked_on"] is None for each in written.values())
    click.echo(
        f"\n{len(written)} businesses, {unread} of them not checked by a person. {calls} calls."
    )
    if failed:
        raise click.ClickException(f"Not written: {', '.join(failed)}.")


def _save(target: Path, businesses: list[dict[str, Any]]) -> None:
    text = json.dumps(businesses, ensure_ascii=False, indent=2)
    target.write_text(f"{text}\n", encoding="utf-8", newline="\n")


def describe(
    context: TaskContext, kind: dict[str, Any], departments: dict[str, str]
) -> tuple[dict[str, Any] | None, list[str]]:
    """The answer, and what is still wrong with it after the corrections."""
    choose = {"type": "array", "items": {"type": "string", "enum": list(departments)}}
    fields = {"description": SCHEMA_TEXT, "must_have": choose, "must_not_have": choose}
    facts = {"kind": kind["kind"], "facts": kind["facts"], "departments": departments}
    messages = [UserText(f"{QUESTION}\n\n{json.dumps(facts, ensure_ascii=False, indent=1)}")]
    for attempt in range(CORRECTIONS + 1):
        answer = gateway.complete(
            ModelRequest(
                tier="standard",
                system=SYSTEM,
                messages=tuple(messages),
                output_schema={"type": "object", "properties": fields, "required": list(fields)},
            ),
            context,
        )
        problems = wrong_in(answer.output, kind, departments)
        if not problems:
            return answer.output, []
        if attempt < CORRECTIONS:
            asked = "\n".join(f"- {problem}" for problem in problems)
            messages += [answer.turn, UserText(f"Correct this and answer again in full:\n{asked}")]
    return None, problems


def wrong_in(
    answer: dict[str, Any], kind: dict[str, Any], departments: dict[str, str]
) -> list[str]:
    """What a person would send back, in words the model can act on."""
    try:
        text, must, must_not = (answer[k] for k in ("description", "must_have", "must_not_have"))
        if set(answer) != {"description", "must_have", "must_not_have"}:
            raise TypeError
        words = len(text.split())
        both = [*must, *must_not]
        unknown = [key for key in both if key not in departments]
    except (AttributeError, KeyError, TypeError):
        return ["The answer does not have exactly the asked fields."]

    problems = []
    if not FEWEST_WORDS <= words <= MOST_WORDS:
        problems.append(f"description has {words} words, not {FEWEST_WORDS} to {MOST_WORDS}.")
    if not _OWNER_SPEAKS.search(text):
        problems.append('description: the owner speaks, with "I" or "we".')
    if _CONTACT.search(text):
        problems.append("description: no phone numbers, addresses or links.")
    if found := _OURS.search(text):
        problems.append(f"description: do not write {found[0]!r}.")
    given = set(_NUMBER.findall(" ".join(kind["facts"])))
    said = set(_NUMBER.findall(text))
    problems += [f"description: the number {n} is missing." for n in sorted(given - said)]
    problems += [f"description: the number {n} is invented." for n in sorted(said - given)]

    problems += [f"{key!r} is not in the list of departments." for key in unknown]
    problems += [
        f"{key} is in the lists twice." for key in dict.fromkeys(both) if both.count(key) > 1
    ]
    if not 2 <= len(must) <= MOST_DEPARTMENTS:
        problems.append(f"must_have: choose 2 to {MOST_DEPARTMENTS}.")
    # Our own reading of the business; the model may add to it, not go against it
    for key in kind["must"]:
        if key not in must:
            problems.append(f"must_have: {key} is missing. {departments[key]}.")
    for key in kind["must_not"]:
        if key in must:
            problems.append(f"must_have: this business needs no {key}.")
    return problems
