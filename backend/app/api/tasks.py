"""Work of the employees: read it, ask for it, try it again."""

from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import (
    AskForWorkIn,
    ErrorOut,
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
from app.models.work import Run, RunStep, Task
from app.services import task_history
from app.services import tasks as tasks_service

bp = Blueprint("tasks", __name__)
BASE = "/companies/<uuid:company_id>/tasks"
TAGS = ["Tasks"]


def _fields(task: Task) -> dict[str, Any]:
    return {
        "id": task.id,
        "type": task.type,
        "title": task.title,
        "status": task.status,
        "status_reason": task.status_reason,
        "headline": (task.result or {}).get("headline"),
        "because": task.input.get("because"),
        "member_id": task.assignee_id,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
        "next_attempt_at": task.next_attempt_at,
    }


def _step(task: Task, step: RunStep) -> StepOut:
    return StepOut(
        seq=step.seq,
        kind=step.kind,
        label=task_history.step_label(task, step),
        error=step.error,
        problems=(step.output or {}).get("problems", []) if step.kind == "code" else [],
        model=step.model,
        latency_ms=step.latency_ms,
    )


def _run(task: Task, run: Run, steps: list[RunStep]) -> RunOut:
    return RunOut(
        attempt=run.attempt,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        error=run.error,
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
        tasks=[TaskOut(**_fields(task)) for task in page.items], next_cursor=page.next_cursor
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
    """Ask an employee to do something now. While it is at it, you get that task (200)."""
    body: AskForWorkIn = request.context.json
    task, is_new = tasks_service.ask_for_work(
        g.company_id, body.member_id, body.type, actor=Actor.for_user(current_user)
    )
    return TaskOut(**_fields(task)), 201 if is_new else 200


@bp.get(f"{BASE}/<uuid:task_id>")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=TaskDetailOut, HTTP_404=ErrorOut), tags=TAGS)
def get_task(company_id, task_id):
    """One task with its result and every attempt, step by step."""
    history = task_history.task_history(g.company_id, task_id)
    task = history.task
    return TaskDetailOut(
        **_fields(task),
        result=task.result,
        runs=[_run(task, run, steps) for run, steps in history.runs],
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
    return TaskOut(**_fields(task))
