"""The desk of an employee (sprint 26): what it was given, what it reported, what it passed on.

Read only. Every line is made from a saved row (a task or a request to the owner); nothing is
invented (D115).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.core.scope import scoped
from app.core.task_kinds import private_kinds
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from app.services.company import people_work

MOST_TASKS = 40


@dataclass(frozen=True)
class Line:
    at: datetime
    # given, reported, stuck, asked, passed or answered
    kind: str
    who: str
    text: str
    task_id: uuid.UUID


def may_open(company_id: uuid.UUID, user_id: int, role: str, member: Member) -> bool:
    """The owner; a person their own desk; and somebody above in the chart."""
    if role == "owner" or (member.user_id is not None and member.user_id == user_id):
        return True
    return people_work.is_above(company_id, user_id, member)


def staff_members(company_id: uuid.UUID, user_id: int) -> set[uuid.UUID]:
    """The members whose work a staff login may see (S32-04): themselves, their own department,
    everybody below them in the chart, and the leadership that has no department (the CEO).
    Never another department's work."""
    members = list(db.session.scalars(scoped(Member, company_id)))
    mine = next((m for m in members if m.user_id == user_id), None)
    # The leadership with no department, and the head of the company (the CEO), are everybody's
    seen = {m.id for m in members if m.department_id is None or m.reports_to_id is None}
    if mine is None:
        return seen
    seen.add(mine.id)
    seen |= {m.id for m in members if mine.department_id and m.department_id == mine.department_id}
    chain = {mine.id}
    grew = True
    while grew:
        below = {m.id for m in members if m.reports_to_id in chain} - chain
        chain |= below
        grew = bool(below)
    return seen | chain


def _names(company_id: uuid.UUID) -> dict[uuid.UUID, str]:
    return {m.id: m.display_name for m in db.session.scalars(scoped(Member, company_id))}


def _tasks(company_id: uuid.UUID, member_id: uuid.UUID) -> list[Task]:
    query = (
        scoped(Task, company_id)
        .where(Task.assignee_id == member_id, Task.type.not_in(private_kinds()))
        .order_by(Task.created_at.desc(), Task.id)
        .limit(MOST_TASKS)
    )
    return list(db.session.scalars(query))


def _outcome(task: Task, who: str, done: str, hidden: Callable[[Task], bool]) -> Line | None:
    if hidden(task):
        return None
    if task.status == "done":
        note = people_work.last_note(task)
        text = (task.result or {}).get("headline") or (note or {}).get("text") or task.title
        return Line(task.updated_at, done, who, text, task.id)
    if task.status in ("needs_help", "failed") and task.status_reason:
        return Line(task.updated_at, "stuck", who, task.status_reason, task.id)
    return None


def up(
    company_id: uuid.UUID,
    member: Member,
    *,
    hidden: Callable[[Task], bool],
    with_requests: bool,
) -> list[Line]:
    """What the employee was given, what it reported, where it got stuck, what it asked."""
    names = _names(company_id)
    tasks = _tasks(company_id, member.id)
    parents = {
        each.id: each
        for each in db.session.scalars(
            scoped(Task, company_id).where(Task.id.in_([t.parent_id for t in tasks if t.parent_id]))
        )
    }
    lines = []
    for task in tasks:
        parent = parents.get(task.parent_id)
        giver = names.get(parent.assignee_id, "") if parent else (task.input.get("because") or "")
        lines.append(Line(task.created_at, "given", giver, task.title, task.id))
        outcome = _outcome(task, member.display_name, "reported", hidden)
        if outcome:
            lines.append(outcome)
    if with_requests and tasks:
        requests = db.session.scalars(
            scoped(Approval, company_id).where(
                Approval.requested_by_id == member.id, Approval.task_id.in_([t.id for t in tasks])
            )
        )
        lines += [
            Line(each.created_at, "asked", member.display_name, each.summary, each.task_id)
            for each in requests
        ]
    return sorted(lines, key=lambda line: line.at, reverse=True)


def down(company_id: uuid.UUID, member: Member, *, hidden: Callable[[Task], bool]) -> list[Line]:
    """The work it passed on to others, and their answers."""
    names = _names(company_id)
    mine = [task.id for task in _tasks(company_id, member.id)]
    if not mine:
        return []
    parts = db.session.scalars(
        scoped(Task, company_id).where(
            Task.parent_id.in_(mine),
            Task.assignee_id != member.id,
            Task.type.not_in(private_kinds()),
        )
    )
    lines = []
    for part in parts:
        who = names.get(part.assignee_id, "")
        lines.append(Line(part.created_at, "passed", who, part.title, part.id))
        outcome = _outcome(part, who, "answered", hidden)
        if outcome:
            lines.append(outcome)
    return sorted(lines, key=lambda line: line.at, reverse=True)
