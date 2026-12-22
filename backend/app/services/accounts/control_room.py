"""The numbers of the control room (sprint 13).

**This is the only file that may count over all companies** (the one exception from "every
query belongs to one company", D105-D109, plan/conventions.md). It may read: names of companies,
the kind of business, dates, counts, tokens, cost, credits and the e-mail of a login. It never
reads a text, a customer, a stock count or an amount of a business.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import Date, cast, func, select

from app.extensions import db
from app.models.auth import User
from app.models.company import Company, Membership
from app.models.credits import CreditEntry, CreditRequest, Wallet
from app.models.invitation import Invitation
from app.models.org import Department, Member
from app.models.work import Run, RunStep, Task
from app.services.accounts import owner_logins
from app.services.work import credits, owner_limits
from app.services.work.tasks import now_utc

MODEL = "model"


def _day_start(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=now_utc().tzinfo)


def _calls(since: datetime):
    return (
        func.count(RunStep.id),
        func.coalesce(func.sum(RunStep.tokens_in + RunStep.tokens_out), 0),
        func.coalesce(func.sum(RunStep.cost_micros), 0),
    ), (RunStep.kind == MODEL, RunStep.created_at >= since)


@dataclass(frozen=True)
class Use:
    calls: int
    tokens: int
    cost_micros: int


def _use(since: datetime, *where) -> Use:
    columns, base = _calls(since)
    row = db.session.execute(select(*columns).where(*base, *where)).one()
    return Use(int(row[0]), int(row[1]), int(row[2]))


def everything(day: date | None = None) -> dict:
    day = day or now_utc().date()
    today, month = _day_start(day), _day_start(day.replace(day=1))
    real = (Company.draft.is_(False),)
    count = lambda *where: db.session.scalar(  # noqa: E731
        select(func.count()).select_from(Company).where(*real, *where)
    )
    by_status = dict(
        db.session.execute(
            select(Task.status, func.count()).where(Task.updated_at >= today).group_by(Task.status)
        ).all()
    )
    waiting = db.session.scalar(
        select(func.count()).select_from(Task).where(Task.status == credits.WAITING)
    )
    day_use, month_use = _use(today), _use(month)
    return {
        "day": day.isoformat(),
        "logins": db.session.scalar(select(func.count()).select_from(User)),
        "owners": db.session.scalar(
            select(func.count(func.distinct(Membership.user_id))).where(Membership.role == "owner")
        ),
        "companies": {
            "real": count(Company.is_sample.is_(False), Company.archived_at.is_(None)),
            "sample": count(Company.is_sample.is_(True), Company.archived_at.is_(None)),
            "archived": count(Company.archived_at.is_not(None)),
            "drafts": db.session.scalar(
                select(func.count()).select_from(Company).where(Company.draft.is_(True))
            ),
        },
        "ai_employees": db.session.scalar(
            select(func.count())
            .select_from(Member)
            .where(Member.kind == "ai", Member.status != "retired")
        ),
        "people": db.session.scalar(
            select(func.count())
            .select_from(Member)
            .where(Member.kind == "human", Member.status != "retired")
        ),
        "work_today": {
            "done": by_status.get("done", 0),
            "failed": by_status.get("failed", 0) + by_status.get("needs_help", 0),
            "waiting_for_credits": waiting,
        },
        "today": day_use.__dict__,
        "this_month": month_use.__dict__,
    }


def by_day(days: int = 30, today: date | None = None) -> list[dict]:
    today = today or now_utc().date()
    first = today - timedelta(days=days - 1)
    # A day is a day in UTC, as everywhere here, whatever time zone the database session has
    day = cast(func.timezone("UTC", RunStep.created_at), Date)
    rows = db.session.execute(
        select(
            day,
            func.count(RunStep.id),
            func.coalesce(func.sum(RunStep.tokens_in + RunStep.tokens_out), 0),
            func.coalesce(func.sum(RunStep.cost_micros), 0),
        )
        .where(RunStep.kind == MODEL, RunStep.created_at >= _day_start(first))
        .group_by(day)
    ).all()
    found = {row[0]: row for row in rows}
    out = []
    for offset in range(days):
        each = first + timedelta(days=offset)
        row = found.get(each)
        out.append(
            {
                "day": each.isoformat(),
                "calls": int(row[1]) if row else 0,
                "tokens": int(row[2]) if row else 0,
                "cost_micros": int(row[3]) if row else 0,
            }
        )
    return out


def by_kind_of_work(days: int = 30) -> list[dict]:
    since = _day_start(now_utc().date() - timedelta(days=days - 1))
    rows = db.session.execute(
        select(
            Task.type,
            func.count(RunStep.id),
            func.coalesce(func.sum(RunStep.tokens_in + RunStep.tokens_out), 0),
            func.coalesce(func.sum(RunStep.cost_micros), 0),
        )
        .join(Run, Run.id == RunStep.run_id)
        .join(Task, Task.id == Run.task_id)
        .where(RunStep.kind == MODEL, RunStep.created_at >= since)
        .group_by(Task.type)
        .order_by(func.sum(RunStep.cost_micros).desc())
    ).all()
    return [
        {"kind_of_work": r[0], "calls": int(r[1]), "tokens": int(r[2]), "cost_micros": int(r[3])}
        for r in rows
    ]


def by_model(days: int = 30) -> list[dict]:
    since = _day_start(now_utc().date() - timedelta(days=days - 1))
    rows = db.session.execute(
        select(
            RunStep.provider,
            RunStep.model,
            func.count(RunStep.id),
            func.coalesce(func.sum(RunStep.tokens_in + RunStep.tokens_out), 0),
            func.coalesce(func.sum(RunStep.cost_micros), 0),
        )
        .where(RunStep.kind == MODEL, RunStep.created_at >= since)
        .group_by(RunStep.provider, RunStep.model)
    ).all()
    return [
        {
            "provider": r[0],
            "model": r[1],
            "calls": int(r[2]),
            "tokens": int(r[3]),
            "cost_micros": int(r[4]),
        }
        for r in rows
    ]


def _owner_row(user: User, wallet: Wallet | None) -> dict:
    owned = select(Membership.company_id).where(
        Membership.user_id == user.id, Membership.role == "owner"
    )
    month = _day_start(now_utc().date().replace(day=1))
    use = _use(month, RunStep.company_id.in_(owned))
    companies = db.session.execute(
        select(Company.is_sample, func.count())
        .where(Company.id.in_(owned), Company.draft.is_(False))
        .group_by(Company.is_sample)
    ).all()
    members = db.session.scalar(
        select(func.count())
        .select_from(Member)
        .where(Member.company_id.in_(owned), Member.status != "retired")
    )
    spent = left = 0
    request = None
    if wallet is not None:
        spent = -int(
            db.session.scalar(
                select(func.coalesce(func.sum(CreditEntry.credits), 0)).where(
                    CreditEntry.wallet_id == wallet.id,
                    CreditEntry.kind.in_(("booked", "given_back")),
                )
            )
        )
        left = credits.balance(wallet.id)
        request = db.session.scalar(
            select(CreditRequest.note).where(
                CreditRequest.wallet_id == wallet.id, CreditRequest.answered_at.is_(None)
            )
        )
        asked = db.session.scalar(
            select(func.count())
            .select_from(CreditRequest)
            .where(CreditRequest.wallet_id == wallet.id, CreditRequest.answered_at.is_(None))
        )
    else:
        asked = 0
    return {
        "user_id": user.id,
        "email": user.email,
        "last_seen": user.current_login_at.isoformat() if user.current_login_at else None,
        "companies_real": sum(n for sample, n in companies if not sample),
        "companies_sample": sum(n for sample, n in companies if sample),
        "employees": members,
        "this_month": use.__dict__,
        "credits_used": spent,
        "credits_left": left,
        "asked_for_credits": bool(asked),
        "request_note": request,
        "blocked": not user.active,
        **owner_limits.describe(wallet, user.id),
    }


def owners() -> list[dict]:
    users = db.session.scalars(
        select(User)
        .where(
            User.id.in_(select(Membership.user_id).where(Membership.role == "owner"))
            | User.id.in_(select(Invitation.user_id).where(Invitation.kind == "owner"))
        )
        .order_by(User.id)
    ).all()
    wallets = {w.user_id: w for w in db.session.scalars(select(Wallet))}
    return [_owner_row(user, wallets.get(user.id)) for user in users]


def owner(user_id: int) -> dict | None:
    user = db.session.get(User, user_id)
    owned = select(Membership.company_id).where(
        Membership.user_id == user_id, Membership.role == "owner"
    )
    if user is None or not owner_logins.is_owner_login(user_id):
        return None
    wallet = db.session.scalar(select(Wallet).where(Wallet.user_id == user_id))
    row = _owner_row(user, wallet)
    row["companies"] = [
        {
            "id": str(c.id),
            "name": c.name,
            "kind_of_business": c.template_key,
            "sample": c.is_sample,
            "archived": c.archived_at is not None,
            "created": c.created_at.date().isoformat(),
        }
        for c in db.session.scalars(
            select(Company)
            .where(Company.id.in_(owned), Company.draft.is_(False))
            .order_by(Company.created_at)
        )
    ]
    row["entries"] = (
        [
            {
                "kind": e.kind,
                "credits": e.credits,
                "note": e.note,
                "at": e.created_at.isoformat(),
            }
            for e in credits.entries(user_id, 50)
        ]
        if wallet
        else []
    )
    return row


def company_use(company_id: uuid.UUID, days: int = 30) -> dict:
    """What one company's employees asked of the AI: names of employees, counts and cost."""
    since = now_utc() - timedelta(days=days)
    columns, base = _calls(since)
    query = (
        select(Member.display_name, Department.name, *columns)
        .join(Run, Run.id == RunStep.run_id)
        .join(Member, Member.id == Run.member_id)
        .outerjoin(Department, Department.id == Member.department_id)
        .where(*base, RunStep.company_id == company_id)
        .group_by(Member.id, Member.display_name, Department.name)
    )
    people, departments = [], {}
    for name, department, calls, tokens, cost in db.session.execute(query):
        row = {"calls": int(calls), "tokens": int(tokens), "cost_micros": int(cost)}
        people.append({"name": name, "department": department, **row})
        total = departments.setdefault(
            department, {"department": department, "calls": 0, "tokens": 0, "cost_micros": 0}
        )
        for key, value in row.items():
            total[key] += value
    people.sort(key=lambda row: (-row["calls"], row["name"]))
    return {
        "days": days,
        "by_employee": people,
        "by_department": sorted(departments.values(), key=lambda row: -row["calls"]),
    }


def companies() -> list[dict]:
    """Every company of every owner: names and kinds only, never records of the business."""
    owner_of = {
        company_id: email
        for company_id, email in db.session.execute(
            select(Membership.company_id, User.email)
            .join(User, User.id == Membership.user_id)
            .where(Membership.role == "owner")
        )
    }
    rows = db.session.scalars(
        select(Company).where(Company.draft.is_(False)).order_by(Company.created_at.desc())
    )
    return [
        {
            "id": str(c.id),
            "name": c.name,
            "kind_of_business": c.template_key,
            "owner": owner_of.get(c.id, ""),
            "sample": c.is_sample,
            "archived": c.archived_at is not None,
            "created": c.created_at.date().isoformat(),
        }
        for c in rows
    ]
