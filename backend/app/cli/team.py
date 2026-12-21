"""``check-team``: whether the real model chooses the right posts for a goal (sprint 25).

It compares the keys chosen for each goal of ``evals/team_cases.json`` with those that must
come and those that must not. Nobody is added.
"""

from __future__ import annotations

import json
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.core.task_kinds import TaskContext
from app.engine.agent import Brief, answer_from_facts
from app.services.company.building_blocks import building_blocks
from app.services.company.specs import get_role
from app.workforce import talk_team


def load_cases() -> list[dict[str, Any]]:
    return json.loads((BACKEND_DIR / "evals" / "team_cases.json").read_text("utf-8"))


def catalog_of(line: str) -> dict[str, str]:
    """The posts that a business of this line can add."""
    blocks = building_blocks()
    return {
        block.key: f"{block.title}: {block.does or get_role(block.jobs[-1].role).mission}"
        for block in blocks.members
        if block.applies({line}) and block.key != blocks.head.key
    }


def _choose(context: TaskContext, case: dict[str, Any]) -> set[str]:
    catalog = catalog_of(case["line"])
    answer = answer_from_facts(
        context,
        Brief(
            instructions=talk_team.READ,
            output_schema=talk_team.schema(list(catalog)),
            check=lambda answer: [],
            corrections=0,
        ),
        {"posts_that_can_be_added": catalog, "the_owner_wrote": case["goal"]},
    )
    return {key for key in (answer or {}).get("posts", []) if key in catalog}


@click.command("check-team")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--only", multiple=True, help="Only the goal with this key. Can be repeated.")
@with_appcontext
def check_team_command(model: str | None, only: tuple[str, ...]) -> None:
    """Ask the real AI service for a team for each test goal. About one call each."""
    cases = [each for each in load_cases() if not only or each["key"] in only]
    if not cases:
        raise click.ClickException("There is no goal with this key.")
    right = cost = 0
    with only_model(model) as name, checks_company() as (company, head):
        click.echo(f"{name}\n")
        for case in cases:
            asked = ask_once(
                company,
                head,
                lambda context, case=case: _choose(context, case),
                title="Check of a team for a goal",
                input={"goal": case["key"]},
            )
            cost += asked.cost_micros
            if asked.stopped:
                raise click.ClickException(f"{case['key']}: {in_ascii(asked.stopped)}")
            missing = sorted(set(case["must"]) - asked.found)
            wrong = sorted(set(case["must_not"]) & asked.found)
            good = not missing and not wrong
            right += good
            note = "" if good else f"  missing {missing}, must not {wrong}"
            click.echo(f"{'ok  ' if good else 'FAIL'} {case['key']}{note}")
    click.echo(f"\n{right} of {len(cases)} goals right, ${cost / 1_000_000:.4f} at paid prices.")
    if right < len(cases) * 0.85:
        raise click.ClickException("Not good enough.")
