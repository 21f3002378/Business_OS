"""Hiring: from what the owner chose to a job description, and the new employee itself.

Everything the employee may see, do and must not do is copied from the list of work that can
be hired for (``job_offers``). A model only chose from that list (decision D46).
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.employee_spec import EmployeeSpecDoc, Schedule
from app.engine.packs import enabled_packs
from app.engine.tools.registry import get_action, get_tool
from app.extensions import db
from app.models.company import Company
from app.models.org import AT_WORK, Department, Member
from app.models.work import Task
from app.models.workforce import EmployeeSpec
from app.services.company.companies import get_company, origin_for, today_in
from app.services.company.job_offers import JobOffer, WorkTime, hiring_data, offers_for
from app.services.company.specs import install_spec, with_limits
from app.services.work import tasks

HIRE = "org.hire"
CRON_DAYS = {
    "sunday": 0,
    "monday": 1,
    "tuesday": 2,
    "wednesday": 3,
    "thursday": 4,
    "friday": 5,
    "saturday": 6,
}
HIRED_BY = "hire:"
FIRST_DAY = "First day of work"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ChosenWork(_Strict):
    key: str
    time: WorkTime


class Choice(_Strict):
    """What the owner wants, after the model read it and code checked it."""

    work: list[ChosenWork] = Field(min_length=1)
    title: str
    purpose: str
    # Only if the owner gave one; otherwise code takes the next free name
    name: str | None = None
    department: str | None = None
    # Wishes that no work in the list covers, in the owner's words
    cannot: list[str] = Field(default_factory=list)


class HireIn(_Strict):
    """Exactly the employee the owner read about."""

    name: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=1, max_length=120)
    department_id: uuid.UUID | None
    reports_to_id: uuid.UUID
    job: EmployeeSpecDoc
    # What the practice run found, kept with the job description
    practice: list[dict[str, Any]] = Field(default_factory=list)


@dataclass(frozen=True)
class Plan:
    """The new employee as it would join the team today."""

    name: str
    title: str
    department: Department | None
    manager: Member
    job: EmployeeSpecDoc


# --- Asking for someone -------------------------------------------------------------------


def who_hires(company_id: uuid.UUID) -> Member | None:
    """The head of the company, if hiring is part of its job."""
    head = db.session.scalar(scoped(Member, company_id).where(Member.reports_to_id.is_(None)))
    spec = tasks.current_spec(head) if head else None
    can = spec and EmployeeSpecDoc.model_validate(spec.spec).task_type(HIRE)
    return head if can else None


def ask_to_hire(company_id: uuid.UUID, wish: str, *, actor: Actor) -> tuple[Task, bool]:
    """Give the head of the company the owner's sentence. The same sentence again, while it is
    still open, gives the task that is already there."""
    wish = " ".join(wish.split())
    with transaction():
        head = who_hires(company_id)
        if head is None:
            raise AppError(
                "Nobody in this company can hire yet. It was made before hiring existed.",
                code="cannot_hire",
                status=409,
            )
        # Two quick clicks: the second one waits here and finds the task of the first
        db.session.scalar(select(Member.id).where(Member.id == head.id).with_for_update())
        same = db.session.scalar(
            scoped(Task, company_id).where(
                Task.type == HIRE,
                Task.input["wish"].astext == wish,
                Task.status.not_in((*tasks.FINISHED, "needs_help")),
            )
        )
        if same:
            return same, False
        title = tasks.spec_doc(head).task_type(HIRE).title
        return tasks.create_task(
            company_id, type=HIRE, title=title, member=head, actor=actor, input={"wish": wish}
        )


# --- From a choice to a job description ---------------------------------------------------


def company_offers(company_id: uuid.UUID) -> dict[str, JobOffer]:
    return {offer.key: offer for offer in offers_for(set(enabled_packs(company_id)))}


def plan_hire(company_id: uuid.UUID, choice: Choice) -> Plan:
    """The same choice gives another name or role key when somebody took them by now."""
    offers = company_offers(company_id)
    chosen = [(offers[work.key], work.time) for work in choice.work if work.key in offers]
    if not chosen:
        raise AppError("Nobody can be hired for this work any more.", code="changed", status=409)
    everybody = list(db.session.scalars(scoped(Member, company_id)))
    department = _department(company_id, choice, chosen[0][0])
    job = EmployeeSpecDoc(
        role=_free_role(choice.title, everybody),
        version=1,
        mission=choice.purpose,
        responsibilities=_all(offer.responsibilities for offer, _ in chosen),
        out_of_scope=_all(offer.out_of_scope for offer, _ in chosen),
        tools=_all(offer.tools for offer, _ in chosen),
        task_types=[offer.task_type for offer, _ in chosen],
        schedules=[
            Schedule(key=offer.key, label=in_words(time), cron=cron_of(time), task_type=offer.kind)
            for offer, time in chosen
        ],
    )
    return Plan(
        name=_free_name(choice.name, everybody),
        title=choice.title,
        department=department,
        manager=_manager(department, everybody),
        # The owner sees the limits of the company on the request too
        job=with_limits(job, get_company(company_id)),
    )


def cron_of(time: WorkTime) -> str:
    day = {
        "day": "* * *",
        "weekday": "* * 1-5",
        "week": f"* * {CRON_DAYS.get(time.weekday)}",
        "month": f"{time.day_of_month} * *",
    }[time.every]
    return f"0 {time.hour} {day}"


def in_words(time: WorkTime) -> str:
    when = {
        "day": "Every day",
        "weekday": "Monday to Friday",
        "week": f"Every {(time.weekday or '').capitalize()}",
        "month": f"On the {_ordinal(time.day_of_month or 1)} of every month",
    }[time.every]
    return f"{when} at {time.hour}:00"


def _ordinal(day: int) -> str:
    ending = "th" if 10 < day < 14 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    return f"{day}{ending}"


def _all(lists: Any) -> list[str]:
    """Every line once, in order."""
    return list(dict.fromkeys(line for lines in lists for line in lines))


def _department(company_id: uuid.UUID, choice: Choice, first: JobOffer) -> Department | None:
    found = {row.key: row for row in db.session.scalars(scoped(Department, company_id))}
    return found.get(choice.department or first.department)


def _manager(department: Department | None, everybody: list[Member]) -> Member:
    """Whoever leads the department, else the head. Somebody hired later leads nobody."""
    head = next(member for member in everybody if member.reports_to_id is None)
    hired = set(
        db.session.scalars(
            select(EmployeeSpec.member_id).where(
                EmployeeSpec.company_id == head.company_id,
                EmployeeSpec.created_by.startswith(HIRED_BY),
            )
        )
    )
    leads = [
        member
        for member in everybody
        if department
        and member.department_id == department.id
        and member.reports_to_id == head.id
        and member.status != "retired"
        and member.id not in hired
    ]
    return min(leads, key=lambda member: member.sort_order, default=head)


def _free_name(wanted: str | None, everybody: list[Member]) -> str:
    """Nobody gets the name of somebody who is, or was, in the team."""
    taken = {member.display_name.casefold() for member in everybody}
    names = [*([wanted] if wanted else []), *hiring_data().names]
    free = next((name for name in names if name.casefold() not in taken), None)
    return free or f"{names[0]} {len(everybody)}"


def _free_role(title: str, everybody: list[Member]) -> str:
    """Keys of schedules are built from it, so it is never used a second time."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "_", plain).strip("_")[:50]
    if not base or not base[0].isalpha():
        base = "employee"
    taken = {member.role_key for member in everybody}
    number = 1
    while (role := base if number == 1 else f"{base}_{number}") in taken:
        number += 1
    return role


