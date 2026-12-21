"""Who asked whom, and what they answered, put together from the saved work (decision D90).

Nothing here is written by an AI and nothing is stored: every line comes from a task, its
result or the owner's decision. The answers are word for word. A question is the fixed
sentence of that kind of work (``TaskKind.asks``).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy import select

from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.task_kinds import get_task_kind, private_kinds
from app.engine.delegation import MAX_DEPTH
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task, TaskDependency
from app.services.work.task_history import finished_time
from app.services.work.tasks import get_task, visible_task

YOU_ASKED = "You asked for this."
BY_ITSELF = "It started by itself."
BY_RULE = "Done without asking you. Your rule allows it."
NO_WORDS = "Done."
# What a colleague says while the work goes on; a reason of its own replaces it
STILL = {
    "pending": "I will start on it next.",
    "ready": "I am working on it.",
    "running": "I am working on it.",
    "waiting_children": "I am waiting for a colleague.",
    "retry_scheduled": "I will try again later.",
    "waiting": "This waits for something to happen.",
    "needs_help": "I need help with this.",
    "failed": "This did not work.",
}
# Lines of the same moment: an answer comes before the next question it sets free
ORDER = ("started", "answered", "asked", "waits", "asked_owner", "owner", "closed", "done")


@dataclass(frozen=True)
class Line:
    key: str
    # One of ORDER, or "stopped"
    kind: str
    at: datetime
    # None for the owner and for the clock
    from_id: uuid.UUID | None
    to_id: uuid.UUID | None
    # None when ``hidden``
    text: str | None
    task_id: uuid.UUID
    # It could name an amount, so only the owner reads it (decision D29)
    hidden: bool = False


@dataclass(frozen=True)
class Conversation:
    task: Task
    member_ids: list[uuid.UUID]
    lines: list[Line] = field(default_factory=list)


def conversation(company_id: uuid.UUID, task_id: uuid.UUID, *, with_money: bool) -> Conversation:
    """The whole talk about a piece of work. A part leads to the task at the top."""
    task = visible_task(company_id, task_id)
    while task.parent_id:
        task = get_task(company_id, task.parent_id)
    return _put_together(company_id, [task], with_money=with_money)[0]


def list_conversations(
    company_id: uuid.UUID,
    *,
    with_money: bool,
    member_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    """Newest first: work in which this employee, or somebody of this room, had a part."""
    query = scoped(Task, company_id).where(
        Task.parent_id.is_(None),
        Task.assignee_id.is_not(None),
        Task.type.not_in(private_kinds()),
    )
    if member_id or department_id:
        query = query.where(Task.id.in_(_tops_of(company_id, member_id, department_id)))
    page = paginate(
        query, [Task.created_at, Task.id], cursor=cursor, limit=limit, newest_first=True
    )
    return Page(_put_together(company_id, page.items, with_money=with_money), page.next_cursor)


def _tops_of(company_id: uuid.UUID, member_id: uuid.UUID | None, department_id: uuid.UUID | None):
    """The tasks at the top above everything these employees did."""
    people = select(Member.id).where(Member.company_id == company_id)
    if member_id:
        people = people.where(Member.id == member_id)
    if department_id:
        people = people.where(Member.department_id == department_id)
    up = (
        select(Task.id, Task.parent_id)
        .where(Task.company_id == company_id, Task.assignee_id.in_(people))
        .cte("up", recursive=True)
    )
    up = up.union(
        select(Task.id, Task.parent_id)
        .join(up, up.c.parent_id == Task.id)
        .where(Task.company_id == company_id)
    )
    return select(up.c.id).where(up.c.parent_id.is_(None))


def _put_together(
    company_id: uuid.UUID, tops: list[Task], *, with_money: bool
) -> list[Conversation]:
    """Read with the same number of queries, however many conversations."""
    top_of = {task.id: task.id for task in tops}
    tasks = {task.id: task for task in tops}
    finished: dict[uuid.UUID, datetime] = {}
    level = list(tasks)
    finished.update(_finished(company_id, level))
    for _ in range(MAX_DEPTH):
        if not level:
            break
        rows = db.session.execute(
            select(Task, finished_time()).where(
                Task.company_id == company_id, Task.parent_id.in_(level)
            )
        ).all()
        for task, when in rows:
            tasks[task.id], finished[task.id] = task, when
            top_of[task.id] = top_of[task.parent_id]
        level = [task.id for task, _ in rows]

    waits_on: dict[uuid.UUID, list[uuid.UUID]] = {}
    for each in db.session.scalars(
        scoped(TaskDependency, company_id).where(TaskDependency.task_id.in_(list(tasks)))
    ):
        waits_on.setdefault(each.task_id, []).append(each.depends_on_id)
    approvals: dict[uuid.UUID, list[Approval]] = {}
    for each in db.session.scalars(
        scoped(Approval, company_id)
        .where(Approval.task_id.in_(list(tasks)))
        .order_by(Approval.round)
    ):
        approvals.setdefault(each.task_id, []).append(each)

    found = []
    for top in tops:
        family = _in_order([task for task in tasks.values() if top_of[task.id] == top.id], waits_on)
        lines = _lines(top, family, tasks, finished, waits_on, approvals, with_money)
        people = [task.assignee_id for task in family if task.assignee_id]
        found.append(Conversation(top, list(dict.fromkeys(people)), lines))
    return found


def _finished(company_id: uuid.UUID, task_ids: list[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    if not task_ids:
        return {}
    rows = db.session.execute(
        select(Task.id, finished_time()).where(Task.company_id == company_id, Task.id.in_(task_ids))
    )
    return dict(rows.all())


def _in_order(family: list[Task], waits_on: dict[uuid.UUID, list[uuid.UUID]]) -> list[Task]:
    """The task at the top first, then the parts as they were handed out."""

    def steps_before(task_id: uuid.UUID, seen: frozenset = frozenset()) -> int:
        earlier = [each for each in waits_on.get(task_id, []) if each not in seen]
        return max((1 + steps_before(each, seen | {task_id}) for each in earlier), default=0)

    return sorted(
        family,
        key=lambda t: (
            t.parent_id is not None,
            t.input.get("round", 1),
            steps_before(t.id),
            t.title,
            t.id,
        ),
    )


def _lines(
    top: Task,
    family: list[Task],
    tasks: dict[uuid.UUID, Task],
    finished: dict[uuid.UUID, datetime],
    waits_on: dict[uuid.UUID, list[uuid.UUID]],
    approvals: dict[uuid.UUID, list[Approval]],
    with_money: bool,
) -> list[Line]:
    lines: list[Line] = []

    def say(kind, task, at, from_id, to_id, text, *, private=False, key=None) -> None:
        hidden = private and not with_money
        lines.append(
            Line(
                key or f"{kind}:{task.id}",
                kind,
                at,
                from_id,
                to_id,
                None if hidden else text,
                task.id,
                hidden,
            )
        )

    say("started", top, top.created_at, None, top.assignee_id, _how_it_began(top))
    for task in family:
        kind = get_task_kind(task.type)
        money = bool(kind and kind.owner_only)
        asked = approvals.get(task.id, [])
        leader = tasks[task.parent_id].assignee_id if task.parent_id in tasks else None

        if task.parent_id:
            before = [each for each in waits_on.get(task.id, []) if each in tasks]
            if any(tasks[each].status != "done" for each in before):
                # Not their turn yet: nothing has been said
                continue
            got_it = max([task.created_at, *(finished[each] for each in before)])
            words = kind.asks if kind and kind.asks else task.title
            say("asked", task, got_it, leader, task.assignee_id, words)
            if task.status == "done":
                words = (task.result or {}).get("headline") or NO_WORDS
                say(
                    "answered",
                    task,
                    finished[task.id],
                    task.assignee_id,
                    leader,
                    words,
                    private=money,
                )
            elif task.status in STILL:
                say(
                    "waits",
                    task,
                    max(task.updated_at, got_it),
                    task.assignee_id,
                    leader,
                    task.status_reason or STILL[task.status],
                    private=money and bool(task.status_reason),
                )

        for approval in asked:
            _decision(say, task, approval)

        if task.parent_id:
            continue
        if task.status == "done":
            words = (task.result or {}).get("headline") or NO_WORDS
            say(
                "done",
                task,
                finished[task.id],
                task.assignee_id,
                None,
                words,
                private=money or bool(asked),
            )
        elif task.status in ("cancelled", "failed", "needs_help", "retry_scheduled"):
            words = task.status_reason or STILL.get(task.status, "This was stopped.")
            # After the owner's "no" the two clocks differ by a moment
            stopped_at = max(task.updated_at, finished[task.id])
            say(
                "waits" if task.status == "retry_scheduled" else "stopped",
                task,
                stopped_at,
                task.assignee_id,
                None,
                words,
                private=money or bool(asked),
            )
    return sorted(lines, key=_position(line.task_id for line in lines))


def _decision(say, task: Task, approval: Approval) -> None:
    """What the owner was asked, and what became of it. Always private."""
    employee = approval.requested_by_id
    key = f"owner:{approval.id}"
    if approval.status == "by_rule":
        at = approval.decided_at
        say("closed", task, at, employee, None, BY_RULE, private=True, key=key)
        return
    say(
        "asked_owner",
        task,
        approval.created_at,
        employee,
        None,
        approval.summary,
        private=True,
        key=f"asked_owner:{approval.id}",
    )
    if approval.status == "pending":
        return
    words = {
        "approved": "Yes.",
        "rejected": f"No. {approval.reason}" if approval.reason else "No.",
        "changed": f"Please change it: {approval.reason}",
    }.get(approval.status)
    kind, text = ("owner", words) if words else ("closed", approval.reason or "Closed.")
    say(kind, task, approval.decided_at, None, employee, text, private=True, key=key)


def _how_it_began(task: Task) -> str:
    if because := task.input.get("because"):
        return because
    return YOU_ASKED if task.created_by_kind == "user" else BY_ITSELF


def _position(task_ids: Iterable[uuid.UUID]):
    """By time, then by the kind of line, then in the order of the parts."""
    part = {task_id: number for number, task_id in enumerate(dict.fromkeys(task_ids))}

    def key(line: Line):
        rank = ORDER.index(line.kind) if line.kind in ORDER else len(ORDER)
        return line.at, rank, part[line.task_id]

    return key
