"""The working life of an AI employee: probation, pause, going on, leaving (decision D48).

Nothing is deleted. Who leaves disappears from the team, and everything they did stays.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select, update

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import private_kinds
from app.core.transaction import transaction
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Playbook, Run, RunStep, Task, Trigger
from app.models.workforce import EmployeeSpec
from app.services import tasks
from app.services.companies import get_company, today_in
from app.services.profile import get_member

Step = Literal["end_probation", "pause", "go_on", "let_go"]
PAST: dict[str, str] = {
    "end_probation": "employee.probation_ended",
    "pause": "employee.paused",
    "go_on": "employee.resumed",
    "let_go": "employee.let_go",
}

# A share of fewer cases than this says more about chance than about the employee
ENOUGH = 5


@dataclass(frozen=True)
class Evidence:
    """What the records say about an employee's work, to judge it by."""

    done: int
    # Requests to the owner, by what became of them
    approved: int
    changed: int
    rejected: int
    waiting: int
    # Tasks in which the app found mistakes in the model's answer before anyone saw it
    corrected: int
    marked_right: int
    marked_wrong: int


@dataclass(frozen=True)
class Performance:
    """Results of an employee. None where there are fewer than ``ENOUGH`` cases."""

    done: int
    # Pieces of work the owner decided about, and how many needed no change
    answered: int | None
    approved_at_once: int | None
    marked: int | None
    marked_right: int | None
    # What the AI cost this month, in millionths of a US dollar
    cost_micros: int


def possible_steps(member: Member) -> list[Step]:
    """What the owner can decide about this employee now."""
    if member.kind != "ai" or member.owner_contact or member.current_spec_id is None:
        return []
    if member.status not in ("probation", "active", "paused"):
        return []
    steps: list[Step] = []
    if member.status == "probation":
        steps.append("end_probation")
    steps.append("go_on" if member.status == "paused" else "pause")
    if member.role_key not in _roles_in_playbooks(member.company_id):
        steps.append("let_go")
    return steps


