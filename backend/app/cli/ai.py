"""``check-models`` and ``check-inventory-report``: the real AI service, checked by hand.

Tests and CI never run these. They use the key from ``.env``, and made-up data only.
"""

from __future__ import annotations

import time
import uuid

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.core.scope import scoped
from app.engine.execution import execute_task
from app.engine.gateway.adapters import get_adapter
from app.engine.gateway.routes import routes_for
from app.engine.gateway.types import ModelError, ModelRequest, UserText
from app.extensions import db
from app.models.company import Company
from app.models.org import Member
from app.models.work import Run, RunStep, Task
from app.packs.inventory.position import stock_position
from app.packs.inventory.report import STOCK_REPORT, find_mistakes
from app.services.work.tasks import create_task

TIERS = ("fast", "standard", "reasoning")
QUESTION = ModelRequest(
    tier="standard",
    system="You help in a made-up toy shop.",
    messages=(UserText("There are 12 red blocks and 5 blue blocks. How many blocks are red?"),),
    output_schema={
        "type": "object",
        "properties": {"red_blocks": {"type": "integer"}},
        "required": ["red_blocks"],
    },
)
FINISHED = ("done", "needs_help", "failed", "retry_scheduled")


@click.command("check-models")
@with_appcontext
def check_models_command() -> None:
    """Ask every model in the routes file one tiny made-up question."""
    failed = 0
    for tier in TIERS:
        for number, route in enumerate(routes_for(tier), 1):
            started = time.monotonic()
            try:
                answer = get_adapter(route.provider.adapter).answer(
                    QUESTION, route, seconds=route.provider.call_seconds
                )
                right = answer.output == {"red_blocks": 12}
                result = "OK" if right else f"WRONG ANSWER {answer.output}"
            except ModelError as error:
                right = False
                result = f"{type(error).__name__}: {error.detail}"
            failed += not right
            name = f"{route.model} ({route.thinking or 'default'} thinking)"
            click.echo(
                f"{tier:<10} {number}. {name:<42} {time.monotonic() - started:5.1f} s  {result}"
            )
    if failed:
        raise click.ClickException(
            f"{failed} of the models did not answer. A busy model is normal on the free tier; "
            "each tier needs at least one that answers."
        )


@click.command("check-inventory-report")
@click.option("--runs", default=5, show_default=True, type=click.IntRange(1, 20))
@click.option(
    "--company",
    "company_id",
    type=click.UUID,
    default=None,
    help="Which sample company. Default: the newest one with an Inventory Manager.",
)
@with_appcontext
def check_inventory_report_command(runs: int, company_id: uuid.UUID | None) -> None:
    """Let the Inventory Manager write reports and compare each with the calculation."""
    company, member = _find_company(company_id)
    click.echo(f"{company.name} (id {company.id})\n")
    good, calls, cost = 0, 0, 0
    for number in range(1, runs + 1):
        run, steps, task = _one_report(company, member)
        models = [step for step in steps if step.kind == "model"]
        busy = sum(step.error is not None for step in models)
        right, about = judge_report(company, task)
        good += right
        calls += len(models)
        cost += run.cost_micros
        seconds = (run.finished_at - run.started_at).total_seconds()
        click.echo(
            f"{number}. {about}\n"
            f"   {seconds:.0f} s, {len(models)} calls ({busy} without an answer), "
            f"{run.tokens_in} tokens in, {run.tokens_out} out, "
            f"${run.cost_micros / 1_000_000:.4f}; answered by "
            f"{', '.join(dict.fromkeys(step.model for step in models if not step.error)) or 'none'}"
        )
        if task.status == "done":
            click.echo(f"   {in_ascii(task.result['headline'])}")
    click.echo(
        f"\n{good} of {runs} reports are right. "
        f"{calls} calls, ${cost / 1_000_000:.4f} at paid prices."
    )
    if good < runs:
        raise click.ClickException("Not every report is right and written by the model.")


def _find_company(company_id: uuid.UUID | None) -> tuple[Company, Member]:
    query = (
        select(Company, Member)
        .join(Member, Member.company_id == Company.id)
        .where(Member.role_key == "inventory_manager", Member.current_spec_id.is_not(None))
        .where(Company.is_sample, Company.archived_at.is_(None))
        .order_by(Company.created_at.desc())
    )
    if company_id:
        query = query.where(Company.id == company_id)
    row = db.session.execute(query.limit(1)).first()
    if row is None:
        raise click.ClickException(
            "No sample company has a working Inventory Manager. Create one first: "
            "flask --app wsgi load-scenario owner@example.com"
        )
    return row[0], row[1]


def _one_report(company: Company, member: Member) -> tuple[Run, list[RunStep], Task]:
    try:
        task, _ = create_task(
            company.id, type=STOCK_REPORT, title="Stock report", member=member, actor=Actor.system()
        )
    except AppError as error:
        raise click.ClickException(error.message) from error
    # A worker that is running may take it first; then wait for that one
    execute_task(task.id)
    until = time.monotonic() + current_app.config["TASK_MAX_SECONDS"]
    while True:
        db.session.rollback()
        task = db.session.get_one(Task, task.id, populate_existing=True)
        if task.status in FINISHED or time.monotonic() > until:
            break
        time.sleep(1)
    run = db.session.scalars(
        scoped(Run, company.id).where(Run.task_id == task.id).order_by(Run.attempt.desc())
    ).first()
    steps = db.session.scalars(
        scoped(RunStep, company.id).where(RunStep.run_id == run.id).order_by(RunStep.seq)
    )
    return run, list(steps), task


def judge_report(company: Company, task: Task) -> tuple[bool, str]:
    """Compare with a new calculation, not with the one the report was made from."""
    if task.status != "done":
        return False, f"NO REPORT ({task.status}): {task.status_reason}"
    result = task.result
    if result["words_by"] != "model":
        return False, "PLAIN WORDS: the model's answer was wrong twice"
    position = stock_position(company)
    answer = {
        "headline": result["headline"],
        "production": result["production"],
        "to_reorder": [{"item": row["name"], "why": row["why"]} for row in result["to_reorder"]],
    }
    mistakes = find_mistakes(position, answer)
    shown = {row["name"]: (row["days_left"], row["on_hand"]) for row in result["to_reorder"]}
    if set(shown) != {item.name for item in position.low} or any(
        shown[item.name][0] != item.days_left for item in position.low
    ):
        mistakes.append("the table differs from a new calculation")
    return not mistakes, "RIGHT" if not mistakes else f"WRONG: {' '.join(mistakes)}"


def in_ascii(text: str) -> str:
    """Some Windows consoles cannot print every character."""
    return text.encode("ascii", "replace").decode()
