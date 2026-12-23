"""Reading tasks: the lists on the home screen and what happened inside one task."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, func, or_, select

from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.task_kinds import get_task_kind, label_of_step, private_kinds
from app.engine.tools.registry import get_tool
from app.extensions import db
from app.models.control import Approval
from app.models.work import Run, RunStep, Task, WorkflowRun
from app.models.workforce import EmployeeSpec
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


def version_line(task: Task, language: str = "en") -> str | None:
    """Which version did this work, in plain words (S47-02, D301): for the leader's task of a
    workflow its title and the version its run started with; for the work of a member the
    version of the job description the task was made with (``tasks.spec_version``)."""
    from app.engine.workflows import run_doc
    from app.services.company import definitions

    def said(name: str, **values: object) -> str:
        return definitions.said("task_line", name, language, **values)

    if task.workflow_run_id is not None:
        run = db.session.get(WorkflowRun, task.workflow_run_id)
        if run is not None and run.company_id == task.company_id:
            doc = run_doc(task.company_id, run.id)
            if task.type == doc.lead.task_type:
                return said("workflow", title=doc.title, version=run.version)
    if task.assignee_id is None or task.spec_version is None:
        return None
    spec = db.session.scalar(
        scoped(EmployeeSpec, task.company_id).where(
            EmployeeSpec.member_id == task.assignee_id,
            EmployeeSpec.version == task.spec_version,
        )
    )
    if spec is None:
        return None
    by = spec.created_by
    if by.startswith("own:"):
        _, key, number = (by.split(":") + ["", ""])[:3]
        if not number.isdigit():
            return None
        row = definitions.version_of(task.company_id, "post", key, int(number))
        exam = (row.exam if row else None) or {}
        if exam.get("on") and exam.get("tried"):
            day = _short_day(str(exam["on"]))
            return said("own_post", version=int(number), count=exam["tried"], day=day)
        return said("own_post_untested", version=int(number))
    if by.startswith("owner:"):
        return said("job_card", version=spec.version)
    if by.startswith("role:"):
        number = by.rsplit(":", 1)[-1]
        return said("as_it_came", version=int(number) if number.isdigit() else spec.version)
    return None


def _short_day(on: str) -> str:
    """ "23 Dec" from an ISO date or time."""
    try:
        day = date.fromisoformat(on[:10])
    except ValueError:
        return on
    return f"{day.day} {day.strftime('%b')}"
