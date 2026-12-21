"""``check-restock``: the whole restock with the real AI service, checked by hand.

It stops at the request to the owner and closes it, so it never orders anything.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import click
from flask.cli import with_appcontext
from sqlalchemy import select

from app.cli.ai import in_ascii, judge_report
from app.core.history import Actor
from app.core.money import format_money
from app.core.scope import scoped
from app.engine.catalog.workflow_doc import PlaybookDoc
from app.engine.delegation import dismiss
from app.engine.execution import execute_task
from app.engine.workflows import start_playbook
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.work import Playbook, Run, RunStep, Task
from app.packs.inventory import procurement, recommendation
from app.packs.inventory.restock import restock_plan
from app.services.records.finance import cash_after
from app.services.work.approvals import decide
from app.services.work.tasks import FINISHED, now_utc, wake_due_retries
from app.workforce import finance

TESTER = Actor(kind="user", id="check-restock")
# Nothing more happens to the restock without a person, or before a later time
STOPPED = ("waiting_approval", "done", "failed", "cancelled")


@dataclass
class _Cost:
    calls: int = 0
    busy: int = 0
    micros: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    models: set[str] = field(default_factory=set)


@click.command("check-restock")
@click.option("--runs", default=5, show_default=True, type=click.IntRange(1, 10))
@click.option("--company", "company_id", type=click.UUID, default=None, help="A sample company.")
@click.option("--change", default=None, help='Then ask for this change, e.g. "half the flour".')
@click.option(
    "--wait",
    default=10,
    show_default=True,
    type=click.IntRange(0, 60),
    help="Minutes to wait when the AI service is busy.",
)
@with_appcontext
def check_restock_command(
    runs: int, company_id: uuid.UUID | None, change: str | None, wait: int
) -> None:
    """Let the team prepare restocks and compare each with the calculation."""
    company, playbook = _find(company_id)
    cover_days = PlaybookDoc.model_validate(playbook.definition).settings["cover_days"]
    click.echo(f"{company.name} (id {company.id})\n")
    good, total = 0, _Cost()
    for number in range(1, runs + 1):
        started = time.monotonic()
        task, is_new = start_playbook(company.id, playbook.key, actor=TESTER)
        if not is_new:
            raise click.ClickException("A restock is open in this company. Answer it first.")
        task = _work(company, task, wait)
        seconds, cost = time.monotonic() - started, _cost(company, task, total)
        request = _waiting(company, task)
        problems = _judge(company, task, request, cover_days)
        good += not problems
        click.echo(
            f"{number}. {'RIGHT' if not problems else 'WRONG'}\n"
            f"   {seconds:.0f} s, {cost.calls} calls ({cost.busy} without an answer), "
            f"{cost.tokens_in} tokens in, {cost.tokens_out} out, "
            f"${cost.micros / 1_000_000:.4f}; answered by {', '.join(sorted(cost.models))}"
        )
        for problem in problems:
            click.echo(in_ascii(f"   - {problem}"))
        if request and change:
            request = _ask_for(company, task, request, change, wait)
            _cost(company, task, total, before=cost)
        if request:
            _show(company, request)
            decide(company.id, request.id, "reject", actor=TESTER, reason="Only a check.")
        _close(company, task)
    click.echo(
        f"\n{good} of {runs} restocks are right. "
        f"{total.calls} calls, ${total.micros / 1_000_000:.4f} at paid prices. Nothing was ordered."
    )
    if good < runs:
        raise click.ClickException("Not every restock is right and written by the model.")


def _find(company_id: uuid.UUID | None) -> tuple[Company, Playbook]:
    query = (
        select(Company, Playbook)
        .join(Playbook, Playbook.company_id == Company.id)
        .where(Playbook.definition["lead"]["task_type"].astext == recommendation.RESTOCK)
        .where(Playbook.enabled, Company.is_sample, Company.archived_at.is_(None))
        .order_by(Company.created_at.desc())
    )
    if company_id:
        query = query.where(Company.id == company_id)
    row = db.session.execute(query.limit(1)).first()
    if row is None:
        raise click.ClickException(
            "No sample company has the restock process. Create one first: "
            "flask --app wsgi load-scenario owner@example.com"
        )
    return row[0], row[1]


def _work(company: Company, top: Task, wait: int) -> Task:
    """Do what is ready, here or in a worker that is running, until the restock stops."""
    until = time.monotonic() + wait * 60
    while True:
        tasks = _all(company, top)
        ready = [task.id for task in tasks if task.status == "ready"]
        for task_id in ready:
            execute_task(task_id)
        if ready:
            continue
        top = next(task for task in tasks if task.parent_id is None)
        moving = any(task.status in ("running", "retry_scheduled") for task in tasks)
        if top.status in STOPPED or not moving or time.monotonic() > until:
            return top
        time.sleep(1)
        # What the clock does every minute, in case beat is not running
        wake_due_retries(now_utc())


def _all(company: Company, top: Task) -> list[Task]:
    db.session.rollback()
    query = scoped(Task, company.id).where(Task.playbook_run_id == top.playbook_run_id)
    return list(
        db.session.scalars(
            query.order_by(Task.created_at).execution_options(populate_existing=True)
        )
    )


def _waiting(company: Company, task: Task) -> Approval | None:
    query = scoped(Approval, company.id).where(Approval.task_id == task.id)
    return db.session.scalars(query.where(Approval.status == "pending")).first()


def _cost(company: Company, top: Task, total: _Cost, *, before: _Cost | None = None) -> _Cost:
    """What this restock took so far; whatever ``before`` did not count goes to the total."""
    cost = _Cost()
    runs = select(Run).join(Task, Task.id == Run.task_id)
    of_this = (Task.company_id == company.id, Task.playbook_run_id == top.playbook_run_id)
    for run in db.session.scalars(runs.where(*of_this)):
        cost.micros += run.cost_micros
        cost.tokens_in += run.tokens_in
        cost.tokens_out += run.tokens_out
        for step in db.session.scalars(
            scoped(RunStep, company.id).where(RunStep.run_id == run.id, RunStep.kind == "model")
        ):
            cost.calls += 1
            cost.busy += step.error is not None
            if not step.error:
                cost.models.add(step.model)
    total.calls += cost.calls - (before.calls if before else 0)
    total.micros += cost.micros - (before.micros if before else 0)
    return cost


# --- Is it right? -------------------------------------------------------------------------


def _judge(company: Company, top: Task, request: Approval | None, cover_days: int) -> list[str]:
    """Compare with a new calculation, not with the one the request was made from."""
    tasks = _all(company, top)
    problems = [
        f"{task.title}: {task.status}. {task.status_reason or ''}"
        for task in tasks
        if task.status in ("needs_help", "retry_scheduled", "failed")
    ]
    if request is None:
        return problems or [f"There is no request; the restock is {top.status}."]
    plan = restock_plan(company, cover_days=cover_days)
    money = cash_after(company, plan.total_minor)
    if _exact(request.action["arguments"]) != {
        (str(order.supplier_id), str(buy.item.item_id), buy.offer.quantity, buy.offer.price_minor)
        for order in plan.orders
        for buy in order.buys
    }:
        problems.append("The request differs from a new calculation.")
    if request.amount_minor != plan.total_minor or request.card["money"] != money.as_dict():
        problems.append("The amounts differ from a new calculation.")

    results = {task.type: task for task in tasks}
    right, about = judge_report(company, results["inv.stock_report"])
    if not right:
        problems.append(f"Stock report: {about}")
    supply = results[procurement.RESTOCK_PLAN].result
    letters = {plan.supplier_names[key]: alias for key, alias in procurement.aliases(plan).items()}
    said = {
        "headline": _hide(supply["headline"], letters),
        "orders": [
            {"supplier": letters.get(o["supplier_name"]), "why": _hide(o["why"], letters)}
            for o in supply["orders"]
        ],
    }
    problems += _words("Purchase plan", supply, procurement.find_mistakes(plan, said))
    funds = results[finance.FUNDS_CHECK].result
    problems += _words("Funds check", funds, finance.find_mistakes(money, funds))
    facts = recommendation.Facts(supply, money, company.currency)
    said = {
        "headline": _hide(request.summary, letters),
        "reasons": _hide(request.card["reasons"], letters),
    }
    problems += _words("Recommendation", request.card, facts.find_mistakes(said))
    return problems


def _exact(arguments: dict[str, Any]) -> set[tuple]:
    return {
        (order["supplier_id"], line["item_id"], Decimal(line["quantity"]), line["price_minor"])
        for order in arguments["orders"]
        for line in order["lines"]
    }


def _words(title: str, result: dict[str, Any], mistakes: list[str]) -> list[str]:
    if result["words_by"] != "model":
        return [f"{title}: plain words, the model's answer was wrong twice."]
    return [f"{title}: {mistake}" for mistake in mistakes]


def _hide(text: str, letters: dict[str, str]) -> str:
    for name, alias in letters.items():
        text = text.replace(name, alias)
    return text


# --- Change, show, close ------------------------------------------------------------------


def _ask_for(
    company: Company, top: Task, request: Approval, change: str, wait: int
) -> Approval | None:
    decide(company.id, request.id, "change", actor=TESTER, reason=change)
    request = _waiting(company, _work(company, top, wait))
    if request is None:
        click.echo("   The change led to no new request.")
        return None
    click.echo(in_ascii(f"   {request.card['because']}"))
    for line in [request.card["question"], *request.card["changes"]]:
        if line:
            click.echo(in_ascii(f"   -> {line}"))
    return request


def _show(company: Company, request: Approval) -> None:
    amount = format_money(request.amount_minor, company.currency)
    for line in (request.summary, request.card["reasons"], f"Exactly {amount}."):
        click.echo(in_ascii(f"   {line}"))


def _close(company: Company, top: Task) -> None:
    """A part that nobody can finish would block the next check and wait for the owner."""
    open_tasks = [task for task in _all(company, top) if task.status not in FINISHED]
    if any(task.status == "needs_help" for task in open_tasks):
        dismiss(company.id, top.id, actor=TESTER)
    elif open_tasks:
        waits = ", ".join(f"{task.title}: {task.status}" for task in open_tasks)
        raise click.ClickException(f"This restock is not finished, so the check stops. {waits}.")
