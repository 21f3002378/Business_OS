"""What is really free to spend (decision D35).

Cash left = cash - money held for customers - money already promised to suppliers - this
purchase. Always calculated from the ledger, for a request when it is made and again when
the owner approves it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Literal

from sqlalchemy import func, select

from app.core.errors import ValidationFailedError
from app.core.history import Actor, audit
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.services.company.companies import get_company, today_in
from app.services.records import ledger

# "A usual month": what was paid in this many days, without supplies
USUAL_DAYS = 30
# In ``Company.settings``: the amount that the owner always keeps in hand (S11-08)
KEEP_IN_HAND = "keep_in_hand_minor"


@dataclass(frozen=True)
class CashCheck:
    cash_minor: int
    held_minor: int
    promised_minor: int
    purchase_minor: int
    usual_month_minor: int
    # What the owner wants to keep in hand, whatever is bought
    keep_minor: int = 0

    @property
    def left_minor(self) -> int:
        return self.cash_minor - self.held_minor - self.promised_minor - self.purchase_minor

    @property
    def verdict(self) -> Literal["enough", "tight", "reserve", "short"]:
        """short: customers' money or money promised to others would be spent. reserve: less
        would be left than the owner keeps in hand. tight: less than a usual month costs."""
        if self.left_minor < 0:
            return "short"
        if self.left_minor < self.keep_minor:
            return "reserve"
        return "tight" if self.left_minor < self.usual_month_minor else "enough"

    def as_dict(self) -> dict[str, Any]:
        return {
            "cash_minor": self.cash_minor,
            "held_minor": self.held_minor,
            "promised_minor": self.promised_minor,
            "purchase_minor": self.purchase_minor,
            "left_minor": self.left_minor,
            "usual_month_minor": self.usual_month_minor,
            "keep_minor": self.keep_minor,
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
        keep_minor=keep_in_hand(company),
    )


def keep_in_hand(company: Company) -> int:
    """The amount the owner keeps in hand; 0 when none was set."""
    value = company.settings.get(KEEP_IN_HAND, 0)
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0


def set_keep_in_hand(company_id: uuid.UUID, amount_minor: int, *, actor: Actor) -> int:
    """The owner says how much always stays in hand. 0 takes the wish away."""
    if isinstance(amount_minor, bool) or not isinstance(amount_minor, int) or amount_minor < 0:
        raise ValidationFailedError("An amount to keep is whole paise, zero or more.")
    if amount_minor >= 10**13:
        raise ValidationFailedError("That amount is too large.")
    with transaction():
        company = get_company(company_id)
        before = keep_in_hand(company)
        settings = dict(company.settings)
        if amount_minor:
            settings[KEEP_IN_HAND] = amount_minor
        else:
            settings.pop(KEEP_IN_HAND, None)
        company.settings = settings
        audit(
            company_id,
            "company.keep_in_hand_set",
            actor=actor,
            target_type="company",
            target_id=company_id,
            details={"from_minor": before, "to_minor": amount_minor},
        )
    return amount_minor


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
