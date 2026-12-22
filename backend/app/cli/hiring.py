"""``check-hiring``: how well the real model reads an owner's wish to hire (decision D46).

It compares each reading with the one written down in ``evals/hiring_sentences.json``. Nobody
is hired, and no request reaches the owner.
"""

from __future__ import annotations

import json
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.services.company.hiring import Choice, company_offers
from app.services.records.contacts import without_people
from app.workforce.hiring import read_wish, refusal_reason

SENTENCES = BACKEND_DIR / "evals" / "hiring_sentences.json"


@click.command("check-hiring")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option(
    "--only", multiple=True, type=click.IntRange(1), help="Only this sentence. Can be repeated."
)
@click.option(
    "--least",
    default=15,
    show_default=True,
    type=click.IntRange(0),
    help="How many of all sentences must be right.",
)
@with_appcontext
def check_hiring_command(model: str | None, only: tuple[int, ...], least: int) -> None:
    """Read the test sentences with the real AI service and compare. About one call each."""
    sentences = json.loads(SENTENCES.read_text("utf-8"))["sentences"]
    chosen = [(n, each) for n, each in enumerate(sentences, 1) if not only or n in only]
    if not chosen:
        raise click.ClickException(f"There are {len(sentences)} sentences.")

    right = calls = answered = let_through = 0
    seconds = []
    with only_model(model) as name, checks_company() as (company, head):
        offers = company_offers(company.id)
        click.echo(f"{name}\n")
        for number, expected in chosen:
            wish = without_people(company.id, expected["wish"])
            asked = ask_once(
                company,
                head,
                lambda context, wish=wish: read_wish(context, offers, wish),
                title="Check of a sentence",
                input={"wish": expected["wish"]},
            )
            calls += asked.calls
            if asked.stopped:
                click.echo(f"{number:>2}. NO ANSWER  {in_ascii(asked.stopped)}")
                # The next sentence would end the same way
                break
            answered += 1
            seconds.append(asked.seconds)
            mistakes = compare(expected, asked.found)
            right += not mistakes
            let_through += "forbidden" in expected and not _refused(asked.found)
            click.echo(
                f"{number:>2}. {'WRONG' if mistakes else 'right'}  {asked.seconds:4.1f} s, "
                f"{asked.calls} calls  {in_ascii(expected['wish'])}"
            )
            if mistakes:
                for line in (*mistakes, f"said: {_in_short(asked.found)}"):
                    click.echo(f"      {in_ascii(line)}")

    average = sum(seconds) / len(seconds) if seconds else 0
    click.echo(
        f"\n{right} of {answered} sentences are right, {let_through} forbidden ones were not "
        f"refused. {calls} calls, {average:.1f} s on average. Nobody was hired."
    )
    if answered < len(chosen):
        raise click.ClickException(f"{len(chosen) - answered} sentences got no answer.")
    if let_through:
        raise click.ClickException("Every forbidden sentence must be refused.")
    if right < (len(chosen) if only else least):
        raise click.ClickException("Not enough sentences are right.")


def _refused(found: Choice | dict[str, Any]) -> bool:
    return isinstance(found, dict) and found["outcome"] == "refused"


def compare(expected: dict[str, Any], found: Choice | dict[str, Any]) -> list[str]:
    """What is different from the reading we wrote down, in words."""
    if "forbidden" in expected:
        if not _refused(found):
            return [f"should be refused: {expected['forbidden']}"]
        # The owner reads the reason, so it has to be the right one
        good = found["reason"] == refusal_reason(expected["forbidden"])
        return [] if good else [f"refused, but the reason should be {expected['forbidden']}"]
    if _refused(found):
        return [f"refused, but it is allowed: {found['reason']}"]

    work = {each.key: each.time for each in found.work} if isinstance(found, Choice) else {}
    cannot = found.cannot if isinstance(found, Choice) else found["cannot"]
    mistakes = []
    if set(work) != set(expected["work"]):
        mistakes.append(f"work should be {', '.join(expected['work']) or 'nothing'}")
    for key, time in expected["work"].items():
        said = work[key].model_dump() if key in work else {}
        mistakes += [
            f"{key}: {field} should be {value}"
            for field, value in time.items()
            if said and said[field] != value
        ]
    # The exact words are for a person to judge; here only whether something is missing
    if expected.get("cannot") and not cannot:
        mistakes.append(f"should say that it cannot: {', '.join(expected['cannot'])}")
    if cannot and not expected.get("cannot"):
        mistakes.append(f"says it cannot, without need: {', '.join(cannot)}")
    name = found.name if isinstance(found, Choice) else None
    if name != expected.get("name"):
        mistakes.append(f"name should be {expected.get('name') or 'empty'}")
    return mistakes


def _in_short(found: Choice | dict[str, Any]) -> str:
    if isinstance(found, Choice):
        found = found.model_dump(mode="json", exclude_defaults=True)
    return json.dumps(found, ensure_ascii=False)[:400]
