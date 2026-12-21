"""What everybody is doing now, read from the tasks: nothing is kept twice (design-v3 section 11).

People have no status here: the app does not know what they are doing.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import aliased

from app.core.scope import scoped
from app.core.task_kinds import private_kinds
from app.engine.delegation import parts_of
from app.extensions import db
from app.models.org import Member
from app.models.work import Task, Workflow, WorkflowRun
from app.services.accounts.profile import WorkTime, works_when
from app.services.company.companies import get_company
from app.services.talk.overview import RoomNumber, room_numbers
from app.services.work.task_history import finished_time
from app.services.work.tasks import now_utc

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
# "Worked together" in the office looks this far back
TOGETHER = timedelta(days=30)
# A hand-over this fresh is still shown moving
MOMENT = timedelta(minutes=2)


@dataclass(frozen=True)
class LastWork:
    """The newest work this employee finished."""

    task: Task
    finished_at: datetime


@dataclass(frozen=True)
class NextWork:
    label: str
    # None for work that starts when something happens
    starts_at: datetime | None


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
    last: LastWork | None
    next: NextWork | None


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
class Pair:
    """Two employees who did work together lately, and how often."""

    a_id: uuid.UUID
    b_id: uuid.UUID
    times: int


@dataclass(frozen=True)
class RecentHandover:
    """Something that went from one desk to another a moment ago."""

    task: Task
    from_id: uuid.UUID
    to_id: uuid.UUID
    at: datetime
    # "asked" or "answered"
    what: str


@dataclass(frozen=True)
class LiveStatus:
    members: list[MemberNow]
    handovers: list[Handover]
    processes: list[Process]
    rooms: list[RoomNumber]
    worked_together: list[Pair]
    recent: list[RecentHandover]


def people_now(company_id: uuid.UUID) -> list[tuple[uuid.UUID, int, int]]:
    """For each person with open work: who, how many to do, how many handed in."""
    rows = db.session.execute(
        select(Task.assignee_id, Task.status, func.count())
        .where(
            Task.company_id == company_id,
            Task.type == "person.work",
            Task.status.in_(("given", "started", "sent_back", "handed_in")),
        )
        .group_by(Task.assignee_id, Task.status)
    ).all()
    counts: dict[uuid.UUID, list[int]] = {}
    for member_id, status, number in rows:
        found = counts.setdefault(member_id, [0, 0])
        found[1 if status == "handed_in" else 0] += number
    return [(member_id, todo, handed) for member_id, (todo, handed) in counts.items()]


def live_status(company_id: uuid.UUID, *, with_money: bool) -> LiveStatus:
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
    last = _last_work(company_id)
    planned = works_when(company_id)
    now = now_utc()
    return LiveStatus(
        members=[_member_now(member, tasks, handovers, last, planned) for member in team],
        handovers=handovers,
        processes=_processes(company_id, tasks),
        rooms=room_numbers(get_company(company_id), with_money=with_money),
        worked_together=_worked_together(company_id, since=now - TOGETHER),
        recent=_recent(company_id, since=now - MOMENT),
    )


def _last_work(company_id: uuid.UUID) -> dict[uuid.UUID, LastWork]:
    at = finished_time()
    rows = db.session.execute(
        select(Task, at)
        .where(Task.company_id == company_id, Task.status == "done")
        .where(Task.assignee_id.is_not(None), Task.type.not_in(private_kinds()))
        .ext(distinct_on(Task.assignee_id))
        .order_by(Task.assignee_id, at.desc(), Task.id)
    )
    return {task.assignee_id: LastWork(task, when) for task, when in rows}


def _worked_together(company_id: uuid.UUID, *, since: datetime) -> list[Pair]:
    parent = aliased(Task)
    rows = db.session.execute(
        select(parent.assignee_id, Task.assignee_id, func.count())
        .join(parent, parent.id == Task.parent_id)
        .where(Task.company_id == company_id, parent.company_id == company_id)
        .where(Task.created_at >= since)
        .where(parent.assignee_id.is_not(None), Task.assignee_id.is_not(None))
        .group_by(parent.assignee_id, Task.assignee_id)
    )
    pairs: dict[tuple[uuid.UUID, uuid.UUID], int] = {}
    for one, other, times in rows:
        if one != other:
            key = tuple(sorted((one, other)))
            pairs[key] = pairs.get(key, 0) + times
    return [Pair(a, b, times) for (a, b), times in sorted(pairs.items())]


def _recent(company_id: uuid.UUID, *, since: datetime) -> list[RecentHandover]:
    """Also what began and ended between two looks of a page."""
    parent = aliased(Task)
    at = finished_time()
    rows = db.session.execute(
        select(Task, parent.assignee_id, at)
        .join(parent, parent.id == Task.parent_id)
        .where(Task.company_id == company_id, parent.company_id == company_id)
        .where(parent.assignee_id.is_not(None), Task.assignee_id.is_not(None))
        .where(or_(Task.created_at >= since, and_(Task.status == "done", at >= since)))
    )
    found = []
    for task, leader_id, finished in rows:
        if task.created_at >= since:
            found.append(
                RecentHandover(task, leader_id, task.assignee_id, task.created_at, "asked")
            )
        if task.status == "done" and finished >= since:
            found.append(RecentHandover(task, task.assignee_id, leader_id, finished, "answered"))
    return sorted(found, key=lambda each: (each.at, each.what, each.task.id))


def _open_tasks(company_id: uuid.UUID) -> list[Task]:
    query = scoped(Task, company_id).where(
        Task.status.in_(OPEN), Task.assignee_id.is_not(None), Task.type.not_in(private_kinds())
    )
    found = db.session.scalars(query)
    # Parts that are handed out together have the same time: who works comes before who waits
    return sorted(found, key=lambda task: (task.created_at, OPEN.index(task.status), task.id))


def _member_now(
    member: Member,
    tasks: list[Task],
    handovers: list[Handover],
    last: dict[uuid.UUID, LastWork],
    planned: dict[uuid.UUID, list[WorkTime]],
) -> MemberNow:
    # sorted() keeps the order within one status: the oldest first
    own = sorted(
        (task for task in tasks if task.assignee_id == member.id),
        key=lambda task: OPEN.index(task.status),
    )
    task = own[0] if own else None
    state = STATES[task.status] if task else "free"
    if member.current_spec_id is None and task is None:
        # "Free" would promise work that this employee cannot do
        state = "no_job"
    times = planned.get(member.id, [])
    upcoming = next((each for each in times if each.next_run_at), times[0] if times else None)
    if member.status == "paused" or state == "no_job":
        upcoming = None
    asked = [each for each in handovers if task and each.task.parent_id == task.id]
    return MemberNow(
        member_id=member.id,
        state="paused" if member.status == "paused" else state,
        task=task,
        given_by_id=next((each.from_id for each in handovers if each.task is task), None),
        waits_for_ids=list(dict.fromkeys(each.to_id for each in asked)),
        more=max(len(own) - 1, 0),
        last=last.get(member.id),
        next=NextWork(upcoming.label, upcoming.next_run_at) if upcoming else None,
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
            select(WorkflowRun.id, Workflow.definition["title"].astext)
            .join(Workflow, Workflow.id == WorkflowRun.workflow_id)
            .where(WorkflowRun.company_id == company_id)
            .where(WorkflowRun.id.in_({task.workflow_run_id for task in tasks}))
        ).all()
    )
    return {task.id: titles[task.workflow_run_id] for task in tasks if task.workflow_run_id}
