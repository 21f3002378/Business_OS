"""Money that came in and went out in a month or a quarter (S10-06).

This is not a balance sheet. Money that customers paid ahead is not earned until the work
is done, and money the owner put in is not a sale: both stand apart (decisions D18, D35).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from sqlalchemy import func, select

from app.extensions import db
from app.models.company import Company
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.services import ledger
from app.services.companies import today_in

Kind = Literal["month", "quarter"]
# Money that is not the business's earnings
OWNER_FUNDS = "owner_funds"


@dataclass(frozen=True)
class PeriodReport:
    start: date
    end: date
    currency: str
    # Category to amount, the largest first
    earned: dict[str, int]
    spent: dict[str, int]
    # Of what was earned: paid ahead before, earned now that the work is done
    from_held_minor: int
    # Paid ahead in this time and given back again, both not earnings
    paid_ahead_minor: int
    given_back_minor: int
    from_owner_minor: int
    cash_start_minor: int
    cash_end_minor: int
    # Now, not at the end of the time
    owed_to_you_minor: int
    you_owe_minor: int
    held_minor: int
    records_since: date | None

    @property
    def earned_minor(self) -> int:
        return sum(self.earned.values())

    @property
    def spent_minor(self) -> int:
        return sum(self.spent.values())

    @property
    def left_over_minor(self) -> int:
        return self.earned_minor - self.spent_minor


def flows(company_id: uuid.UUID, start: date, end: date) -> dict[tuple[str, str], int]:
    """(kind, category) to the sum of the posted entries, the largest first. The one
    calculation behind the money report and the reports of a month or a quarter."""
    rows = db.session.execute(
        select(LedgerEntry.kind, LedgerEntry.category, func.sum(LedgerEntry.amount_minor))
        .where(
            LedgerEntry.company_id == company_id,
            LedgerEntry.status == "posted",
            LedgerEntry.kind.in_(("income", "expense", "advance_earned")),
            LedgerEntry.entry_date.between(start, end),
        )
        .group_by(LedgerEntry.kind, LedgerEntry.category)
        .order_by(func.sum(LedgerEntry.amount_minor).desc(), LedgerEntry.category)
    ).all()
    return {(kind, category): int(minor) for kind, category, minor in rows}


def period_of(today: date, kind: Kind, back: int = 0) -> tuple[date, date]:
    """The month or quarter ``back`` steps before this one. This one ends today."""
    months = 1 if kind == "month" else 3
    first_month = (today.month - 1) // months * months
    index = today.year * 12 + first_month - back * months
    start = date(index // 12, index % 12 + 1, 1)
    after = index + months
    end = date(after // 12, after % 12 + 1, 1) - timedelta(days=1)
    return start, min(end, today)


def period_report(company: Company, start: date, end: date) -> PeriodReport:
    found = flows(company.id, start, end)
    earned: dict[str, int] = {}
    spent: dict[str, int] = {}
    for (kind, category), minor in found.items():
        if kind == "expense" and category != CUSTOMER_ADVANCE:
            spent[category] = spent.get(category, 0) + minor
        elif kind == "advance_earned" or (
            kind == "income" and category not in (CUSTOMER_ADVANCE, OWNER_FUNDS)
        ):
            earned[category] = earned.get(category, 0) + minor
    now = ledger.totals(company.id, until=today_in(company))
    return PeriodReport(
        start=start,
        end=end,
        currency=company.currency,
        earned=dict(sorted(earned.items(), key=lambda each: (-each[1], each[0]))),
        spent=spent,
        from_held_minor=sum(
            minor for (kind, _), minor in found.items() if kind == "advance_earned"
        ),
        paid_ahead_minor=found.get(("income", CUSTOMER_ADVANCE), 0),
        given_back_minor=found.get(("expense", CUSTOMER_ADVANCE), 0),
        from_owner_minor=found.get(("income", OWNER_FUNDS), 0),
        cash_start_minor=ledger.totals(company.id, until=start - timedelta(days=1)).cash_minor,
        cash_end_minor=ledger.totals(company.id, until=end).cash_minor,
        owed_to_you_minor=now.owed_to_you_minor,
        you_owe_minor=now.promised_minor,
        held_minor=now.held_minor,
        records_since=db.session.scalar(
            select(func.min(LedgerEntry.entry_date)).where(
                LedgerEntry.company_id == company.id, LedgerEntry.status == "posted"
            )
        ),
    )
