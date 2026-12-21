"""The one place that calls AI models (design-v3 section 7).

``complete`` takes a tier, never a model name. It checks the data rule and the limits,
asks the tier's models in order until one answers, and records every call.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import UTC, datetime
from typing import Any, get_args

from flask import current_app
from sqlalchemy import select

from app.core.task_kinds import NeedsHelp, TaskContext, TryAgainLater, WaitUntil
from app.engine.catalog.employee_spec import Tier
from app.engine.gateway import limits
from app.engine.gateway.adapters import get_adapter
from app.engine.gateway.routes import Level, Route, Terms, routes_for
from app.engine.gateway.types import (
    ModelAnswer,
    ModelError,
    ModelGone,
    ModelRequest,
    ModelTurn,
    NotAllowed,
    QuotaUsedUp,
    ToolResult,
    Usage,
    UserText,
)
from app.extensions import db
from app.models.company import AI_AGREEMENT, Company
from app.models.org import Member

logger = logging.getLogger(__name__)

# Not worth starting a call with less time left than this
LEAST_SECONDS = 5
# The value of "..._DATA_POLICY" for a service that real companies may use, one by one (D68)
OWNER_AGREES = "owner_agrees"


def complete(request: ModelRequest, context: TaskContext) -> ModelAnswer:
    """Ask a model on behalf of a running task.

    Raises what the engine understands: ``TryAgainLater``, ``WaitUntil`` or ``NeedsHelp``.
    """
    failures: list[tuple[Route, ModelError]] = []
    for route in _in_order(request, level_of(context)):
        seconds = context.deadline - time.monotonic()
        if seconds < LEAST_SECONDS:
            raise NeedsHelp("It took longer than an employee may work on one task.")
        try:
            check_data_rule(context, route)
            if limits.quota_used_up(route):
                # Asking again before the limit resets would only waste one of our calls
                raise QuotaUsedUp("known from an earlier call today")
            return _call(request, context, route, min(seconds, route.provider.call_seconds))
        except ModelError as error:
            logger.warning("%s: %s %s", route.model, type(error).__name__, error.detail)
            if not error.try_next:
                raise NeedsHelp(error.reason) from None
            failures.append((route, error))

    quotas = [route for route, error in failures if isinstance(error, QuotaUsedUp)]
    if len(quotas) == len(failures):
        now = datetime.now(UTC)
        until = min(limits.next_quota_day(now, r.provider.quota_timezone) for r in quotas)
        raise WaitUntil(until, f"{QuotaUsedUp.reason} It continues when the limit starts again.")
    if all(isinstance(error, ModelGone) for _, error in failures):
        raise NeedsHelp(ModelGone.reason)
    raise TryAgainLater(next(e.reason for _, e in failures if not isinstance(e, ModelGone)))


def check_data_rule(context: TaskContext, route: Route) -> None:
    """Only made-up companies go to a provider that may read what it gets (decision D27), or a
    real one whose owner agreed to exactly this service (decision D68). A model on our own
    computer may see every company (decision D47)."""
    if not _may_read(route, context.company_id):
        raise NotAllowed(
            "The AI service may not see this company, because you have not allowed it. So it was "
            "not asked."
        )


def level_of(context: TaskContext) -> Level | None:
    """How strong the AI of the employee is; none: the normal route of each tier (D112)."""
    return db.session.scalar(select(Member.model_level).where(Member.id == context.member_id))


def some_model_may_read(company_id: uuid.UUID, tier: str, level: Level | None = None) -> bool:
    """Whether any model of this tier (and level) may see what belongs to this company."""
    return any(_may_read(route, company_id) for route in routes_for(tier, level))


def _may_read(route: Route, company_id: uuid.UUID) -> bool:
    if route.provider.local:
        return True
    policy = _policy(route)
    if policy == "all":
        return True
    # Read from the database before every call, so a "no" counts from the next one on
    is_sample, settings = db.session.execute(
        select(Company.is_sample, Company.settings).where(Company.id == company_id)
    ).one()
    if is_sample:
        return True
    terms = route.provider.terms
    return (
        policy == OWNER_AGREES
        and terms is not None
        and has_agreed(settings, route.provider_key, terms.version)
    )


def _policy(route: Route) -> str:
    return current_app.config.get(f"{route.provider_key.upper()}_DATA_POLICY", "sample_only")


def has_agreed(settings: dict[str, Any], provider: str, version: int) -> bool:
    """To this service, and to the text as it is now."""
    given = settings.get(AI_AGREEMENT) or {}
    return (given.get("provider"), given.get("version")) == (provider, version)


def terms_to_agree_with() -> Terms | None:
    """The first service in use that a real company may be sent to after its owner agreed."""
    for tier in get_args(Tier):
        for route in routes_for(tier):
            if _policy(route) == OWNER_AGREES and route.provider.terms:
                return route.provider.terms.model_copy(update={"provider": route.provider_key})
    return None


def _in_order(request: ModelRequest, level: Level | None = None) -> list[Route]:
    """The tier's order, but a conversation stays with the model that answered last."""
    routes = routes_for(request.tier, level)
    turns = [message for message in request.messages if isinstance(message, ModelTurn)]
    if not turns:
        return routes
    return sorted(routes, key=lambda route: route.model != turns[-1].model)