def who_does_it_already(company_id: uuid.UUID, choice: Choice) -> list[str]:
    """ "Isha (Inventory Manager) already does this: Stock report. Every Monday at 8:00." """
    offers = company_offers(company_id)
    kinds = {offers[work.key].kind for work in choice.work if work.key in offers}
    found = []
    team = scoped(Member, company_id).where(Member.status.in_(AT_WORK), Member.kind == "ai")
    for member in db.session.scalars(team.order_by(Member.sort_order)):
        spec = tasks.spec_doc(member)
        for work in spec.task_types if spec else []:
            if work.key in kinds:
                when = [rule.label for rule in spec.schedules if rule.task_type == work.key]
                says = f"{member.display_name} ({member.title}) already does this: {work.title}."
                found.append(" ".join([says, *(f"{label}." for label in when)]))
    return found


# --- The job description as the owner reads it --------------------------------------------


def describe_plan(plan: Plan) -> dict[str, Any]:
    tools = [get_tool(name) for name in plan.job.tools]
    actions = [get_action(name) for name in plan.job.tools]
    return {
        "name": plan.name,
        "title": plan.title,
        "purpose": plan.job.mission,
        "responsibilities": plan.job.responsibilities,
        "out_of_scope": plan.job.out_of_scope,
        "may_see": [tool.allows for tool in tools if tool],
        "must_ask": [action.allows for action in actions if action],
        "work": [
            {
                "title": work.title,
                "when": next(r.label for r in plan.job.schedules if r.task_type == work.key),
            }
            for work in plan.job.task_types
        ],
        "department": plan.department.name if plan.department else None,
        "reports_to": f"{plan.manager.display_name} ({plan.manager.title})",
    }


