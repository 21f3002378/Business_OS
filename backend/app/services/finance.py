"""What is really free to spend (decision D35).

Cash left = cash - money held for customers - money already promised to suppliers - this
purchase. Always calculated from the ledger, for a request when it is made and again when
the owner approves it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy import func, select

from app.extensions import db
from app.models.company import Company
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.services import ledger
from app.services.companies import today_in

# "A usual month": what was paid in this many days, without supplies
USUAL_DAYS = 30


@dataclass(frozen=True)
class CashCheck:
    cash_minor: int
    held_minor: int
    promised_minor: int
    purchase_minor: int
    usual_month_minor: int

    @property
    def left_minor(self) -> int:
        return self.cash_minor - self.held_minor - self.promised_minor - self.purchase_minor

    @property
    def verdict(self) -> Literal["enough", "tight", "short"]:
        """tight: less would be left than a usual month costs. short: customers' money or
        money promised to others would be spent."""
        if self.left_minor < 0:
            return "short"
        return "tight" if self.left_minor < self.usual_month_minor else "enough"

    def as_dict(self) -> dict[str, Any]:
        return {
            "cash_minor": self.cash_minor,
            "held_minor": self.held_minor,
            "promised_minor": self.promised_minor,
            "purchase_minor": self.purchase_minor,
            "left_minor": self.left_minor,
            "usual_month_minor": self.usual_month_minor,
            "verdict": self.verdict,
        }


def cash_after(company: Company, purchase_minor: int) -> CashCheck:
    totals = ledger.totals(company.id)
    return CashCheck(
        cash_minor=totals.cash_minor,
        held_minor=totals.held_minor,
        promised_minor=totals.promised_minor,
        purchase_minor=purchase_minor,
        usual_month_minor=usual_month(company),
    )


def usual_month(company: Company) -> int:
    """Wages, rent, fees and the like of the last 30 days. Supplies are not "usual": they
    are what the purchase is about."""
    today = today_in(company)
    total = db.session.scalar(
        select(func.coalesce(func.sum(LedgerEntry.amount_minor), 0)).where(
            LedgerEntry.company_id == company.id,
            LedgerEntry.status == "posted",
            LedgerEntry.kind == "expense",
            LedgerEntry.category.not_in(("supplies", CUSTOMER_ADVANCE)),
            LedgerEntry.entry_date > today - timedelta(days=USUAL_DAYS),
            LedgerEntry.entry_date <= today,
        )
    )
    return int(total)
