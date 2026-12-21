"""How strong the AI of one employee is (S17-04, D112). Only when the models file has levels."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from app.core.errors import ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.transaction import transaction
from app.engine.data_rule import levels_offered
from app.services.accounts.profile import get_member
from app.services.work import credits
from app.services.work.tasks import spec_doc

LABELS = {
    "light": "Light: quick and cheap",
    "normal": "Normal: thinks a little more",
    "strong": "Strong: the best AI we use, for hard work",
}


@dataclass(frozen=True)
class LevelOption:
    level: str
    label: str
    credits: int


@dataclass(frozen=True)
class LevelChoice:
    level: str | None
    options: list[LevelOption]


def choice_of(company_id: uuid.UUID, member_id: uuid.UUID) -> LevelChoice:
    member = get_member(company_id, member_id)
    spec = spec_doc(member)
    # The dearest kind of work this employee does: what a report costs at most
    base = max((credits.price_of(each.key) for each in spec.task_types), default=0) if spec else 0
    options = [
        LevelOption(level, LABELS[level], base * credits.factor_of(level))
        for level in levels_offered()
    ]
    return LevelChoice(member.model_level, options)


def set_level(
    company_id: uuid.UUID, member_id: uuid.UUID, level: str | None, *, actor: Actor
) -> LevelChoice:
    offered = levels_offered()
    if not offered or (level is not None and level not in offered):
        raise ValidationFailedError(
            "This AI service has no such choice.",
            fields=[{"field": "level", "message": "Not offered"}],
        )
    with transaction():
        member = get_member(company_id, member_id)
        if member.kind != "ai":
            raise ValidationFailedError("Only an AI employee has an AI.")
        before = member.model_level
        if before != level:
            member.model_level = level
            details = {"member_id": member.id, "before": before, "after": level}
            audit(
                company_id,
                "employee.model_level_changed",
                actor=actor,
                target_type="member",
                target_id=member.id,
                details=details,
            )
            emit_event(company_id, "employee.model_level_changed", details)
    return choice_of(company_id, member_id)
