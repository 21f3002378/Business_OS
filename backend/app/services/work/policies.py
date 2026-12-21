"""The owner's rules: what an employee may change by itself (decision D35).

Without a rule the owner is asked. "Refuse" always wins, the most specific rule comes
next, and above a limit the owner is asked whatever the rule says.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.money import format_money
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.packs import enabled_packs
from app.engine.tools.registry import Action, Impact, get_action, registered_actions
from app.extensions import db
from app.models.control import APPLIES_TO, RULES, Approval, Policy
from app.models.org import Member
from app.services.company.companies import get_company, today_in

DEFAULT_RULE = "ask"


@dataclass(frozen=True)
class Verdict:
    rule: str
    # Which limits were passed, in plain words for the owner
    over_limit: list[str] = field(default_factory=list)


def judge(member: Member, action: Action, impact: Impact) -> Verdict:
    """What happens when this employee wants to do this now."""
    if action.always_ask:
        return Verdict("ask")
    rules = rules_for(member, action)
    if any(policy.rule == "refuse" for policy in rules):
        return Verdict("refuse")
    nearest = rules[0] if rules else None
    company = get_company(member.company_id)
    over = _over_limits(company.currency, rules, impact)
    today = _over_today(company, member, action, rules, impact)
    if today:
        over.append(today)
    kept = _breaks_keep(company, action, impact)
    if kept:
        over.append(kept)
    if over or nearest is None or member.status == "probation":
        # On probation every change is asked for, whatever the rules allow (decision D48)
        return Verdict(DEFAULT_RULE, over)
    return Verdict(nearest.rule)


def _breaks_keep(company, action: Action, impact: Impact) -> str | None:
    """Whatever the rule allows, an order that leaves less than the owner keeps in hand is
    asked (S11-08)."""
    from app.services.records.finance import cash_after

    if not impact.amount_minor:
        return None
    check = cash_after(company, impact.amount_minor)
    if check.verdict not in ("reserve", "short") or not check.keep_minor:
        return None
    return (
        f"Only {format_money(max(check.left_minor, 0), company.currency)} would be left. "
        f"You keep {format_money(check.keep_minor, company.currency)} in hand."
    )


def rules_for(member: Member, action: Action) -> list[Policy]:
    """The rules that count for this employee and this action, the most specific first."""
    found = db.session.scalars(
        scoped(Policy, member.company_id).where(
            Policy.tool_key == action.name,
            or_(
                Policy.applies_to == "all",
                and_(Policy.applies_to == "role", Policy.target == (member.role_key or "-")),
                and_(Policy.applies_to == "member", Policy.target == str(member.id)),
            ),
        )
    )
    return sorted(found, key=lambda policy: APPLIES_TO.index(policy.applies_to), reverse=True)


def asks_first(member: Member, action: Action) -> bool:
    """Whether the owner is asked every time, also for small amounts."""
    rules = rules_for(member, action)
    if action.always_ask or member.status == "probation" or not rules:
        return True
    return rules[0].rule == "ask" or any(rule.rule == "refuse" for rule in rules)


def _over_today(
    company, member: Member, action: Action, rules: list[Policy], impact: Impact
) -> str | None:
    """What this employee already did alone today under rules, with this one, against the day
    limit (S17-06). The day is the company's day."""
    days = [p.limit_day_minor for p in rules if p.limit_day_minor is not None]
    if not days or not impact.amount_minor:
        return None
    today = today_in(company)
    zone = ZoneInfo(company.timezone)
    rows = db.session.execute(
        select(Approval.amount_minor, Approval.decided_at).where(
            Approval.company_id == company.id,
            Approval.requested_by_id == member.id,
            Approval.status == "by_rule",
            Approval.action["tool"].astext == action.name,
            Approval.decided_at >= datetime.now(UTC) - timedelta(days=2),
        )
    )
    done = sum((minor or 0) for minor, at in rows if at.astimezone(zone).date() == today)
    if done + impact.amount_minor <= min(days):
        return None
    return (
        f"Together with today's work of {format_money(done, company.currency)} this is above "
        f"your limit of {format_money(min(days), company.currency)} a day."
    )


