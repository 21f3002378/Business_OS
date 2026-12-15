"""Our own limits on model calls, checked before every call (decision D26).

Each call first books a row in ``run_steps`` with the most it could cost. The bookings are
made one at a time, so two workers can never pass a limit together. Afterwards the row
gets what the call really used.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from flask import current_app
from sqlalchemy import func, select, text, update

from app.core.task_kinds import NeedsHelp, TaskContext, WaitUntil
from app.core.transaction import transaction
from app.extensions import db
from app.gateway.routes import LOCAL_PREFIX, Route
from app.gateway.types import QuotaUsedUp, Usage
from app.models.company import Company
from app.models.work import Run, RunStep

# Fewer characters per token than any text has in practice, so the booking is never too low
CHARS_PER_TOKEN = 2
# Any fixed number: whoever holds this lock is booking a call
_LOCK = 7_260_326


@dataclass(frozen=True)
class Booking:
    step_id: uuid.UUID
    made_at: datetime


def most_it_can_use(characters: int, max_output_tokens: int) -> Usage:
    return Usage(tokens_in=math.ceil(characters / CHARS_PER_TOKEN), tokens_out=max_output_tokens)


def book_call(
    context: TaskContext,
    route: Route,
    *,
    tier: str,
    most: Usage,
    brief: dict[str, Any],
    now: datetime | None = None,
) -> Booking:
    """Reserve one call, or raise ``WaitUntil`` (a daily limit) or ``NeedsHelp``."""
    now = now or datetime.now(UTC)
    cost = route.cost_micros(most, now.date())
    with transaction():
        db.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _LOCK})
        _check_task(context)
        if not route.provider.local:
            _check_employee(context, cost, now)
            _check_app(cost, now)
            _check_owner(context.company_id, now)
        step = RunStep(
            id=uuid.uuid4(),
            company_id=context.company_id,
            run_id=context.run_id,
            seq=context.next_step(),
            kind="model",
            name="answer",
            input=brief,
            tier=tier,
            provider=route.provider_key,
            model=route.model,
            cost_micros=cost,
            created_at=now,
            data_origin="system",
        )
        db.session.add(step)
    return Booking(step.id, now)


def settle_call(
    booking: Booking,
    *,
    usage: Usage,
    cost_micros: int,
    latency_ms: int,
    output: dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    """Replace the booked cost with what the call really used."""
    with transaction():
        db.session.execute(
            update(RunStep)
            .where(RunStep.id == booking.step_id)
            .values(
                tokens_in=usage.tokens_in,
                tokens_out=usage.tokens_out,
                cost_micros=cost_micros,
                latency_ms=latency_ms,
                output=output,
                error=error[:500] if error else None,
            )
        )


def _check_task(context: TaskContext) -> None:
    allowed = current_app.config["LIMIT_CALLS_PER_TASK"]
    if context.spec.limits.max_model_calls:
        allowed = min(allowed, context.spec.limits.max_model_calls)
    calls = db.session.scalar(
        select(func.count())
        .select_from(RunStep)
        .where(RunStep.run_id == context.run_id, RunStep.kind == "model")
    )
    if calls >= allowed:
        raise NeedsHelp(f"It did not finish within {allowed} questions to the AI model.")


def _check_employee(context: TaskContext, cost: int, now: datetime) -> None:
    allowed = current_app.config["LIMIT_EMPLOYEE_DAY_MICROS"]
    if context.spec.limits.daily_budget_micros is not None:
        allowed = min(allowed, context.spec.limits.daily_budget_micros)
    timezone = db.session.scalar(select(Company.timezone).where(Company.id == context.company_id))
    today = _day_start(now, timezone)
    spent = db.session.scalar(
        select(func.coalesce(func.sum(RunStep.cost_micros), 0))
        .join(Run, Run.id == RunStep.run_id)
        .where(
            Run.member_id == context.member_id,
            RunStep.kind == "model",
            RunStep.created_at >= today,
        )
    )
    if spent + cost > allowed:
        raise WaitUntil(
            _next_day(now, timezone),
            f"This employee's AI budget for today ({_dollars(allowed)}) is used up. "
            "It continues tomorrow.",
        )


def _check_app(cost: int, now: datetime) -> None:
    """The limits for all companies together. Their day and month are counted in UTC."""
    config = current_app.config
    today = _day_start(now, "UTC")
    month = today.replace(day=1)
    used = [
        func.count().filter(RunStep.created_at >= today),
        func.coalesce(func.sum(RunStep.cost_micros).filter(RunStep.created_at >= today), 0),
        func.coalesce(func.sum(RunStep.cost_micros), 0),
    ]
    calls, day_cost, month_cost = db.session.execute(
        select(*used).where(
            RunStep.kind == "model",
            RunStep.created_at >= month,
            # A model on our own computer is free and has no limit
            func.coalesce(RunStep.provider, "").not_like(f"{LOCAL_PREFIX}%"),
        )
    ).one()
    # A monthly limit is looked at again every day, in case it was raised
    tomorrow = _next_day(now, "UTC")
    if calls >= config["LIMIT_CALLS_PER_DAY"]:
        what = f"The limit of {config['LIMIT_CALLS_PER_DAY']} AI calls per day"
    elif day_cost + cost > config["LIMIT_DAY_MICROS"]:
        what = f"The AI budget for today ({_dollars(config['LIMIT_DAY_MICROS'])})"
    elif month_cost + cost > config["LIMIT_MONTH_MICROS"]:
        what = f"The AI budget for this month ({_dollars(config['LIMIT_MONTH_MICROS'])})"
    else:
        return
    raise WaitUntil(tomorrow, f"{what} is reached. It is tried again tomorrow.")


def _check_owner(company_id: uuid.UUID, now: datetime) -> None:
    """One owner cannot use up the calls of the day for everybody (sprint 13).

    The calls of all companies of the first owner of this company, today (UTC)."""
    from app.models.company import Membership
    from app.models.credits import Wallet
    from app.services import app_settings

    owner = db.session.scalar(
        select(Membership.user_id)
        .where(Membership.company_id == company_id, Membership.role == "owner")
        .order_by(Membership.id)
        .limit(1)
    )
    if owner is None:
        return
    own = select(Wallet.calls_a_day).where(Wallet.user_id == owner)
    allowed = db.session.scalar(own) or app_settings.get("owner_calls_a_day")
    owned = select(Membership.company_id).where(
        Membership.user_id == owner, Membership.role == "owner"
    )
    calls = db.session.scalar(
        select(func.count()).where(
            RunStep.kind == "model",
            RunStep.company_id.in_(owned),
            RunStep.created_at >= _day_start(now, "UTC"),
            func.coalesce(RunStep.provider, "").not_like(f"{LOCAL_PREFIX}%"),
        )
    )
    if calls >= allowed:
        raise WaitUntil(
            _next_day(now, "UTC"),
            f"Your limit of {allowed} AI calls per day is reached. It is tried again tomorrow.",
        )


def _day_start(now: datetime, timezone: str) -> datetime:
    zone = ZoneInfo(timezone)
    return datetime.combine(now.astimezone(zone).date(), time.min, tzinfo=zone).astimezone(UTC)


def _next_day(now: datetime, timezone: str) -> datetime:
    zone = ZoneInfo(timezone)
    tomorrow = now.astimezone(zone).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time.min, tzinfo=zone).astimezone(UTC)


def _dollars(micros: int) -> str:
    return f"${micros / 1_000_000:.2f}"


def quota_used_up(route: Route, *, now: datetime | None = None) -> bool:
    """Whether the provider already said today that this model's daily limit is reached."""
    now = now or datetime.now(UTC)
    refused = select(RunStep.id).where(
        RunStep.kind == "model",
        RunStep.model == route.model,
        RunStep.created_at >= _day_start(now, route.provider.quota_timezone),
        RunStep.error.startswith(f"{QuotaUsedUp.__name__}:"),
    )
    return db.session.scalar(refused.limit(1)) is not None


def next_quota_day(now: datetime, timezone: str) -> datetime:
    """When a provider's own daily limit starts again, with a few minutes to spare."""
    return _next_day(now, timezone) + timedelta(minutes=5)
