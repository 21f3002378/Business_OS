"""Handing parts of a task to colleagues, reading what they found, and dismissing it all.

While colleagues work, the bigger task is only a row with status ``waiting_children``; no
worker holds it. ``tasks.after_done`` starts it again when its last part is done
(design-v3 section 6).
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, or_, select, update

from app.core.errors import AppError
from app.core.history import Actor, emit_event
from app.core.scope import scoped
from app.core.task_kinds import Part, PartResult
from app.core.transaction import transaction
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task, TaskDependency
from app.services.work import tasks
from app.services.work.tasks import Claim

# A task, its parts, and their parts. Deeper than this nobody could follow it any more
MAX_DEPTH = 3
DISMISSED = "Dismissed by the owner."


class DelegationError(ValueError):
    """The parts cannot work: a mistake in a workflow or in our code, not of the model."""


def hand_out(claim: Claim, parts: list[Part], checkpoint: dict[str, Any]) -> bool:
    """Give the parts to colleagues and let the task wait for them. False: claim lost."""
    _check_order(parts)
    ancestors = _ancestors(claim)
    if len(ancestors) >= MAX_DEPTH:
        raise DelegationError("the work is handed on too many times")
    busy = {(task.assignee_id, task.type) for task in ancestors}
    for part in parts:
        if part.member_id and (part.member_id, part.type) in busy:
            raise DelegationError(f"part {part.key!r} gives the work back to who gave it away")

    number = checkpoint.get("round", 1)
    with transaction():
        waiting = tasks.conclude(
            claim, "waiting_children", run_status="waiting", checkpoint=checkpoint, failures=0
        )
        if not waiting:
            return False
        actor = Actor(kind="member", id=str(claim.member_id))
        ids: dict[str, uuid.UUID] = {}
        for part in _first_things_first(parts):
            member = (
                db.session.scalars(
                    scoped(Member, claim.company_id).where(Member.id == part.member_id)
                ).one()
                if part.member_id
                else None
            )
            task, _ = tasks.create_task(
                claim.company_id,
                type=part.type,
                title=part.title,
                member=member,
                actor=actor,
                input=part.input | {"part": part.key, "round": number},
                idempotency_key=f"part:{claim.task_id}:{number}:{part.key}",
                parent_id=claim.task_id,
                workflow_run_id=claim.workflow_run_id,
                depends_on=[ids[key] for key in part.after],
                part_kind=part.kind,
                skip=part.skip,
            )
            ids[part.key] = task.id
            emit_event(
                claim.company_id,
                "task.delegated",
                {
                    "task_id": task.id,
                    "parent_id": claim.task_id,
                    "from_member_id": claim.member_id,
                    "to_member_id": part.member_id,
                },
            )
        # Parts that were all skipped, or that need nobody, would otherwise wait for the tick
        tasks._start_if_free(Task.id == claim.task_id)
    return True


def results_for(claim: Claim) -> dict[str, PartResult]:
    """What colleagues found, by part: of the last round in which each part was done."""
    before = select(TaskDependency.depends_on_id).where(TaskDependency.task_id == claim.task_id)
    done = db.session.scalars(
        scoped(Task, claim.company_id)
        .where(or_(Task.parent_id == claim.task_id, Task.id.in_(before)), Task.status == "done")
        # As they finished; they were all created at the same moment
        .order_by(Task.updated_at, Task.id)
    )
    found = [
        (
            task.input["part"],
            PartResult(task.result, task.input["round"], task.id, task.assignee_id),
        )
        for task in done
    ]
    return dict(sorted(found, key=lambda part: part[1].round))


def held_up_by(company_id: uuid.UUID, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, Task]:
    """For each of these tasks the part that cannot go on now, if there is one."""
    query = scoped(Task, company_id).where(
        Task.parent_id.in_(task_ids), Task.status.in_(("retry_scheduled", "needs_help"))
    )
    # The last one counts, so one that needs the owner comes after one that goes on by itself
    stuck = db.session.scalars(query.order_by(Task.status.desc(), Task.created_at))
    return {task.parent_id: task for task in stuck}


def parts_of(company_id: uuid.UUID, task_id: uuid.UUID) -> list[Task]:
    """The parts of a task in the order they were handed out."""
    query = scoped(Task, company_id).where(Task.parent_id == task_id)
    handed_out = list(db.session.scalars(query))
    first = {
        row.task_id: row.depends_on_id
        for row in db.session.scalars(
            scoped(TaskDependency, company_id).where(
                TaskDependency.task_id.in_([task.id for task in handed_out])
            )
        )
    }

    def steps_before(task_id: uuid.UUID) -> int:
        return 1 + steps_before(first[task_id]) if task_id in first else 0

    return sorted(handed_out, key=lambda t: (t.input["round"], steps_before(t.id), t.title))


def dismiss(company_id: uuid.UUID, task_id: uuid.UUID, *, actor: Actor) -> Task:
    """The owner does not want this any more. Closes the whole work it is a part of."""
    with transaction():
        task = top = tasks.get_task(company_id, task_id)
        while top.parent_id:
            top = tasks.get_task(company_id, top.parent_id)
        everything = _lock_all(top)
        if not any(each.status in ("needs_help", "failed") for each in everything):
            raise AppError(
                "Only work that needs help can be dismissed.", code="nothing_to_dismiss", status=409
            )
        for each in everything:
            if each.status in ("done", "cancelled"):
                continue
            each.status = "cancelled"
            each.status_reason = DISMISSED
            tasks.history(company_id, each.id, "task.cancelled", actor, {"reason": DISMISSED})
        db.session.execute(
            update(Approval)
            .where(Approval.task_id.in_([each.id for each in everything]))
            .where(Approval.status == "pending")
            .values(status="withdrawn", reason=DISMISSED, decided_at=func.now())
        )
    return task


def _lock_all(top: Task) -> list[Task]:
    """The task and everything below it, locked from the top down like everywhere else."""
    found = level = [tasks.lock_task(top.id)]
    while level:
        level = list(
            db.session.scalars(
                select(Task)
                .where(Task.parent_id.in_([task.id for task in level]))
                .order_by(Task.created_at, Task.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        )
        found = found + level
    return found


def _ancestors(claim: Claim) -> list[Task]:
    """The task itself and the ones it is a part of, the nearest first."""
    found = [tasks.get_task(claim.company_id, claim.task_id)]
    while found[-1].parent_id:
        found.append(tasks.get_task(claim.company_id, found[-1].parent_id))
    return found


def _check_order(parts: list[Part]) -> None:
    if not parts:
        raise DelegationError("there is nothing to hand out")
    keys = [part.key for part in parts]
    if len(set(keys)) < len(keys):
        raise DelegationError("two parts have the same key")
    unknown = {key for part in parts for key in part.after} - set(keys)
    if unknown:
        raise DelegationError(f"a part waits for {sorted(unknown)[0]!r}, which does not exist")
    _first_things_first(parts)


def _first_things_first(parts: list[Part]) -> list[Part]:
    """Every part after the ones it waits for."""
    ordered: list[Part] = []
    left = list(parts)
    while left:
        placed = {part.key for part in ordered}
        free = [part for part in left if placed >= set(part.after)]
        if not free:
            raise DelegationError("the parts wait for each other in a circle")
        ordered += free
        left = [part for part in left if part not in free]
    return ordered
