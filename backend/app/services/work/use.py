"""What the AI did in a company, for its owner (sprint 23).

Everything is added up from rows that exist anyway: every model call is a step of a run, and
while credits are on every paid piece of work is an entry in the book of credits. Days and
months are those of the company's own clock. No dollar amount leaves this file (D134).
"""

from __future__ import annotations

import calendar
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.core.scope import scoped
from app.core.transaction import read_only
from app.extensions import db
from app.models.company import Company, Membership
from app.models.credits import CreditEntry
from app.models.org import Department, Member
from app.models.work import Run, RunStep, Task
from app.services.company.companies import get_company, today_in
from app.services.work import credits

SPENT = ("booked", "given_back")


@dataclass
class Sum:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    credits: int = 0

    def add(self, tokens_in: int, tokens_out: int) -> None:
        self.calls += 1
        self.tokens_in += tokens_in
        self.tokens_out += tokens_out

    def out(self) -> dict[str, int]:
        return {
            "calls": self.calls,
            "tokens": self.tokens_in + self.tokens_out,
            "credits": self.credits,
        }


def midnight(company: Company, day: date) -> datetime:
    return datetime.combine(day, time.min, ZoneInfo(company.timezone))


def company_use(company_id: uuid.UUID, days: int = 30, today: date | None = None) -> dict[str, Any]:
    with read_only():
        company = get_company(company_id)
        today = today or today_in(company)
        zone = ZoneInfo(company.timezone)
        month_start = today.replace(day=1)
        first = today - timedelta(days=days - 1)
        since = midnight(company, min(first, month_start))
        until = midnight(company, today + timedelta(days=1))

        steps = db.session.execute(
            select(
                RunStep.created_at,
                RunStep.tokens_in,
                RunStep.tokens_out,
                RunStep.tier,
                Run.member_id,
                Task.assignee_id,
                Task.type,
                Task.title,
            )
            .join(Run, Run.id == RunStep.run_id)
            .join(Task, Task.id == Run.task_id)
            .where(
                RunStep.company_id == company_id,
                RunStep.kind == "model",
                RunStep.created_at >= since,
                RunStep.created_at < until,
            )
            .order_by(RunStep.created_at)
        ).all()
        members = {each.id: each for each in db.session.scalars(scoped(Member, company_id))}
        departments = {
            each.id: each.name for each in db.session.scalars(scoped(Department, company_id))
        }

        month, today_sum = Sum(), Sum()
        by_day = {first + timedelta(days=n): Sum() for n in range(days)}
        by_member: dict[uuid.UUID | None, Sum] = defaultdict(Sum)
        by_level: dict[str, Sum] = defaultdict(Sum)
        by_kind: dict[str, Sum] = defaultdict(Sum)
        titles: dict[str, str] = {}
        for step in steps:
            day = step.created_at.astimezone(zone).date()
            tokens = (step.tokens_in, step.tokens_out)
            if day in by_day:
                by_day[day].add(*tokens)
            if day < month_start:
                continue
            who = step.member_id or step.assignee_id
            member = members.get(who)
            level = (member.model_level if member else None) or step.tier or "normal"
            for found in (month, by_member[who], by_level[level], by_kind[step.type]):
                found.add(*tokens)
            if day == today:
                today_sum.add(*tokens)
            titles[step.type] = step.title

        credits_on = credits.is_on()
        if credits_on:
            booked = db.session.execute(
                select(CreditEntry.credits, CreditEntry.created_at, Task.assignee_id, Task.type)
                .join(Task, Task.id == CreditEntry.task_id)
                .where(
                    CreditEntry.company_id == company_id,
                    CreditEntry.kind.in_(SPENT),
                    CreditEntry.created_at >= since,
                    CreditEntry.created_at < until,
                )
            ).all()
            for entry in booked:
                day = entry.created_at.astimezone(zone).date()
                used = -entry.credits
                if day in by_day:
                    by_day[day].credits += used
                if day < month_start:
                    continue
                month.credits += used
                by_member[entry.assignee_id].credits += used
                by_kind[entry.type].credits += used
                member = members.get(entry.assignee_id)
                by_level[(member.model_level if member else None) or "normal"].credits += used
                if day == today:
                    today_sum.credits += used

        by_department: dict[uuid.UUID | None, Sum] = defaultdict(Sum)
        people = []
        for who, found in by_member.items():
            member = members.get(who)
            department = member.department_id if member else None
            total = by_department[department]
            total.calls += found.calls
            total.tokens_in += found.tokens_in
            total.tokens_out += found.tokens_out
            total.credits += found.credits
            people.append(
                {
                    "member_id": who,
                    "name": member.display_name if member else "The company",
                    "title": member.title if member else "",
                    "kind": member.kind if member else "ai",
                    "department": departments.get(department),
                    **found.out(),
                }
            )

        length = calendar.monthrange(today.year, today.month)[1]
        so_far = month.credits if credits_on else month.calls
        return {
            "credits_on": credits_on,
            "today": today_sum.out(),
            "month": month.out(),
            "forecast": round(so_far / today.day * length),
            "by_day": [{"day": day, **found.out()} for day, found in by_day.items()],
            "by_member": _most_first(people),
            "by_department": _most_first(
                {"name": departments.get(key) or "No department", **found.out()}
                for key, found in by_department.items()
            ),
            "by_level": _most_first(
                {"name": key, **found.out()} for key, found in by_level.items()
            ),
            "by_kind": _most_first(
                {"name": titles.get(key) or key, **found.out()} for key, found in by_kind.items()
            ),
        }


def _most_first(rows: Any) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda row: (-row["credits"], -row["calls"], str(row.get("name"))))


def login_use(user_id: int) -> dict[str, Any]:
    """This month, for all companies this login owns, each on its own clock."""
    companies = db.session.scalars(
        select(Company)
        .join(Membership, Membership.company_id == Company.id)
        .where(
            Membership.user_id == user_id,
            Membership.role == "owner",
            Company.archived_at.is_(None),
            Company.draft.is_(False),
        )
    ).all()
    credits_on = credits.is_on()
    calls = used = 0
    for company in companies:
        since = midnight(company, today_in(company).replace(day=1))
        calls += db.session.scalar(
            select(func.count())
            .select_from(RunStep)
            .where(
                RunStep.company_id == company.id,
                RunStep.kind == "model",
                RunStep.created_at >= since,
            )
        )
        if credits_on:
            used -= db.session.scalar(
                select(func.coalesce(func.sum(CreditEntry.credits), 0)).where(
                    CreditEntry.company_id == company.id,
                    CreditEntry.kind.in_(SPENT),
                    CreditEntry.created_at >= since,
                )
            )
    return {"credits_on": credits_on, "calls": calls, "credits": used}