def _over_limits(currency: str, rules: list[Policy], impact: Impact) -> list[str]:
    found = []
    amounts = [p.limit_amount_minor for p in rules if p.limit_amount_minor is not None]
    if impact.amount_minor is not None and amounts and impact.amount_minor > min(amounts):
        found.append(
            f"{format_money(impact.amount_minor, currency)} is above your limit of "
            f"{format_money(min(amounts), currency)}."
        )
    for wanted in impact.quantities:
        most = [
            Decimal(p.limit_quantities[wanted.key])
            for p in rules
            if wanted.key in p.limit_quantities
        ]
        if most and wanted.quantity > min(most):
            found.append(
                f"{wanted.name}: {wanted.quantity:,f} {wanted.unit} is above your limit of "
                f"{min(most):,f} {wanted.unit}."
            )
    return found


def list_rules(company_id: uuid.UUID) -> list[Policy]:
    query = scoped(Policy, company_id).order_by(Policy.tool_key, Policy.applies_to, Policy.target)
    return list(db.session.scalars(query))


def actions_with_rules(company_id: uuid.UUID) -> list[Action]:
    """What the owner can make a rule for: everything this company's employees may change,
    except what is always asked."""
    packs = {None, *enabled_packs(company_id)}
    return [a for a in registered_actions() if a.pack in packs and not a.always_ask]


def check_no_jump(applies_to: str, rule: str) -> None:
    """Freedom for a single employee grows one step at a time, in their profile (decision D82)."""
    if applies_to != "all" and rule in ("report", "allow"):
        raise ValidationFailedError(
            "Give one employee more freedom in their profile, one step at a time."
        )


def set_rule(
    company_id: uuid.UUID,
    *,
    tool_key: str,
    rule: str,
    actor: Actor,
    applies_to: str = "all",
    target: str = "",
    limit_amount_minor: int | None = None,
    limit_quantities: dict[str, str] | None = None,
    limit_day_minor: int | None = None,
) -> Policy:
    """Make or replace a rule. Requests that wait for the owner are looked at again."""
    from app.services.work.approvals import check_waiting_requests

    action = get_action(tool_key)
    if action is None:
        raise NotFoundError("We could not find that action.", code="action_not_found")
    if action.always_ask:
        raise ValidationFailedError("This is always asked. No rule can change that.")
    if rule not in RULES or applies_to not in APPLIES_TO:
        raise ValidationFailedError(f"A rule is one of: {', '.join(RULES)}.")
    if any(each is not None and each < 0 for each in (limit_amount_minor, limit_day_minor)):
        raise ValidationFailedError("A limit cannot be below zero.")
    values = {
        "rule": rule,
        "limit_amount_minor": limit_amount_minor,
        "limit_day_minor": limit_day_minor,
        "limit_quantities": _checked(limit_quantities or {}),
    }
    with transaction():
        company = get_company(company_id)
        _check_target(company_id, applies_to, target)
        policy_id = db.session.scalar(
            insert(Policy)
            .values(
                id=uuid.uuid4(),
                company_id=company_id,
                tool_key=tool_key,
                applies_to=applies_to,
                target=target,
                data_origin="generated" if company.is_sample else "entered",
                **values,
            )
            .on_conflict_do_update(
                index_elements=["company_id", "tool_key", "applies_to", "target"], set_=values
            )
            .returning(Policy.id)
        )
        details = {"tool": tool_key, "applies_to": applies_to, "target": target, **values}
        audit(
            company_id,
            "policy.set",
            actor=actor,
            target_type="policy",
            target_id=policy_id,
            details=details,
        )
        emit_event(company_id, "policy.set", {"policy_id": policy_id, **details})
        check_waiting_requests(company_id, tool_key)
    return db.session.get_one(Policy, policy_id, populate_existing=True)


def _checked(limits: dict[str, str]) -> dict[str, str]:
    for value in limits.values():
        try:
            good = Decimal(value).is_finite() and Decimal(value) >= 0
        except InvalidOperation:
            good = False
        if not good:
            raise ValidationFailedError("A quantity limit must be a number of zero or more.")
    return limits


def _check_target(company_id: uuid.UUID, applies_to: str, target: str) -> None:
    query = scoped(Member, company_id)
    if applies_to == "all":
        if target:
            raise ValidationFailedError("A rule for everyone names nobody.")
        return
    if applies_to == "role":
        query = query.where(Member.role_key == target)
    else:
        try:
            query = query.where(Member.id == uuid.UUID(target))
        except ValueError as error:
            raise NotFoundError("We could not find that employee.") from error
    if db.session.scalars(query).first() is None:
        raise NotFoundError("We could not find that employee.", code="member_not_found")
