"""What an AI employee does, may use and when it works, for its profile."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.core.errors import NotFoundError
from app.core.scope import scoped
from app.engine.catalog.employee_spec import EmployeeSpecDoc, TaskType
from app.engine.tools.registry import Action, get_action, get_tool
from app.extensions import db
from app.models.org import Member
from app.models.work import Trigger
from app.services.work.policies import asks_first
from app.services.work.tasks import current_spec


@dataclass(frozen=True)
class WorkTime:
    label: str
    # None for work that starts when something happens
    next_run_at: datetime | None


@dataclass(frozen=True)
class Profile:
    """``mission`` and the lists are empty for someone without a job description."""

    member: Member
    can_work: bool
    mission: str | None
    responsibilities: list[str]
    out_of_scope: list[str]
    may_use: list[str]
    work: list[TaskType]
    works_when: list[WorkTime]
    # The practice run and the end of the probation, for somebody who was hired
    probation: dict[str, Any] | None = None


def get_member(company_id: uuid.UUID, member_id: uuid.UUID) -> Member:
    member = db.session.scalar(scoped(Member, company_id).where(Member.id == member_id))
    if member is None:
        raise NotFoundError("We could not find that employee.", code="member_not_found")
    return member


def get_profile(company_id: uuid.UUID, member_id: uuid.UUID) -> Profile:
    member = get_member(company_id, member_id)
    row = current_spec(member)
    if row is None:
        return Profile(member, False, None, [], [], [], [], [])
    spec = EmployeeSpecDoc.model_validate(row.spec)
    actions = [get_action(name) for name in spec.tools]
    tools = [get_tool(name) for name in spec.tools]
    return Profile(
        member=member,
        can_work=True,
        mission=spec.mission,
        responsibilities=spec.responsibilities,
        out_of_scope=spec.out_of_scope,
        may_use=[
            tool.allows if tool else _may_do(member, action)
            for tool, action in zip(tools, actions, strict=True)
            if tool or action
        ],
        work=spec.task_types,
        works_when=works_when(company_id).get(member_id, []),
        probation=row.probation_report,
    )


def _may_do(member: Member, action: Action) -> str:
    if asks_first(member, action):
        return action.allows
    # Staff read this too, so the amount stands only where the owner chose it (decision D29)
    return f"{action.label or action.allows}, without asking first as far as the owner allows it"


def works_when(company_id: uuid.UUID) -> dict[uuid.UUID, list[WorkTime]]:
    """When everybody works, read from the rules that really start work, not from the job
    descriptions. Planned times come first, then the work that waits for something."""
    rules = db.session.scalars(
        scoped(Trigger, company_id)
        .where(Trigger.enabled)
        .order_by(Trigger.kind.desc(), Trigger.next_run_at, Trigger.key)
    )
    found: dict[uuid.UUID, list[WorkTime]] = {}
    for rule in rules:
        if member_id := rule.target.get("member_id"):
            times = found.setdefault(uuid.UUID(member_id), [])
            times.append(WorkTime(rule.target["label"], rule.next_run_at))
    return found