def take_step(company_id: uuid.UUID, member_id: uuid.UUID, step: Step, *, actor: Actor) -> Member:
    """End the probation, pause, go on or let go. The same step twice changes nothing."""
    with transaction():
        get_member(company_id, member_id)
        member = db.session.scalars(
            select(Member)
            .where(Member.id == member_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        spec = tasks.current_spec(member)
        if _done_already(member, spec, step):
            return member
        if step not in possible_steps(member):
            raise AppError(_why_not(member, step), code="not_possible", status=409)

        if step == "end_probation":
            _end_probation(member, spec, actor)
        elif step == "pause":
            member.status = "paused"
        elif step == "go_on":
            # A pause does not end a probation
            member.status = "probation" if spec.status == "probation" else "active"
        else:
            _let_go(member, spec, actor)
        details = {"member_id": member.id, "name": member.display_name, "status": member.status}
        audit(
            company_id,
            PAST[step],
            actor=actor,
            target_type="member",
            target_id=member.id,
            details=details,
        )
        emit_event(company_id, PAST[step], details)
    return member


def _done_already(member: Member, spec: EmployeeSpec | None, step: Step) -> bool:
    if step == "end_probation":
        return member.status == "active" and bool(spec and spec.probation_report)
    if step == "go_on":
        return member.status in ("probation", "active")
    return member.status == {"pause": "paused", "let_go": "retired"}[step]


def _why_not(member: Member, step: Step) -> str:
    name = member.display_name
    if member.kind != "ai" or member.current_spec_id is None:
        return f"{name} has no job in the app."
    if member.owner_contact:
        return f"You talk to your company through {name}, so {name} always stays at work."
    if member.status == "retired":
        return f"{name} does not work here any more."
    if step == "let_go":
        return f"{name} has a part in a process of the company, so it needs {name}."
    return f"{name} is not on probation."


def _roles_in_playbooks(company_id: uuid.UUID) -> set[str]:
    definitions = db.session.scalars(
        scoped(Playbook, company_id).with_only_columns(Playbook.definition).where(Playbook.enabled)
    )
    return {
        job["role"]
        for definition in definitions
        for job in (definition["lead"], *definition["steps"])
    }


def _end_probation(member: Member, spec: EmployeeSpec, actor: Actor) -> None:
    member.status = spec.status = "active"
    spec.probation_report = (spec.probation_report or {}) | {
        "ended_on": today_in(get_company(member.company_id)).isoformat(),
        "ended_by": actor.id,
        "evidence": asdict(evidence(member)),
    }


def _let_go(member: Member, spec: EmployeeSpec, actor: Actor) -> None:
    member.status = spec.status = "retired"
    mine = Trigger.target["member_id"].astext == str(member.id)
    db.session.execute(
        update(Trigger).where(Trigger.company_id == member.company_id, mine).values(enabled=False)
    )
    db.session.execute(
        update(Member)
        .where(Member.company_id == member.company_id, Member.reports_to_id == member.id)
        .values(reports_to_id=member.reports_to_id)
    )
    reason = f"{member.display_name} does not work here any more."
    still_open = db.session.scalars(
        scoped(Task, member.company_id)
        .with_only_columns(Task.id)
        .where(Task.assignee_id == member.id, Task.status.not_in(tasks.FINISHED))
        .order_by(Task.created_at, Task.id)
    ).all()
    for task_id in still_open:
        # A worker that is at it finds out when it wants to save its result
        task = tasks.lock_task(task_id)
        if task.status in tasks.FINISHED:
            continue
        task.status, task.status_reason = "cancelled", reason
        tasks.history(member.company_id, task.id, "task.cancelled", actor, {"reason": reason})
    db.session.execute(
        update(Approval)
        .where(Approval.task_id.in_(still_open), Approval.status == "pending")
        .values(status="withdrawn", reason=reason, decided_at=func.now())
    )


# --- The evidence -------------------------------------------------------------------------


def evidence(member: Member) -> Evidence:
    def count(condition):
        return func.count(case((condition, 1)))

    done, right, wrong = db.session.execute(
        select(
            count(Task.status == "done"),
            count(Task.owner_mark == "right"),
            count(Task.owner_mark == "wrong"),
        ).where(
            Task.company_id == member.company_id,
            Task.assignee_id == member.id,
            Task.type.not_in(private_kinds()),
        )
    ).one()
    requests = dict(
        db.session.execute(
            select(Approval.status, func.count())
            .where(Approval.company_id == member.company_id, Approval.requested_by_id == member.id)
            .group_by(Approval.status)
        ).all()
    )
    corrected = db.session.scalar(
        select(func.count(Run.task_id.distinct()))
        .join(RunStep, RunStep.run_id == Run.id)
        .where(
            Run.company_id == member.company_id,
            Run.member_id == member.id,
            RunStep.kind == "code",
            RunStep.name == "check_answer",
            func.jsonb_array_length(RunStep.output["problems"]) > 0,
        )
    )
    return Evidence(
        done=done,
        approved=requests.get("approved", 0),
        changed=requests.get("changed", 0),
        rejected=requests.get("rejected", 0),
        waiting=requests.get("pending", 0),
        corrected=corrected,
        marked_right=right,
        marked_wrong=wrong,
    )


def performance(member: Member) -> Performance:
    """The same records as the evidence, read as results (design-v3 section 11)."""
    found = evidence(member)
    by_task = (
        select(
            func.bool_or(Approval.status == "approved").label("approved"),
            func.bool_or(Approval.status == "changed").label("changed"),
        )
        .where(
            Approval.company_id == member.company_id,
            Approval.requested_by_id == member.id,
            Approval.status.in_(("approved", "changed", "rejected")),
        )
        .group_by(Approval.task_id)
        .subquery()
    )
    answered, at_once = db.session.execute(
        select(
            func.count(),
            func.count().filter(by_task.c.approved, ~by_task.c.changed),
        ).select_from(by_task)
    ).one()
    company = get_company(member.company_id)
    month = datetime.combine(
        today_in(company).replace(day=1), time(), tzinfo=ZoneInfo(company.timezone)
    )
    cost = db.session.scalar(
        select(func.coalesce(func.sum(RunStep.cost_micros), 0))
        .join(Run, Run.id == RunStep.run_id)
        .join(Task, Task.id == Run.task_id)
        .where(
            Task.type.not_in(private_kinds()),
            Run.company_id == member.company_id,
            Run.member_id == member.id,
            RunStep.kind == "model",
            RunStep.created_at >= month,
        )
    )
    marked = found.marked_right + found.marked_wrong
    return Performance(
        done=found.done,
        answered=answered if answered >= ENOUGH else None,
        approved_at_once=at_once if answered >= ENOUGH else None,
        marked=marked if marked >= ENOUGH else None,
        marked_right=found.marked_right if marked >= ENOUGH else None,
        cost_micros=int(cost),
    )


def mark_work(
    company_id: uuid.UUID,
    task_id: uuid.UUID,
    mark: Literal["right", "wrong"],
    *,
    actor: Actor,
    note: str | None = None,
) -> Task:
    """The owner says whether finished work was good. The last word counts."""
    note = (note or "").strip()[:500] or None
    if mark == "wrong" and not note:
        raise ValidationFailedError("Say what was wrong, so that it can get better.")
    with transaction():
        tasks.get_task(company_id, task_id)
        task = tasks.lock_task(task_id)
        if task.status != "done":
            raise AppError("Only finished work can be marked.", code="not_finished", status=409)
        if (task.owner_mark, task.owner_note) == (mark, note):
            return task
        # The work itself did not change, so it must not look like the work of today
        db.session.execute(
            update(Task)
            .where(Task.id == task.id)
            .values(owner_mark=mark, owner_note=note, updated_at=Task.updated_at)
        )
        db.session.refresh(task)
        tasks.history(company_id, task.id, "task.marked", actor, {"mark": mark, "note": note})
    return task
