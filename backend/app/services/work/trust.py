"""How much an employee may do alone, for one kind of work (decision D82).

The three levels are the owner's rules for one employee (services/policies.py): asks, does it
and tells, does it. Only the owner raises one, one step at a time. Nothing here proposes more.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass
from typing import Literal

from sqlalchemy import func, select

from app.core.errors import AppError, ForbiddenError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.tools.registry import Action
from app.extensions import db
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from app.services.accounts.profile import get_member
from app.services.work.policies import actions_with_rules, rules_for, set_rule
from app.services.work.tasks import current_spec

# From the least freedom to the most
LEVELS = ("ask", "report", "allow")
Level = Literal["ask", "report", "allow"]


@dataclass(frozen=True)
class TrackRecord:
    """What became of this employee's requests for one kind of work."""

    approved: int
    changed: int
    rejected: int
    done_alone: int
    marked_wrong: int


@dataclass(frozen=True)
class Trust:
    tool_key: str
    label: str
    costs_money: bool
    level: Literal["ask", "report", "allow", "refuse"]
    # Of the rule for this employee; above it the owner is asked
    limit_amount_minor: int | None
    # The lowest one of the rules for everybody. The lower of the two always counts
    general_limit_minor: int | None
    next_level: Literal["report", "allow"] | None
    # Why there is no next level now, in plain words
    why_not: str | None
    record: TrackRecord


def trust_in(member: Member) -> list[Trust]:
    """One line for each kind of change this employee may propose. Hiring is always asked."""
    spec = current_spec(member)
    if member.kind != "ai" or spec is None:
        return []
    tools = spec.spec.get("tools", [])
    return [
        _trust(member, action)
        for action in actions_with_rules(member.company_id)
        if action.name in tools
    ]


def change_trust(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    *,
    tool_key: str,
    level: Level,
    actor: Actor,
    limit_amount_minor: int | None = None,
) -> Trust:
    """One step up, any step down, or another amount. The same twice changes nothing."""
    if actor.kind != "user":
        raise ForbiddenError("Only the owner can decide this.")
    with transaction():
        get_member(company_id, member_id)
        # Two clicks at once must not become two steps
        member = db.session.scalars(
            select(Member)
            .where(Member.id == member_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        before = next((each for each in trust_in(member) if each.tool_key == tool_key), None)
        if before is None:
            raise NotFoundError("This employee does not do that.", code="action_not_found")
        _check_step(member, before, level)
        limit = _checked_limit(before, level, limit_amount_minor)
        if (level, limit) == (before.level, before.limit_amount_minor):
            return before

        own = next((r for r in rules_for(member, _action(member, tool_key)) if _is_own(r)), None)
        set_rule(
            company_id,
            tool_key=tool_key,
            rule=level,
            applies_to="member",
            target=str(member.id),
            limit_amount_minor=limit,
            limit_quantities=own.limit_quantities if own else None,
            actor=actor,
        )
        details = {
            "member_id": member.id,
            "name": member.display_name,
            "tool": tool_key,
            "from": before.level,
            "to": level,
        }
        audit(
            company_id,
            "employee.trust_changed",
            actor=actor,
            target_type="member",
            target_id=member.id,
            # With what the owner saw when deciding
            details=details
            | {
                "limit_before_minor": before.limit_amount_minor,
                "limit_amount_minor": limit,
                "record": asdict(before.record),
            },
        )
        emit_event(company_id, "employee.trust_changed", details)
        return _trust(member, _action(member, tool_key))


def _checked_limit(before: Trust, level: Level, wanted: int | None) -> int | None:
    if not before.costs_money:
        if wanted is not None:
            raise ValidationFailedError("This costs no money, so it has no amount.")
        return None
    if level == "ask":
        return None
    if wanted is not None:
        if wanted <= 0:
            raise ValidationFailedError("The amount must be more than zero.")
        return wanted
    if LEVELS.index(level) <= LEVELS.index(before.level):
        return before.limit_amount_minor
    raise ValidationFailedError("Say up to which amount this is allowed without asking you.")


def _check_step(member: Member, before: Trust, level: Level) -> None:
    if before.why_not and (before.level == "refuse" or level != "ask"):
        raise AppError(before.why_not, code="not_possible", status=409)
    if LEVELS.index(level) > LEVELS.index(before.level) + 1:
        raise AppError(
            f"One step at a time: {member.display_name} first does it and tells you.",
            code="one_step_at_a_time",
            status=409,
        )


def _trust(member: Member, action: Action) -> Trust:
    rules = rules_for(member, action)
    own = next((rule for rule in rules if _is_own(rule)), None)
    general = [
        rule.limit_amount_minor
        for rule in rules
        if not _is_own(rule) and rule.limit_amount_minor is not None
    ]
    level = rules[0].rule if rules else "ask"
    name, why_not = member.display_name, None
    if any(rule.rule == "refuse" for rule in rules):
        level = "refuse"
        why_not = "Your rules do not allow this. You can change that under Control, Rules."
    elif member.status == "probation":
        # Whatever the rules allow (decision D48)
        level, why_not = "ask", f"{name} is on probation and asks before every change."
    elif member.status == "retired":
        level, why_not = "ask", f"{name} does not work here any more."
    position = None if why_not else LEVELS.index(level) + 1
    return Trust(
        tool_key=action.name,
        label=action.label or action.allows,
        costs_money=action.costs_money,
        level=level,
        limit_amount_minor=own.limit_amount_minor if own else None,
        general_limit_minor=min(general, default=None),
        next_level=LEVELS[position] if position and position < len(LEVELS) else None,
        why_not=why_not,
        record=_record(member, action),
    )


def _record(member: Member, action: Action) -> TrackRecord:
    mine = (
        Approval.company_id == member.company_id,
        Approval.requested_by_id == member.id,
        Approval.action["tool"].astext == action.name,
    )
    found = dict(
        db.session.execute(
            select(Approval.status, func.count()).where(*mine).group_by(Approval.status)
        ).all()
    )
    wrong = db.session.scalar(
        select(func.count(Task.id.distinct()))
        .join(Approval, Approval.task_id == Task.id)
        .where(*mine, Task.owner_mark == "wrong")
    )
    return TrackRecord(
        approved=found.get("approved", 0),
        changed=found.get("changed", 0),
        rejected=found.get("rejected", 0),
        done_alone=found.get("by_rule", 0),
        marked_wrong=wrong,
    )


def _action(member: Member, tool_key: str) -> Action:
    return next(a for a in actions_with_rules(member.company_id) if a.name == tool_key)


def _is_own(rule) -> bool:
    return rule.applies_to == "member"
