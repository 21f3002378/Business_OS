"""Ask the real AI service one thing at a time, for the commands that check its answers.

Each question is a task of its own, so the limits count it and its record stays. Nothing
comes of it: the task is closed, and no request reaches the owner.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import click
from flask import current_app
from sqlalchemy import func, select

from app.core.history import Actor
from app.core.task_kinds import TaskContext, TaskStopped, TryAgainLater
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.engine.execution import spec_of
from app.engine.gateway.routes import RoutesFile, TierRoute, load_routes
from app.extensions import db
from app.models.company import Company, Membership
from app.models.org import Member
from app.models.work import RunStep, Task
from app.services.company.companies import create_company, set_archived
from app.services.company.hiring import HIRE, who_hires
from app.services.company.templates import get_template
from app.services.work.tasks import claim_task, conclude, create_task

# Between two tries while the service is busy
PAUSE_SECONDS = 20
CHECKS_NAME = "Checks of the AI service (sample)"


@dataclass(frozen=True)
class Asked:
    """What came back, and what it took."""

    # The answer, or None when the service gave none
    found: Any
    stopped: str | None
    calls: int
    seconds: float
    # Millionths of a US dollar, at the paid price
    cost_micros: int = 0


@contextmanager
def checks_company() -> Iterator[tuple[Company, Member]]:
    """A sample company only for these checks, so that they do not fill the owner's home
    screen. It is archived again afterwards."""
    template = get_template("product_maker")
    company = db.session.scalar(
        select(Company)
        .where(
            Company.name == CHECKS_NAME,
            Company.is_sample,
            Company.template_version == template.version,
        )
        .limit(1)
    )
    if company is None:
        owner_id = db.session.scalar(
            select(Membership.user_id)
            .join(Company, Company.id == Membership.company_id)
            .where(Company.is_sample, Membership.role == "owner")
            .order_by(Company.created_at.desc())
            .limit(1)
        )
        if owner_id is None:
            raise click.ClickException(
                "There is no sample company yet. Create one first: "
                "flask --app wsgi load-scenario owner@example.com"
            )
        company = create_company(
            owner_id=owner_id,
            name=CHECKS_NAME,
            template_key=template.key,
            is_sample=True,
            actor=Actor.system(),
        )
    company_id = company.id
    set_archived(company_id, False, actor=Actor.system())
    try:
        yield company, who_hires(company_id)
    finally:
        db.session.rollback()
        set_archived(company_id, True, actor=Actor.system())


@contextmanager
def only_model(name: str | None) -> Iterator[str]:
    """Let one model answer everything, so that the result says something about that model."""
    before = current_app.config["MODEL_ROUTES_FILE"]
    data = load_routes(before)
    entries = [
        entry for tier in ("standard", "reasoning", "fast") for entry in data.tiers[tier]
    ] + [TierRoute(model=model) for model in data.models]
    entry = next((entry for entry in entries if name in (None, entry.model)), None)
    if entry is None:
        raise click.ClickException(
            f"{name} is not in {Path(before).name}. It has: {', '.join(data.models)}."
        )
    alone = RoutesFile(
        providers=data.providers,
        models=data.models,
        tiers={tier: [entry] for tier in data.tiers},
    )
    with TemporaryDirectory() as folder:
        path = Path(folder) / "one_model.json"
        path.write_text(alone.model_dump_json(), encoding="utf-8")
        current_app.config["MODEL_ROUTES_FILE"] = path
        try:
            yield entry.model
        finally:
            current_app.config["MODEL_ROUTES_FILE"] = before


def ask_once(
    company: Company,
    head: Member,
    work: Callable[[TaskContext], Any],
    *,
    title: str,
    input: dict[str, Any],
) -> Asked:
    """Do ``work`` as a task of the head of the company, and close that task."""
    started = time.monotonic()
    with transaction():
        task, _ = create_task(
            company.id,
            type=HIRE,
            title=title,
            member=head,
            actor=Actor.system(),
            input=input,
        )
        # In the same transaction, so that no worker can take it
        claim = claim_task(task.id)
    if claim is None:
        status, reason = db.session.execute(
            select(Task.status, Task.status_reason).where(Task.id == task.id)
        ).one()
        raise click.ClickException(reason or f"The task did not start ({status}).")
    spec: EmployeeSpecDoc = spec_of(claim)
    found = stopped = None
    try:
        context = TaskContext(
            company_id=claim.company_id,
            task_id=claim.task_id,
            run_id=claim.run_id,
            member_id=claim.member_id,
            type=claim.type,
            input=claim.input,
            attempt=claim.attempt,
            spec=spec,
            deadline=started + current_app.config["TASK_MAX_SECONDS"],
        )
        found = _until_free(work, context)
    except TaskStopped as stop:
        stopped = stop.reason
    finally:
        db.session.rollback()
        conclude(claim, "cancelled", run_status="done", reason="Only a check.")
    calls, cost = db.session.execute(
        select(func.count(), func.coalesce(func.sum(RunStep.cost_micros), 0)).where(
            RunStep.run_id == claim.run_id, RunStep.kind == "model"
        )
    ).one()
    return Asked(found, stopped, calls, time.monotonic() - started, int(cost))


def _until_free(work: Callable[[TaskContext], Any], context: TaskContext) -> Any:
    while True:
        try:
            return work(context)
        except TryAgainLater:
            db.session.rollback()
            if time.monotonic() + PAUSE_SECONDS > context.deadline:
                raise
            time.sleep(PAUSE_SECONDS)
