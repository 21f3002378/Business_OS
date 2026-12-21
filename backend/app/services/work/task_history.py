"""Reading tasks: the lists on the home screen and what happened inside one task."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, func, or_, select

from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.task_kinds import get_task_kind, label_of_step, private_kinds
from app.engine.tools.registry import get_tool
from app.extensions import db
from app.models.control import Approval
from app.models.work import Run, RunStep, Task
from app.services.company.companies import get_company, today_in
from app.services.work.tasks import visible_task

# Nobody has to do anything; these go on by themselves
MOVING = ("pending", "ready", "running", "waiting_children", "waiting", "retry_scheduled")
NEEDS_YOU = ("needs_help", "waiting_approval", "waiting_credits")

View = Literal["today", "needs_you"]


def finished_time() -> ColumnElement:
    """When a finished task was finished. ``Task.updated_at`` is not it: the owner's mark
    changes that too. The last run, or the owner's decision if that came later."""
    run = select(func.max(Run.finished_at)).where(Run.task_id == Task.id).correlate(Task)
    decision = (
        select(func.max(Approval.decided_at)).where(Approval.task_id == Task.id).correlate(Task)
    )
    return func.coalesce(
        func.greatest(run.scalar_subquery(), decision.scalar_subquery()), Task.updated_at
    )


def finished_at(company_id: uuid.UUID, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    """The same for several tasks at once."""
    rows = db.session.execute(
        select(Task.id, finished_time()).where(Task.company_id == company_id, Task.id.in_(task_ids))
    )
    return dict(rows.all())


def list_tasks(
    company_id: uuid.UUID,
    *,
    view: View | None = None,
    member_id: uuid.UUID | None = None,
    title_has: str | None = None,
    cursor: str | None = None,
    limit: int | None = None,
    only_members: set[uuid.UUID] | None = None,
) -> Page:
    """Newest first. ``today``: what goes on now, and what changed since midnight there."""
    query = scoped(Task, company_id).where(Task.type.not_in(private_kinds()))
    if view == "needs_you":
        query = query.where(Task.status.in_(NEEDS_YOU))
    elif view == "today":
        company = get_company(company_id)
        midnight = datetime.combine(today_in(company), time(), tzinfo=ZoneInfo(company.timezone))
        query = query.where(or_(Task.status.in_(MOVING), Task.updated_at >= midnight))
    if only_members is not None:
        query = query.where(Task.assignee_id.in_(only_members))
    if member_id:
        query = query.where(Task.assignee_id == member_id)
    if title_has and title_has.strip():
        query = query.where(Task.title.icontains(title_has.strip(), autoescape=True))
    columns = [Task.created_at, Task.id]
    return paginate(query, columns, cursor=cursor, limit=limit, newest_first=True)


@dataclass(frozen=True)
class TaskHistory:
    task: Task
    # Newest first, each with its steps in order
    runs: list[tuple[Run, list[RunStep]]]


def task_history(company_id: uuid.UUID, task_id: uuid.UUID) -> TaskHistory:
    task = visible_task(company_id, task_id)
    runs = db.session.scalars(
        scoped(Run, company_id).where(Run.task_id == task.id).order_by(Run.attempt.desc())
    ).all()
    steps: dict[uuid.UUID, list[RunStep]] = {run.id: [] for run in runs}
    found = scoped(RunStep, company_id).where(
        RunStep.run_id.in_(select(Run.id).where(Run.task_id == task.id))
    )
    for step in db.session.scalars(found.order_by(RunStep.seq)):
        steps[step.run_id].append(step)
    return TaskHistory(task, [(run, steps[run.id]) for run in runs])


def step_label(task: Task, step: RunStep) -> str:
    """What a step did, in plain words."""
    if step.kind == "model":
        return "Asked the AI model"
    if step.kind == "tool":
        tool = get_tool(step.name)
        return tool.label if tool else "Asked for something that does not exist"
    kind = get_task_kind(task.type)
    own = kind.step_labels.get(step.name) if kind else None
    # A practice run before hiring does other kinds of work inside one task
    return own or RUNTIME_STEPS.get(step.name) or label_of_step(step.name) or "Calculated something"


RUNTIME_STEPS = {
    "check_answer": "Compared the answer with the records",
    "no_ai": (
        "Worked without AI, because you have not allowed it for this company. "
        "You can allow it under Control, This company"
    ),
}
