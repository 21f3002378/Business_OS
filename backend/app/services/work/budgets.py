"""A budget of credits a month for each company (sprint 23).

The budget counts only while credits are on. When it is used up, paid work waits exactly like
work that waits for credits, and free work goes on. Nothing else changes by itself: no employee
gets a cheaper model.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select

from app.core.errors import ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.transaction import after_commit, transaction
from app.extensions import db
from app.models.company import Company
from app.models.credits import CreditEntry
from app.services.company.companies import get_company, today_in

SETTING = "budget"
MOST = 1_000_000
USED_UP = (
    "The budget of this month is used up. Raise it on the Use page, or the work starts again "
    "on the 1st."
)
NEAR_PERCENT = 80


@dataclass(frozen=True)
class Budget:
    monthly_credits: int | None
    spent: int

    @property
    def near(self) -> bool:
        return (
            self.monthly_credits is not None
            and self.spent * 100 >= self.monthly_credits * NEAR_PERCENT
        )


def limit_of(company: Company) -> int | None:
    found = (company.settings.get(SETTING) or {}).get("monthly_credits")
    return found if isinstance(found, int) else None


def spent_this_month(company: Company) -> int:
    """Credits booked minus given back, since the 1st on the company's clock."""
    from app.services.work.use import SPENT, midnight

    since = midnight(company, today_in(company).replace(day=1))
    return -db.session.scalar(
        select(func.coalesce(func.sum(CreditEntry.credits), 0)).where(
            CreditEntry.company_id == company.id,
            CreditEntry.kind.in_(SPENT),
            CreditEntry.created_at >= since,
        )
    )


def of(company_id: uuid.UUID) -> Budget:
    company = get_company(company_id)
    return Budget(limit_of(company), spent_this_month(company))


def allows(company_id: uuid.UUID, price: int) -> bool:
    """Whether the budget of the company lets work with this price start now."""
    if price <= 0:
        return True
    company = get_company(company_id)
    limit = limit_of(company)
    return limit is None or spent_this_month(company) + price <= limit


def booked(company_id: uuid.UUID) -> None:
    """Call in the transaction that booked credits, after the entry: tells the owner once a
    month that the budget is nearly used up."""
    from app.services.talk import notices

    db.session.flush()
    company = get_company(company_id)
    limit = limit_of(company)
    if limit is None or not Budget(limit, spent_this_month(company)).near:
        return
    month = today_in(company).strftime("%Y-%m")
    settings = company.settings.get(SETTING) or {}
    if settings.get("told") == month:
        return
    company.settings = company.settings | {SETTING: settings | {"told": month}}
    emit_event(company_id, "budget.near", {"month": month})
    notices.notify_waiting(company_id)


def set_budget(company_id: uuid.UUID, monthly_credits: int | None, *, actor: Actor) -> Budget:
    if monthly_credits is not None and not 0 <= monthly_credits <= MOST:
        raise ValidationFailedError(f"A budget is a number of credits from 0 to {MOST:,}.")
    from app.services.work import credits

    with transaction():
        company = db.session.scalars(
            select(Company)
            .where(Company.id == company_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        before = limit_of(company)
        settings = dict(company.settings.get(SETTING) or {})
        settings["monthly_credits"] = monthly_credits
        # A new budget may be near its end again
        settings.pop("told", None)
        company.settings = company.settings | {SETTING: settings}
        details = {"before": before, "after": monthly_credits}
        audit(company_id, "budget.changed", actor=actor, details=details)
        emit_event(company_id, "budget.changed", details)
        announce(company_id, "budget.changed")
        owner = credits.owner_of(company_id)
        if owner is not None:
            after_commit(lambda: credits.wake_waiting(owner))
    return of(company_id)
