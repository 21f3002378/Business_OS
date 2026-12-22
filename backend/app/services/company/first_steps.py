"""What a new owner does first, and which steps are done (sprint 12).

A step is marked done by itself: the check for each key is code that looks at the records. The
list is chosen by one answer, "do you sell already?". A company that exists from before has no
list. Everything the owner writes here is the owner's own words; nothing of it is read by an AI
except as the stop the CEO is told about.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from flask import current_app
from sqlalchemy import func, select

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor, audit
from app.core.scope import scoped
from app.core.transaction import transaction
from app.core.words import shortened
from app.engine.dispatcher import restart_schedules
from app.engine.packs import pack_fact
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.org import Member
from app.models.work import Trigger
from app.models.written import WrittenDown
from app.services.accounts.agreement import agreement_of
from app.services.company.companies import get_company
from app.services.talk.briefs import MORNING_BRIEF

START = "start"
LONGEST_WORDS = 600
NEEDED_BUYERS = 3
# What Aditi is told, when she is asked, of what stops the owner
STOPS = "stops"


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    help: str
    page: str
    done: bool


@dataclass(frozen=True)
class FirstSteps:
    active: bool
    stage: str | None
    stages: dict[str, str]
    steps: list[Step]
    next: Step | None
    needs: str
    stops: str
    # The schedules of a company that does not sell yet wait for "I have started"
    started: bool


def _file() -> dict:
    path = Path(current_app.config["BUILDER_DATA_DIR"]) / "first_steps.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _count(model, company_id: uuid.UUID, *where) -> int:
    rows = scoped(model, company_id).where(*where).subquery()
    return db.session.scalar(select(func.count()).select_from(rows)) or 0


def _contacts(kind: str, least: int) -> Callable[[uuid.UUID], bool]:
    return lambda company_id: _count(Contact, company_id, Contact.kind == kind) >= least


def _priced(company_id: uuid.UUID) -> bool:
    return pack_fact(company_id, "priced")


def _sold(company_id: uuid.UUID) -> bool:
    return (
        pack_fact(company_id, "sold")
        or _count(WrittenDown, company_id, WrittenDown.kind.in_(("sold", "came_in"))) > 0
    )


def _wrote(company_id: uuid.UUID) -> bool:
    return _count(WrittenDown, company_id) > 0


def _agreed(company_id: uuid.UUID) -> bool:
    found = agreement_of(company_id)
    return found.agreed or not found.needed


def _people(company_id: uuid.UUID) -> bool:
    return _count(Member, company_id, Member.kind == "human", Member.status != "retired") > 0


def _said(key: str) -> Callable[[uuid.UUID], bool]:
    return lambda company_id: bool(_start(get_company(company_id)).get(key))


# One check in code for each key; a key of the file without a check does not load
CHECKS: dict[tuple[str, str], Callable[[uuid.UUID], bool]] = {
    ("start", "buyers"): _contacts("customer", NEEDED_BUYERS),
    ("start", "price"): _priced,
    ("start", "needs"): _said("needs"),
    ("start", "stops"): _said(STOPS),
    ("start", "first_sale"): _sold,
    ("runs", "customers"): _contacts("customer", 1),
    ("runs", "price"): _priced,
    ("runs", "sellers"): _contacts("supplier", 1),
    ("runs", "sentence"): _wrote,
    ("runs", "ai_reads"): _agreed,
    ("runs", "people"): _people,
}


def _start(company: Company) -> dict:
    return dict(company.settings.get(START) or {})


def look(company_id: uuid.UUID) -> FirstSteps:
    company = get_company(company_id)
    saved = company.settings.get(START)
    stages = _file()["stages"]
    if saved is None or saved.get("hidden"):
        return FirstSteps(False, None, stages, [], None, "", "", True)
    stage = saved.get("stage")
    steps: list[Step] = []
    for each in _file()["steps"] if stage else []:
        if each["stage"] != stage:
            continue
        if each.get("pack") and each["pack"] not in _packs(company_id):
            continue
        if each.get("real_only") and company.is_sample:
            continue
        done = CHECKS[(stage, each["key"])](company_id)
        steps.append(Step(each["key"], each["title"], each["help"], each["page"], done))
    return FirstSteps(
        active=True,
        stage=stage,
        stages=stages,
        steps=steps,
        next=next((step for step in steps if not step.done), None),
        needs=saved.get("needs", ""),
        stops=saved.get(STOPS, ""),
        started=bool(saved.get("started", stage != "start")),
    )


def _packs(company_id: uuid.UUID) -> list[str]:
    from app.engine.packs import enabled_packs

    return enabled_packs(company_id)


def begin(company: Company) -> None:
    """A new company gets a list that waits for the owner's first answer."""
    settings = dict(company.settings)
    settings[START] = {"stage": None, "hidden": False}
    company.settings = settings


def _change(company_id: uuid.UUID, changes: dict, *, actor: Actor, action: str) -> Company:
    company = get_company(company_id)
    saved = company.settings.get(START)
    if saved is None:
        raise AppError("This company has no first steps.", code="no_first_steps", status=409)
    settings = dict(company.settings)
    settings[START] = {**saved, **changes}
    company.settings = settings
    audit(company_id, action, actor=actor, target_type="company", target_id=company_id)
    return company


def choose_stage(company_id: uuid.UUID, stage: str, *, actor: Actor) -> None:
    if stage not in _file()["stages"]:
        raise ValidationFailedError("Say whether you sell already or not.")
    with transaction():
        company = _change(
            company_id,
            {"stage": stage, "started": stage != START},
            actor=actor,
            action="first_steps.stage",
        )
        if stage == START:
            _pause_schedules(company, enabled=False)


def _pause_schedules(company: Company, *, enabled: bool) -> None:
    """Until the owner has started, only the morning brief runs by itself."""
    rules = scoped(Trigger, company.id).where(Trigger.kind == "schedule")
    for rule in db.session.scalars(rules):
        if rule.target.get("task_type") != MORNING_BRIEF:
            rule.enabled = enabled and not rule.target.get("off_by_owner")


def say(company_id: uuid.UUID, *, needs: str | None, stops: str | None, actor: Actor) -> None:
    changes = {}
    for key, text in ((("needs", needs)), ((STOPS, stops))):
        if text is not None:
            changes[key] = shortened(text.replace("\x00", ""), LONGEST_WORDS)
    with transaction():
        _change(company_id, changes, actor=actor, action="first_steps.said")


def started(company_id: uuid.UUID, *, actor: Actor) -> None:
    """ "I have started": the schedules of the employees switch on, from now on."""
    with transaction():
        company = _change(company_id, {"started": True}, actor=actor, action="first_steps.started")
        _pause_schedules(company, enabled=True)
        restart_schedules(company)


def hide(company_id: uuid.UUID, *, actor: Actor) -> None:
    with transaction():
        _change(company_id, {"hidden": True}, actor=actor, action="first_steps.hidden")


def what_stops(company_id: uuid.UUID) -> str:
    """The owner's own words, for the CEO to know. Empty when nothing was written."""
    return str(get_company(company_id).settings.get(START, {}).get(STOPS, ""))