# --- The action ---------------------------------------------------------------------------


def check_hire(company_id: uuid.UUID, wanted: HireIn) -> None:
    """Raise when the employee on the card could not join like this any more."""

    def changed(message: str) -> AppError:
        return AppError(message, code="changed", status=409)

    by_kind = {offer.kind: offer for offer in company_offers(company_id).values()}
    offers = [by_kind.get(work.key) for work in wanted.job.task_types]
    if not all(offers):
        raise changed("This work is not offered any more.")
    if not set(wanted.job.tools) <= {tool for offer in offers for tool in offer.tools}:
        raise AppError("Nobody can be hired with these powers.", code="not_allowed", status=403)

    everybody = {member.id: member for member in db.session.scalars(scoped(Member, company_id))}
    if wanted.name.casefold() in {each.display_name.casefold() for each in everybody.values()}:
        raise changed(f"There is a {wanted.name} in the team by now.")
    if wanted.job.role in {member.role_key for member in everybody.values()}:
        raise changed("Somebody with the same title joined the team by now.")
    manager = everybody.get(wanted.reports_to_id)
    if manager is None or manager.status == "retired":
        raise changed("The manager of the new employee is not in the team any more.")
    if wanted.department_id:
        _check_department(company_id, wanted.department_id)


def _check_department(company_id: uuid.UUID, department_id: uuid.UUID) -> None:
    query = scoped(Department, company_id).where(Department.id == department_id)
    if db.session.scalar(query) is None:
        raise NotFoundError("We could not find that department.", code="department_not_found")


def hire(company_id: uuid.UUID, wanted: HireIn, actor: Actor) -> dict[str, Any]:
    """The employee, the job description, the schedules and the first work, all together."""
    with transaction():
        # One after the other: two new employees must not get the same name or role
        company = db.session.scalars(
            select(Company)
            .where(Company.id == company_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        check_hire(company_id, wanted)
        origin = origin_for(company, actor)
        last = db.session.scalar(
            select(func.max(Member.sort_order)).where(Member.company_id == company_id)
        )
        member = Member(
            id=uuid.uuid4(),
            company_id=company_id,
            kind="ai",
            role_key=wanted.job.role,
            display_name=wanted.name,
            title=wanted.title,
            department_id=wanted.department_id,
            reports_to_id=wanted.reports_to_id,
            status="probation",
            sort_order=(last or 0) + 1,
            data_origin=origin,
        )
        db.session.add(member)
        db.session.flush()
        today = today_in(get_company(company_id)).isoformat()
        install_spec(
            company,
            member,
            wanted.job,
            actor=actor,
            data_origin=origin,
            created_by=f"{HIRED_BY}{wanted.job.role}",
            probation_report={"started_on": today, "practice": wanted.practice},
        )
        for work in wanted.job.task_types:
            tasks.create_task(
                company_id,
                type=work.key,
                title=work.title,
                member=member,
                actor=actor,
                input={"because": FIRST_DAY},
            )
        details = {"member_id": member.id, "name": member.display_name, "title": member.title}
        audit(
            company_id,
            "employee.hired",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details=details | {"work": [work.key for work in wanted.job.task_types]},
        )
        emit_event(company_id, "employee.hired", details)
    return {
        "headline": f"{wanted.name} joined the team as {wanted.title}, on probation.",
        "member_id": str(member.id),
    }