def _call(request: ModelRequest, context: TaskContext, route: Route, seconds: float) -> ModelAnswer:
    adapter = get_adapter(route.provider.adapter)
    most = limits.most_it_can_use(_characters(request), request.max_output_tokens)
    booking = limits.book_call(context, route, tier=request.tier, most=most, brief=_brief(request))
    # No database transaction is open while the model thinks
    started = time.monotonic()
    try:
        answer = adapter.answer(request, route, seconds=seconds)
    except ModelError as error:
        usage = error.usage or Usage()
        limits.settle_call(
            booking,
            usage=usage,
            cost_micros=route.cost_micros(usage, booking.made_at.date()),
            latency_ms=_ms_since(started),
            error=f"{type(error).__name__}: {error.detail}",
        )
        raise
    latency_ms = _ms_since(started)
    cost_micros = route.cost_micros(answer.usage, booking.made_at.date())
    limits.settle_call(
        booking,
        usage=answer.usage,
        cost_micros=cost_micros,
        latency_ms=latency_ms,
        output=_answer_for_the_record(answer),
    )
    return ModelAnswer(
        turn=answer.turn,
        usage=answer.usage,
        output=answer.output,
        provider=route.provider_key,
        cost_micros=cost_micros,
        latency_ms=latency_ms,
    )


def _ms_since(started: float) -> int:
    return round((time.monotonic() - started) * 1000)


def _characters(request: ModelRequest) -> int:
    """The length of everything sent, as text."""
    parts: list[Any] = [request.system, request.output_schema]
    parts += [[tool.name, tool.description, tool.parameters] for tool in request.tools]
    for message in request.messages:
        if isinstance(message, UserText):
            parts.append(message.text)
        elif isinstance(message, ToolResult):
            parts.append(message.output)
        else:
            parts.append(message.raw)
    return len(json.dumps(parts, default=str))


def _brief(request: ModelRequest) -> dict[str, Any]:
    """What is new in this call, for "Show details". Earlier calls hold the rest."""
    new: list[dict[str, Any]] = []
    for message in reversed(request.messages):
        if isinstance(message, ModelTurn):
            break
        if isinstance(message, UserText):
            new.insert(0, {"text": message.text})
        else:
            new.insert(0, {"tool": message.call.name, "output": message.output})
    brief: dict[str, Any] = {"messages": new}
    if not any(isinstance(message, ModelTurn) for message in request.messages):
        brief |= {"system": request.system, "tools": [tool.name for tool in request.tools]}
    return brief


def _answer_for_the_record(answer: ModelAnswer) -> dict[str, Any]:
    if answer.turn.tool_calls:
        calls = [{"tool": c.name, "arguments": c.arguments} for c in answer.turn.tool_calls]
        return {"tool_calls": calls}
    return {"answer": answer.output if answer.output is not None else answer.turn.text}
