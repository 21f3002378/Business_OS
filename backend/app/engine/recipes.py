"""What runs by itself in a company, each with a switch (sprint 23).

A recipe is one trigger: a time, or something that happens, and the work it starts. The owner
can switch it off and on. Nothing new can be built here, and nothing a post needs is removed.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

from app.core.errors import NotFoundError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.dispatcher import OFF_BY_OWNER, next_due, now_utc
from app.engine.workflows import process_plans, workflow_of
from app.extensions import db
from app.models.org import Member
from app.models.work import Trigger
from app.services.company.companies import get_company

_FILE = catalog_file("talk", "event_words.json")


@dataclass(frozen=True)
class Recipe:
    key: str
    enabled: bool
    # "Every Monday at 8:00" or "When a material reaches its reorder level"
    when: str
    # The work it starts, by its title
    what: str
    # Who does it, in order; the last one brings the result
    who: list[str]
    # Off because a post it needs is empty: the switch cannot help
    waits_for_a_post: bool


def event_words(event_type: str | None) -> str:
    """An event in plain words, from catalog/talk/event_words.json."""
    words = json.loads(_FILE.read_text(encoding="utf-8"))
    return words.get(event_type or "", words[""])


def _when(trigger: Trigger) -> str:
    if trigger.kind == "schedule":
        return trigger.target.get("label") or "At a fixed time"
    return f"When {event_words(trigger.event_type)}"


def list_recipes(company_id: uuid.UUID) -> list[Recipe]:
    members = {each.id: each for each in db.session.scalars(scoped(Member, company_id))}
    plans = {plan.key: plan for plan in process_plans(company_id)}
    found = []
    rules = scoped(Trigger, company_id).order_by(Trigger.kind.desc(), Trigger.key)
    for trigger in db.session.scalars(rules):
        if "~" in trigger.key:
            continue  # history of an employee who left
        target = trigger.target
        workflow = workflow_of(target)
        plan = plans.get(workflow) if workflow else None
        if plan is not None:
            what = plan.name
            ids = [step.member_id for step in plan.steps]
        else:
            what = target.get("title") or (workflow or trigger.key).replace("_", " ").capitalize()
            member_id = target.get("member_id")
            ids = [uuid.UUID(member_id)] if member_id else []
        doers = [members[each] for each in ids if each in members]
        if doers and all(each.status == "retired" for each in doers):
            continue
        off = bool(target.get(OFF_BY_OWNER))
        found.append(
            Recipe(
                key=trigger.key,
                enabled=trigger.enabled,
                when=_when(trigger),
                what=what,
                who=list(dict.fromkeys(each.display_name for each in doers)),
                waits_for_a_post=bool(workflow) and plan is None and not off,
            )
        )
    return found


def switch(company_id: uuid.UUID, key: str, enabled: bool, *, actor: Actor) -> Recipe:
    with transaction():
        trigger = db.session.scalar(
            scoped(Trigger, company_id).where(Trigger.key == key).with_for_update()
        )
        if trigger is None or "~" in key:
            raise NotFoundError("We could not find that.", code="recipe_not_found")
        target = dict(trigger.target)
        if enabled:
            target.pop(OFF_BY_OWNER, None)
            if trigger.kind == "schedule" and trigger.cron:
                # From now on, without doing what it missed
                trigger.next_run_at = next_due(
                    trigger.cron, get_company(company_id).timezone, now_utc()
                )
        else:
            target[OFF_BY_OWNER] = True
        trigger.target = target
        trigger.enabled = enabled
        details = {"rule": key, "enabled": enabled}
        audit(
            company_id,
            "trigger.switched",
            actor=actor,
            target_type="trigger",
            target_id=trigger.id,
            details=details,
        )
        emit_event(company_id, "trigger.switched", details)
        announce(company_id, "trigger.switched")
    return next(each for each in list_recipes(company_id) if each.key == key)
