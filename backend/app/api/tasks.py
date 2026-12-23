"""Work of the employees: read it, ask for it, try it again."""

import uuid
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.hiding import is_hidden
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
from app.core.errors import NotFoundError
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.delegation import dismiss, held_up_by, parts_of
from app.extensions import db
from app.models.org import Member
from app.models.work import Run, RunStep, Task
from app.services.company import people_work
from app.services.company.employees import mark_work
from app.services.talk import desk
from app.services.work import approvals, asking, job_feedback, task_history
from app.services.work import tasks as tasks_service
from app.services.work.asking import contacts

bp = Blueprint("tasks", __name__)
BASE = "/companies/<uuid:company_id>/tasks"
TAGS = ["Tasks"]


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
            status_reason=None if is_hidden(part) else part.status_reason,
            next_attempt_at=part.next_attempt_at,
        )
        for task_id, part in held_up_by(g.company_id, waiting).items()
    }


def _all_fields(tasks: list[Task]) -> list[dict[str, Any]]:
    held_up = _held_up(tasks)
    return [_fields(task) | {"held_up": held_up.get(task.id)} for task in tasks]


def task_out(task: Task) -> TaskOut:
    return TaskOut(**_all_fields([task])[0], version_line=_version_line(task))


def _version_line(task: Task) -> str | None:
    """Which version did it (S47-02): read for one task only, never for a list."""
    return task_history.version_line(task, getattr(current_user, "language", None) or "en")


def _last_note(task: Task) -> dict[str, str] | None:
    """What a person wrote about their work: for the owner, the person and those above."""
    note = people_work.last_note(task)
    if note is None or g.company_role == "owner":
        return note
    person = db.session.get(Member, task.assignee_id) if task.assignee_id else None
    if person is None:
        return None
    mine = person.user_id == current_user.id
    above = people_work.is_above(g.company_id, current_user.id, person)
    return note if mine or above else None


def _fields(task: Task) -> dict[str, Any]:
    hidden = is_hidden(task)
    return {
        "last_note": None if hidden else _last_note(task),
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
        error=None if is_hidden(task) else step.error,
        problems=(step.output or {}).get("problems", [])
        if step.kind == "code" and not is_hidden(task)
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
        error=None if is_hidden(task) else run.error,
        tokens_in=run.tokens_in,
        tokens_out=run.tokens_out,
        cost_micros=run.cost_micros if g.company_role == "owner" else None,
        steps=[_step(task, step) for step in steps],
    )


def _staff_scope():
    """None for the owner (everything); for a staff login only its own department's work."""
    if g.company_role == "owner":
        return None
    return desk.staff_members(g.company_id, current_user.id)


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
        title_has=query.q,
        cursor=query.cursor,
        limit=query.limit,
        only_members=_staff_scope(),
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
        g.company_id,
        body.member_id,
        body.type,
        actor=Actor.for_user(current_user),
        text=body.text,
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
    if (scope := _staff_scope()) is not None and task.assignee_id not in scope:
        raise NotFoundError("We could not find that task.", code="task_not_found")
    approval = approvals.latest_for(task) if g.company_role == "owner" else None
    return TaskDetailOut(
        **_all_fields([task])[0],
        version_line=_version_line(task),
        result=None if is_hidden(task) else task.result,
        approval=ApprovalOut.model_validate(approval) if approval else None,
        parts=[TaskOut(**fields) for fields in _all_fields(parts_of(g.company_id, task.id))],
        runs=[_run(task, run, steps) for run, steps in history.runs],
        owner_mark=None if is_hidden(task) else task.owner_mark,
        owner_note=None if is_hidden(task) else task.owner_note,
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
    tasks_service.visible_task(g.company_id, task_id)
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
    tasks_service.visible_task(g.company_id, task_id)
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
    tasks_service.visible_task(g.company_id, task_id)
    task = mark_work(
        g.company_id, task_id, body.mark, note=body.note, actor=Actor.for_user(current_user)
    )
    return task_out(task)


# --- "This was wrong": a better job card (S18-10) ------------------------------------------


class WrongIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    words: str = Field(min_length=1, max_length=500, description="What was wrong")


class WrongOut(BaseModel):
    mode: str = Field(description='"ai": the CEO proposes; "by_hand": change the job card')
    task_id: uuid.UUID | None
    member_id: uuid.UUID
    words: str


class ChangeOut(BaseModel):
    op: str
    number: int | None
    text: str
    before: str | None
    reason: str


class ProposalOut(BaseModel):
    member_id: uuid.UUID
    member_name: str
    words: str
    changes: list[ChangeOut]
    answer: str | None = Field(description='"yes" or "no" once the owner answered')


class AnsweredOut(BaseModel):
    applied: bool


@bp.post(f"{BASE}/<uuid:task_id>/wrong")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=WrongIn,
    resp=Response(
        HTTP_200=WrongOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def this_was_wrong(company_id, task_id):
    """Say what was wrong with finished work. The CEO proposes a better job card, or, when no AI
    may read this company, the owner changes the job card by hand."""
    body: WrongIn = request.context.json
    tasks_service.visible_task(g.company_id, task_id)
    started = job_feedback.propose(
        g.company_id, task_id, body.words, actor=Actor.for_user(current_user)
    )
    return WrongOut(
        mode=started.mode, task_id=started.task_id, member_id=started.member_id, words=started.words
    )


@bp.get(f"{BASE}/<uuid:task_id>/proposal")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ProposalOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def job_proposal(company_id, task_id):
    """The changes of a job card that the CEO proposes, with the lines before and after."""
    tasks_service.visible_task(g.company_id, task_id)
    result = job_feedback.proposal_of(g.company_id, task_id)
    return ProposalOut(
        member_id=result["member_id"],
        member_name=result["member_name"],
        words=result["words"],
        changes=[ChangeOut(**change) for change in result["changes"]],
        answer=result.get("answer"),
    )


@bp.post(f"{BASE}/<uuid:task_id>/proposal/yes")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=AnsweredOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def job_proposal_yes(company_id, task_id):
    """Yes: the proposed changes become a new version of the job card."""
    tasks_service.visible_task(g.company_id, task_id)
    job_feedback.apply(g.company_id, task_id, actor=Actor.for_user(current_user))
    return AnsweredOut(applied=True)


@bp.post(f"{BASE}/<uuid:task_id>/proposal/no")
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(HTTP_200=AnsweredOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def job_proposal_no(company_id, task_id):
    """No: nothing changes."""
    tasks_service.visible_task(g.company_id, task_id)
    job_feedback.dismiss(g.company_id, task_id, actor=Actor.for_user(current_user))
    return AnsweredOut(applied=False)
