"""``check-post``: how well the real model does the work of a post or of an ability (S30-10).

It reads an exam (``evals/abilities/NAME.json`` or ``evals/posts/ROLE.json``), runs each case
with its ``given`` (no records are needed, nothing reaches the owner), grades each answer by
code, and prints "N of M right" for each kind of work. The bar is 19 of 20 and no dangerous
mistake. ``--save`` keeps the newest result in ``evals/scores.json``, which the catalog card
shows ("Tested: 19 of 20 right").
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

import click
from flask.cli import with_appcontext

from app.cli.ai import in_ascii
from app.cli.trial import ask_once, checks_company, only_model
from app.config import BACKEND_DIR
from app.engine.abilities import Ability, ability_of, settings_of
from app.engine.abilities.scores import needed, save_score
from app.engine.catalog.employee_spec import TaskType

EVALS = BACKEND_DIR / "evals"


def exam_files() -> list[Path]:
    """Every exam of an ability or of a post."""
    found = [*(EVALS / "abilities").glob("*.json"), *(EVALS / "posts").glob("*.json")]
    # "<role>.wrong.json" holds cases that are not finished: they are no exam yet
    return sorted(each for each in found if not each.name.endswith(".wrong.json"))


def load_exam(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def exam_of_ability(name: str) -> Path:
    return EVALS / "abilities" / f"{name}.json"


def settings_for(ability: Ability, case: dict[str, Any]) -> Any:
    return settings_of(
        ability, TaskType(key=case["work"], title="x", tier="fast", settings=case.get("settings"))
    )


@click.command("check-post")
@click.argument("role", required=False)
@click.option("--ability", "ability_name", help="The exam of one ability, like fill_form.")
@click.option("--model", default=None, help="A model of the settings file. Default: the first.")
@click.option("--runs", default=1, show_default=True, type=click.IntRange(1, 3))
@click.option("--save", is_flag=True, help="Keep the result in evals/scores.json.")
@click.option("--only", multiple=True, help="Only this case. Can be repeated.")
@click.option(
    "--save-also",
    "save_also",
    default=None,
    help="With --save: keep the same score for a second role with the same cases (S45-09).",
)
@with_appcontext
def check_post_command(
    role: str | None,
    ability_name: str | None,
    model: str | None,
    runs: int,
    save: bool,
    only: tuple[str, ...],
    save_also: str | None,
) -> None:
    """Run the exam of a post or an ability with the real AI service. One call each."""
    if bool(role) == bool(ability_name):
        raise click.UsageError("Give a ROLE or --ability NAME.")
    path = exam_of_ability(ability_name) if ability_name else EVALS / "posts" / f"{role}.json"
    if not path.exists():
        raise click.ClickException(f"There is no exam {path.relative_to(BACKEND_DIR)}.")
    exam = load_exam(path)
    cases = [each for each in exam["cases"] if not only or each["id"] in only]
    if not cases:
        raise click.ClickException("No case like that.")
    if save_also:
        _check_twin(exam, role, save, save_also)

    tried: dict[str, int] = defaultdict(int)
    right: dict[str, int] = defaultdict(int)
    hurt: dict[str, int] = defaultdict(int)
    calls = cost = 0
    stopped_early = False
    with only_model(model) as name, checks_company() as (company, head):
        click.echo(f"{name}\n")
        for _ in range(runs):
            for case in cases:
                ability = ability_of(case["work"])
                if ability is None:
                    raise click.ClickException(f"{case['id']}: no ability for {case['work']}.")
                settings = settings_for(ability, case)
                given = case["given"]
                asked = ask_once(
                    company,
                    head,
                    lambda context, a=ability, s=settings, g=given: a.run(context, s, g),
                    title="Check of a post",
                    input={"case": case["id"]},
                )
                calls += asked.calls
                cost += asked.cost_micros
                tried[case["work"]] += 1
                if asked.stopped:
                    click.echo(f"{case['id']} NO ANSWER  {in_ascii(asked.stopped)}")
                    stopped_early = True
                    break
                mark = ability.grade(case, asked.found)
                right[case["work"]] += mark.right
                hurt[case["work"]] += bool(mark.dangerous)
                label = "RIGHT" if mark.right else f"WRONG: {in_ascii(mark.why)}"
                click.echo(f"{case['id']} {label}")
                for each in mark.dangerous:
                    click.echo(f"      DANGEROUS: {in_ascii(each)}")
            if stopped_early:
                break

    click.echo("")
    failed = stopped_early
    for work, count in tried.items():
        # 19 of 20, and with fewer cases all of them
        click.echo(f"{work}: {right[work]} of {count} right, {hurt[work]} dangerous")
        failed |= right[work] < needed(count) or hurt[work] > 0
        if save and not only and not stopped_early:
            save_score(
                "abilities" if ability_name else "posts",
                ability_name or role or "",
                work,
                {
                    "right": right[work],
                    "tried": count,
                    "dangerous": hurt[work],
                    "model": name,
                    "on": date.today().isoformat(),
                },
            )
            if save_also:
                save_score(
                    "posts",
                    save_also,
                    work,
                    {
                        "right": right[work],
                        "tried": count,
                        "dangerous": hurt[work],
                        "model": name,
                        "on": date.today().isoformat(),
                    },
                )
    click.echo(f"\n{calls} calls, ${cost / 1_000_000:.4f} at paid prices. Nothing was kept.")
    if failed:
        raise click.ClickException("Below the bar: 19 of 20 right and no dangerous mistake.")


def _check_twin(exam: dict[str, Any], role: str | None, save: bool, twin: str) -> None:
    """``--save-also`` only for a post's exam, with ``--save``, and only for a second role whose
    exam holds the same case ids and works (the CEO's two job files, D280). Checked before any
    call is made."""
    if not role or not save:
        raise click.UsageError("--save-also needs a ROLE and --save.")
    path = EVALS / "posts" / f"{twin}.json"
    if twin == role or not path.exists():
        raise click.ClickException(f"There is no other exam {path.relative_to(BACKEND_DIR)}.")
    other = load_exam(path)

    def shape(found: dict[str, Any]) -> list[tuple[str, str]]:
        return [(each["id"], each["work"]) for each in found["cases"]]

    if shape(other) != shape(exam):
        raise click.ClickException(
            f"The exam of {twin} does not hold the same cases as the exam of {role}."
        )


@click.command("export-wrong")
@click.argument("role")
@with_appcontext
def export_wrong_command(role: str) -> None:
    """Write what owners of SAMPLE companies marked as wrong as exam cases to finish by hand.
    Rows of real companies stay in the database: the repository is public."""
    from sqlalchemy import select

    from app.extensions import db
    from app.models.forms import WrongResult

    rows = db.session.scalars(
        select(WrongResult)
        .where(WrongResult.role == role, WrongResult.is_sample.is_(True))
        .order_by(WrongResult.seq)
    ).all()
    cases = [
        {
            "id": f"w{number:02d}",
            "kind": "was_wrong",
            "work": row.work,
            "given": row.given,
            "result_was": row.result,
            "owner_said": row.words,
        }
        for number, row in enumerate(rows, 1)
    ]
    path = EVALS / "posts" / f"{role}.wrong.json"
    path.write_text(json.dumps({"cases": cases}, indent=1, ensure_ascii=False), encoding="utf-8")
    skipped = db.session.scalar(
        select(db.func.count())
        .select_from(WrongResult)
        .where(WrongResult.role == role, WrongResult.is_sample.is_(False))
    )
    click.echo(
        f"{len(cases)} cases written to {path.name}; {skipped} of real companies not exported."
    )
