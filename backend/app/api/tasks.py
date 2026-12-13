"""Work of the employees: read it, ask for it, try it again."""

import uuid
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import (
    ApprovalOut,
    AskForWorkIn,
    ErrorOut,
    HeldUpOut,
    MarkIn,
    RunOut,
    StepOut,
    TaskDetailOut,
    TaskListIn,
    TaskListOut,
    TaskOut,
)
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.core.task_kinds import get_task_kind
from app.models.work import Run, RunStep, Task
from app.services import approvals, asking, task_history
from app.services import tasks as tasks_service
from app.services.asking import contacts
from app.services.delegation import dismiss, held_up_by, parts_of
from app.services.employees import mark_work

bp = Blueprint("tasks", __name__)
BASE = "/companies/<uuid:company_id>/tasks"
TAGS = ["Tasks"]


def _hidden(task: Task) -> bool:
    """Staff see that this work happens, but none of its amounts (decision D29)."""
    kind = get_task_kind(task.type)
    return bool(kind and kind.owner_only) and g.company_role != "owner"


def _contact_ids() -> dict[uuid.UUID, uuid.UUID]:
    """Read once per request, however many tasks the answer has."""
    if "contact_ids" not in g:
        g.contact_ids = {key: member.id for key, member in contacts(g.company_id).items()}
    return g.contact_ids


def _held_up(tasks: list[Task]) -> dict[uuid.UUID, HeldUpOut]:
    """Why tasks that wait for colleagues do not go on now."""
    waiting = [task.id for task in tasks if task.status == "waiting_children"]
    if not waiting:
        return {}
    return {
        task_id: HeldUpOut(
            member_id=part.assignee_id,
            status=part.status,
            status_reason=None if _hidden(part) else part.status_reason,
            next_attempt_at=part.next_attempt_at,
        )
        for task_id, part in held_up_by(g.company_id, waiting).items()
    }


def _all_fields(tasks: list[Task]) -> list[dict[str, Any]]:
    held_up = _held_up(tasks)
    return [_fields(task) | {"held_up": held_up.get(task.id)} for task in tasks]


def task_out(task: Task) -> TaskOut:
    return TaskOut(**_all_fields([task])[0])


def _fields(task: Task) -> dict[str, Any]:
    hidden = _hidden(task)
    return {
        "id": task.id,
        "type": task.type,
        "title": task.title,
        "status": task.status,
        "status_reason": None if hidden else task.status_reason,
        "headline": None if hidden else (task.result or {}).get("headline"),
        "because": task.input.get("because"),
        "member_id": task.assignee_id,
        "contact_id": _contact_ids().get(task.assignee_id),
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "next_attempt_at": task.next_attempt_at,
    }


def _step(task: Task, step: RunStep) -> StepOut:
    return StepOut(
        seq=step.seq,
        kind=step.kind,
        label=task_history.step_label(task, step),
        error=None if _hidden(task) else step.error,
        problems=(step.output or {}).get("problems", [])
        if step.kind == "code" and not _hidden(task)
        else [],
        model=step.model,
        latency_ms=step.latency_ms,
    )


def _run(task: Task, run: Run, steps: list[RunStep]) -> RunOut:
    return RunOut(
        attempt=run.attempt,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        error=None if _hidden(task) else run.error,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
        cost_micros=run.cost_micros if g.company_role == "owner" else None,
        steps=[_step(task, step) for step in steps],
    )


@bp.get(BASE)
@auth_required()
@company_access(role="staff")
@spec.validate(query=TaskListIn, resp=Response(HTTP_200=TaskListOut, HTTP_404=ErrorOut), tags=TAGS)
def list_tasks(company_id):
    """Tasks, newest first."""
    query: TaskListIn = request.context.query
    page = task_history.list_tasks(
        g.company_id,
        view=query.view,
        member_id=query.member_id,
        cursor=query.cursor,
        limit=query.limit,
    )
    return TaskListOut(
        tasks=[TaskOut(**fields) for fields in _all_fields(page.items)],
        next_cursor=page.next_cursor,
    )


@bp.post(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=AskForWorkIn,
    resp=Response(
        HTTP_200=TaskOut,
        HTTP_201=TaskOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
    ),
    tags=TAGS,
)
def ask_for_work(company_id):
    """Ask the CEO (or another contact) for something now. The task goes to whoever does it;
    while that employee is at it, you get the task that is already there (200)."""
    body: AskForWorkIn = request.context.json
    task, is_new = asking.ask(
        g.company_id, body.member_id, body.type, actor=Actor.for_user(current_user)
    )
    return task_out(task), 201 if is_new else 200


@bp.get(f"{BASE}/<uuid:task_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=TaskDetailOut, HTTP_404=ErrorOut), tags=TAGS)
def get_task(company_id, task_id):
    """One task with its result and every attempt, step by step."""
    history = task_history.task_history(g.company_id, task_id)
    task = history.task
    approval = approvals.latest_for(task) if g.company_role == "owner" else None
    return TaskDetailOut(
        **_all_fields([task])[0],
        result=None if _hidden(task) else task.result,
        approval=ApprovalOut.model_validate(approval) if approval else None,
        parts=[TaskOut(**fields) for fields in _all_fields(parts_of(g.company_id, task.id))],
        runs=[_run(task, run, steps) for run, steps in history.runs],
        owner_mark=None if _hidden(task) else task.owner_mark,
        owner_note=None if _hidden(task) else task.owner_note,
    )


@bp.post(f"{BASE}/<uuid:task_id>/retry")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=TaskOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def retry_task(company_id, task_id):
    """Run a task again that needed help."""
    task = tasks_service.try_again(g.company_id, task_id, actor=Actor.for_user(current_user))
    return task_out(task)


@bp.post(f"{BASE}/<uuid:task_id>/dismiss")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=TaskOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def dismiss_task(company_id, task_id):
    """Close work that needs help and that nobody wants any more, with all its parts."""
    task = dismiss(g.company_id, task_id, actor=Actor.for_user(current_user))
    return task_out(task)


@bp.post(f"{BASE}/<uuid:task_id>/mark")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=MarkIn,
    resp=Response(
        HTTP_200=TaskOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def mark_task(company_id, task_id):
    """Say whether finished work was right or wrong. It counts on the employee's profile."""
    body: MarkIn = request.context.json
    task = mark_work(
        g.company_id, task_id, body.mark, note=body.note, actor=Actor.for_user(current_user)
    )
    return task_out(task)
