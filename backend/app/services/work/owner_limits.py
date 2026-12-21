"""AI calls a day for each owner, and "more for a while" (sprint 14, D110).

The limit of an owner is, in this order: the number the admin gave this owner, else the
setting for everybody. On top of it comes a bonus (for example +200) up to an end date, the
last day included. After that date the owner is back at the normal limit by itself: nothing
has to be remembered or switched off. The days are UTC, as in the other limits.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import func, select

from app.core.errors import ValidationFailedError
from app.core.local import LOCAL_PREFIX
from app.extensions import db
from app.models.company import Membership
from app.models.credits import Wallet
from app.models.work import RunStep
from app.services.accounts import app_settings

LEAST_CALLS = 1
MOST_CALLS = 100_000
MOST_BONUS = 10_000
MOST_DAYS_AHEAD = 90


def today(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(UTC).date()


def allowed(wallet: Wallet | None, *, on: date | None = None) -> int:
    """How many calls the owner of this wallet may make on a day."""
    on = on or today()
    base = (wallet.calls_a_day if wallet else None) or app_settings.get("owner_calls_a_day")
    return base + bonus_on(wallet, on)


def bonus_on(wallet: Wallet | None, on: date) -> int:
    if wallet is None or not wallet.calls_bonus or wallet.calls_bonus_until is None:
        return 0
    return wallet.calls_bonus if on <= wallet.calls_bonus_until else 0


def owned_companies(user_id: int):
    return select(Membership.company_id).where(
        Membership.user_id == user_id, Membership.role == "owner"
    )


def calls_on(user_id: int, now: datetime | None = None) -> int:
    """The calls that count today, over all companies of this owner."""
    now = now or datetime.now(UTC)
    start = datetime.combine(today(now), time.min, tzinfo=UTC)
    return db.session.scalar(
        select(func.count()).where(
            RunStep.kind == "model",
            RunStep.company_id.in_(owned_companies(user_id)),
            RunStep.created_at >= start,
            func.coalesce(RunStep.provider, "").not_like(f"{LOCAL_PREFIX}%"),
        )
    )


def check(
    calls_a_day: int | None, bonus: int | None, until: date | None, *, on: date | None = None
) -> None:
    """The rules for what an admin may set. Raises a plain message."""
    on = on or today()
    if calls_a_day is not None and not LEAST_CALLS <= calls_a_day <= MOST_CALLS:
        raise ValidationFailedError(f"Calls a day: between {LEAST_CALLS} and {MOST_CALLS:,}.")
    if bonus is None and until is None:
        return
    if bonus is None or until is None:
        raise ValidationFailedError("More calls need a number and an end date.")
    if not LEAST_CALLS <= bonus <= MOST_BONUS:
        raise ValidationFailedError(f"More calls: between {LEAST_CALLS} and {MOST_BONUS:,}.")
    if not on <= until <= on + timedelta(days=MOST_DAYS_AHEAD):
        raise ValidationFailedError(
            f"The end date must be between today and {MOST_DAYS_AHEAD} days ahead."
        )


def describe(wallet: Wallet | None, user_id: int, now: datetime | None = None) -> dict:
    """What the control room and the owner's wallet show."""
    on = today(now)
    bonus = bonus_on(wallet, on)
    return {
        "calls_today": calls_on(user_id, now),
        "calls_allowed": allowed(wallet, on=on),
        "calls_a_day": wallet.calls_a_day if wallet else None,
        "calls_default": app_settings.get("owner_calls_a_day"),
        "bonus": bonus or None,
        "bonus_until": wallet.calls_bonus_until.isoformat() if bonus and wallet else None,
    }
