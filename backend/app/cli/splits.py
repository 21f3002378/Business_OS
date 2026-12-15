"""``check-splits``: how well the real model splits a job into pieces (S18-05).

Ten cases in ``evals/job_splits.json``: a quote and the owner's words, what must come out and
what must not. Nothing is saved, nobody gets work.
"""

from __future__ import annotations

import json
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.packs.client_work.splitting import propose_pieces

CASES = BACKEND_DIR / "evals" / "job_splits.json"


def load_cases() -> list[dict[str, Any]]:
    return json.loads(CASES.read_text("utf-8"))["cases"]


def mistakes_of(case: dict[str, Any], titles: list[str]) -> list[str]:
    """What is wrong with the pieces that were kept, in words."""
    text = " | ".join(titles).casefold()
    found = [] if titles else ["no piece came out"]
    found += [f"missing: {word}" for word in case["must"] if word.casefold() not in text]
    found += [f"must not be there: {word}" for word in case["must_not"] if word.casefold() in text]
    return found


@click.command("check-splits")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--least", default=9, show_default=True, type=click.IntRange(0))
@with_appcontext
def check_splits_command(model: str | None, least: int) -> None:
    """Split the test jobs with the real AI service and compare. One call each."""
    cases = load_cases()
    right = answered = 0
    with only_model(model) as name, checks_company() as (company, head):
        click.echo(f"{name}\n")
        for number, case in enumerate(cases, 1):
            asked = ask_once(
                company,
                head,
                lambda context, case=case: propose_pieces(context, case["quote"], case["words"]),
                title="Check of a job split",
                input={"case": number},
            )
            if asked.stopped:
                click.echo(f"{number:>2}. NO ANSWER  {in_ascii(asked.stopped)}")
                break
            answered += 1
            titles = [each.title for each in asked.found or []]
            mistakes = mistakes_of(case, titles)
            right += not mistakes
            said = in_ascii(", ".join(titles))[:90]
            click.echo(f"{number:>2}. {'WRONG' if mistakes else 'right'}  {said}")
            for line in mistakes:
                click.echo(f"      {in_ascii(line)}")
    click.echo(f"\n{right} of {answered} job splits are right. Nothing was saved.")
    if answered < len(cases):
        raise click.ClickException(f"{len(cases) - answered} cases got no answer.")
    if right < least:
        raise click.ClickException("Not enough job splits are right.")
