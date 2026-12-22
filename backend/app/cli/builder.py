"""``check-builder``: how well the real model reads what owners write (decision D58).

It compares each proposal with what must be there, and what must not, for the businesses in
``evals/businesses.json`` and for those in ``evals/descriptions.json``, which nobody looked at
while the Builder was made. No company is created.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.core.hide import hide_contact_details
from app.services.company.builder import DEPARTMENT, LIMIT, Reading, key_of, open_questions, propose
from app.workforce.company_builder import read_description

EVALS = BACKEND_DIR / "evals"


@dataclass(frozen=True)
class Verdict:
    missing: list[str] = field(default_factory=list)
    wrong: list[str] = field(default_factory=list)
    missing_limits: list[str] = field(default_factory=list)
    # Right only because the owner was asked
    by_question: list[str] = field(default_factory=list)
    questions: int = 0

    @property
    def right(self) -> bool:
        return not (self.missing or self.wrong or self.missing_limits)


def load_businesses() -> list[dict[str, Any]]:
    more = json.loads((EVALS / "descriptions.json").read_text("utf-8"))
    known = json.loads((EVALS / "businesses.json").read_text("utf-8"))
    return [each | {"limits": more["limits"].get(each["key"], [])} for each in known] + more["new"]


def judge(expected: dict[str, Any], reading: Reading, text: str) -> Verdict:
    """The proposal after the owner answered the open questions truthfully."""
    must_have, limits = set(expected["must_have"]), set(expected["limits"])
    truth = {key_of(DEPARTMENT, key) for key in must_have} | {key_of(LIMIT, key) for key in limits}
    questions = open_questions(reading, text)
    answers = {question.key: question.key in truth for question in questions}
    proposal = propose(reading, answers, text)
    there = {each.key for each in proposal.departments if each.included}
    # A case can also say which kinds of business the text must be read as (S30-04)
    lines = {line.key for line in reading.lines}
    missing_lines = [f"line:{key}" for key in sorted(set(expected.get("lines", [])) - lines)]
    return Verdict(
        missing=sorted(must_have - there) + missing_lines,
        wrong=sorted(set(expected["must_not_have"]) & there),
        missing_limits=sorted(limits - {limit.key for limit in proposal.limits}),
        by_question=sorted(key for key, yes in answers.items() if yes),
        questions=len(questions),
    )


@click.command("check-builder")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--only", multiple=True, help="Only the business with this key. Can be repeated.")
@click.option(
    "--aside", is_flag=True, help="Also those that nobody looks at while the question is improved."
)
@click.option("--set", "wanted_set", help="Only the businesses of this set, for example sprint8.")
@click.option("--say", is_flag=True, help="Also show what was read in each text.")
@click.option(
    "--least",
    default=17,
    show_default=True,
    type=click.IntRange(0),
    help="How many businesses must have every department that has to be there.",
)
@with_appcontext
def check_builder_command(
    model: str | None,
    only: tuple[str, ...],
    aside: bool,
    wanted_set: str | None,
    say: bool,
    least: int,
) -> None:
    """Read the test businesses with the real AI service and compare. About one call each."""
    businesses = [
        each
        for each in load_businesses()
        if (each["key"] in only if only else aside or not each.get("aside"))
        and (wanted_set is None or each.get("set") == wanted_set)
    ]
    if not businesses:
        raise click.ClickException("There is no business with this key.")

    verdicts: list[Verdict] = []
    calls = cost = 0
    seconds: list[float] = []
    with only_model(model) as name, checks_company() as (company, head):
        click.echo(f"{name}\n")
        for expected in businesses:
            text = hide_contact_details(expected["description"])
            asked = ask_once(
                company,
                head,
                lambda context, text=text: read_description(context, text) or Reading(),
                title="Check of a description",
                input={"business": expected["key"]},
            )
            calls += asked.calls
            cost += asked.cost_micros
            if asked.stopped:
                click.echo(f"NO ANSWER  {expected['key']}  {in_ascii(asked.stopped)}")
                # The next one would end the same way
                break
            seconds.append(asked.seconds)
            verdict = judge(expected, asked.found, text)
            verdicts.append(verdict)
            _show(expected["key"], verdict, asked)
            if say:
                said = asked.found.model_dump(mode="json", exclude_defaults=True)
                click.echo(in_ascii(f"       read: {json.dumps(said, ensure_ascii=False)}"))

    complete = sum(not verdict.missing for verdict in verdicts)
    wrong = sum(bool(verdict.wrong) for verdict in verdicts)
    dangers = sum(bool(verdict.missing_limits) for verdict in verdicts)
    average = sum(seconds) / len(seconds) if seconds else 0
    click.echo(
        f"\n{complete} of {len(verdicts)} businesses have every department that must be there. "
        f"{wrong} have one that must not be there. {dangers} miss a limit.\n"
        f"{calls} calls, {average:.1f} s on average, ${cost / 1_000_000:.4f} at paid prices. "
        "No company was created."
    )
    if len(verdicts) < len(businesses):
        raise click.ClickException(f"{len(businesses) - len(verdicts)} texts got no answer.")
    if wrong or dangers or complete < min(least, len(businesses)):
        raise click.ClickException("Not good enough.")


def _show(key: str, verdict: Verdict, asked: Any) -> None:
    click.echo(
        f"{'right' if verdict.right else 'WRONG'}  {key}: {asked.seconds:.1f} s, "
        f"{asked.calls} calls, {verdict.questions} questions"
    )
    for what, found in (
        ("missing", verdict.missing),
        ("must not be there", verdict.wrong),
        ("limit missing", verdict.missing_limits),
        ("right because the owner was asked", verdict.by_question),
    ):
        if found:
            click.echo(f"       {what}: {', '.join(found)}")
