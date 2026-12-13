"""What everybody is doing now, read from the tasks: nothing is kept twice (design-v3 section 11).

People have no status here: the app does not know what they are doing.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select

from app.core.scope import scoped
from app.extensions import db
from app.models.org import Member
from app.models.work import Playbook, PlaybookRun, Task
from app.services.delegation import parts_of

# An open task and what it means for who does it. The first one that applies is shown
STATES = {
    "running": "working",
    "ready": "working",
    "needs_help": "needs_help",
    "waiting_approval": "waits_for_you",
    "waiting_children": "with_colleagues",
    "retry_scheduled": "waiting",
    "pending": "comes_next",
}
OPEN = tuple(STATES)


@dataclass(frozen=True)
class MemberNow:
    member_id: uuid.UUID
    # One of STATES, or free, or paused
    state: str
    task: Task | None
    # The colleague who asked for it; None when the owner did, or when it started by itself
    given_by_id: uuid.UUID | None
    waits_for_ids: list[uuid.UUID]
    # How many other open tasks there are
    more: int


@dataclass(frozen=True)
class Handover:
    """Somebody asked a colleague for something and still waits for it."""

    task: Task
    from_id: uuid.UUID
    to_id: uuid.UUID


@dataclass(frozen=True)
class Process:
    """Work that several employees do together."""

    task: Task
    name: str
    # Each part once, in order, as it is now
    steps: list[Task]


@dataclass(frozen=True)
class LiveStatus:
    members: list[MemberNow]
    handovers: list[Handover]
    processes: list[Process]


def live_status(company_id: uuid.UUID) -> LiveStatus:
    team = db.session.scalars(
        scoped(Member, company_id)
        .where(Member.kind == "ai", Member.status != "retired")
        .order_by(Member.sort_order, Member.display_name)
    ).all()
    tasks = _open_tasks(company_id)
    by_id = {task.id: task for task in tasks}
    handovers = [
        Handover(task, by_id[task.parent_id].assignee_id, task.assignee_id)
        for task in tasks
        if task.parent_id in by_id and by_id[task.parent_id].assignee_id
    ]
    return LiveStatus(
        members=[_member_now(member, tasks, handovers) for member in team],
        handovers=handovers,
        processes=_processes(company_id, tasks),
    )


def _open_tasks(company_id: uuid.UUID) -> list[Task]:
    query = scoped(Task, company_id).where(Task.status.in_(OPEN), Task.assignee_id.is_not(None))
    found = db.session.scalars(query)
    # Parts that are handed out together have the same time: who works comes before who waits
    return sorted(found, key=lambda task: (task.created_at, OPEN.index(task.status), task.id))


def _member_now(member: Member, tasks: list[Task], handovers: list[Handover]) -> MemberNow:
    # sorted() keeps the order within one status: the oldest first
    own = sorted(
        (task for task in tasks if task.assignee_id == member.id),
        key=lambda task: OPEN.index(task.status),
    )
    task = own[0] if own else None
    state = STATES[task.status] if task else "free"
    asked = [each for each in handovers if task and each.task.parent_id == task.id]
    return MemberNow(
        member_id=member.id,
        state="paused" if member.status == "paused" else state,
        task=task,
        given_by_id=next((each.from_id for each in handovers if each.task is task), None),
        waits_for_ids=list(dict.fromkeys(each.to_id for each in asked)),
        more=max(len(own) - 1, 0),
    )


def _processes(company_id: uuid.UUID, tasks: list[Task]) -> list[Process]:
    """The open tasks at the top that are a process of ours, or that colleagues help with."""
    top = [task for task in tasks if task.parent_id is None]
    names = _names(company_id, top)
    found = []
    for task in top:
        # In every round a part is asked for again; the last time counts
        steps = {part.input["part"]: part for part in parts_of(company_id, task.id)}
        if steps or task.id in names:
            found.append(Process(task, names.get(task.id, task.title), list(steps.values())))
    return found


def _names(company_id: uuid.UUID, tasks: list[Task]) -> dict[uuid.UUID, str]:
    titles = dict(
        db.session.execute(
            select(PlaybookRun.id, Playbook.definition["title"].astext)
            .join(Playbook, Playbook.id == PlaybookRun.playbook_id)
            .where(PlaybookRun.company_id == company_id)
            .where(PlaybookRun.id.in_({task.playbook_run_id for task in tasks}))
        ).all()
    )
    return {task.id: titles[task.playbook_run_id] for task in tasks if task.playbook_run_id}
