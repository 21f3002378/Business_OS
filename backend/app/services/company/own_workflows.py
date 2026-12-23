"""Your own version of a workflow (sprint 47, S47-04, D302).

The owner never copies a workflow (a copy would start on the same events and the work would be
done twice): he makes his own version of the same one. He may change only what its file allows:
a setting of ``may_change`` within its bounds (never an amount), an optional step switched off,
and a wait added to a step ("this step also waits for ..."). A wait the file set is never removed.
The new body is checked like a file (``check_workflow``), kept as a version in ``definitions``,
and becomes the company's workflow row in the same transaction. Runs started before keep the
version they started with (S47-02, D301). This module knows no industry.
"""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine import workflows
from app.engine.catalog.workflow_doc import AMOUNT, CallStep, JobStep, WaitStep, WorkflowDoc
from app.extensions import db
from app.models.definitions import Definition
from app.models.work import Workflow
from app.services.company import definitions

KIND = "workflow"
MOST_WAITS = 5


class Values(BaseModel):
    """What the owner may change. Each part may be left out; then it stays as in use."""

    model_config = ConfigDict(extra="forbid")

    # Only the settings given change
    settings: dict[str, StrictInt] = Field(default_factory=dict)
    # Every step that is off; the other optional steps are on
    off: list[str] | None = None
    # For each step given, the waits the owner adds to the file's own
    waits: dict[str, list[str]] | None = None


def _row(company_id: uuid.UUID, key: str, *, lock: bool = False) -> Workflow:
    query = scoped(Workflow, company_id).where(Workflow.key == key)
    row = db.session.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise NotFoundError("We could not find that workflow.", code="workflow_not_found")
    return row


def in_use(company_id: uuid.UUID, key: str) -> tuple[dict[str, Any], int, Definition | None]:
    """The body and version in use, and its row of ``definitions`` (none: as it came)."""
    found = definitions.active(company_id, KIND, key)
    if found is not None:
        return found.body, found.version, found
    row = _row(company_id, key)
    return dict(row.definition), row.version, None


def _file_waits(doc: WorkflowDoc) -> dict[str, list[str]]:
    from app.engine.catalog.workflow_files import files

    file = files().get(doc.key) or doc
    return {step.key: list(step.after) for step in file.steps}


def build(
    company_id: uuid.UUID, key: str, values: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The body in use and the new body made from it with the owner's values. Anything the file
    does not allow is refused with a sentence; nothing is saved."""
    try:
        asked = Values.model_validate(values)
    except ValidationError as error:
        raise ValidationFailedError(definitions.first_error(error)) from error
    before, _, _ = in_use(company_id, key)
    doc = WorkflowDoc.model_validate(before)
    may = {each.key: each for each in workflows.may_change_of(doc)}
    body = doc.model_dump(mode="json")
    if not doc.may_change and may:
        body["may_change"] = [each.model_dump(mode="json") for each in may.values()]
    settings = dict(body["settings"])
    for name, value in asked.settings.items():
        allowed = may.get(name)
        if allowed is None:
            if name.endswith(AMOUNT):
                raise ValidationFailedError("An amount cannot be changed here.")
            raise ValidationFailedError(f"{name.replace('_', ' ').capitalize()} cannot be changed.")
        if not allowed.lowest <= value <= allowed.highest:
            raise ValidationFailedError(
                f"Choose a number from {allowed.lowest} to {allowed.highest}."
            )
        settings[name] = value
    body["settings"] = settings
    steps = [dict(step) for step in body["steps"]]
    by_key = {step["key"]: step for step in steps}
    if asked.off is not None:
        for name in asked.off:
            step = by_key.get(name)
            if step is None:
                raise ValidationFailedError(f"There is no step {name!r}.")
            if step.get("kind", "work") != "work" or not step.get("optional"):
                raise ValidationFailedError(
                    f"{definitions.step_name(step)}: only a step that may be left out can be "
                    "switched off."
                )
        for step in steps:
            if step.get("kind", "work") == "work":
                step["off"] = step["key"] in asked.off
    if asked.waits is not None:
        fixed = _file_waits(doc)
        for name, extra in asked.waits.items():
            step = by_key.get(name)
            if step is None:
                raise ValidationFailedError(f"There is no step {name!r}.")
            if len(extra) > MOST_WAITS:
                raise ValidationFailedError(f"At most {MOST_WAITS} more waits for one step.")
            for other in extra:
                if other not in by_key or other == name:
                    raise ValidationFailedError(
                        f"{definitions.step_name(step)} cannot wait for {other!r}."
                    )
            step["after"] = list(dict.fromkeys([*fixed.get(name, []), *extra]))
    # A wait the file set is never removed (D302)
    fixed = _file_waits(doc)
    for step in steps:
        missing = set(fixed.get(step["key"], [])) - set(step.get("after") or [])
        if missing:
            raise ValidationFailedError(
                f"{definitions.step_name(step)} must still wait for what its file says."
            )
    body["steps"] = steps
    return before, definitions.checked(company_id, KIND, key, body)


def preview(
    company_id: uuid.UUID, key: str, values: dict[str, Any], language: str = "en"
) -> dict[str, list[str]]:
    """What would change, in code's words, and what is wrong. Nothing is saved."""
    try:
        before, after = build(company_id, key, values)
    except AppError as error:
        return {"lines": [], "problems": [error.message]}
    lines = definitions.differences(KIND, before, after, language)
    if not lines:
        return {
            "lines": [],
            "problems": [definitions.said("refusals", "nothing_changed", language)],
        }
    return {"lines": lines, "problems": []}


def save_version(
    company_id: uuid.UUID, key: str, values: dict[str, Any], *, actor: Actor
) -> Definition:
    """The owner's press **Save as version N**."""
    with transaction():
        definitions.lock(company_id)
        _, body = build(company_id, key, values)
        return apply(company_id, key, body, actor=actor)


def apply(
    company_id: uuid.UUID,
    key: str,
    body: dict[str, Any],
    *,
    actor: Actor,
    based_on: str | None = None,
    went_back: int | None = None,
) -> Definition:
    """Keep the body as the next version and make it the company's workflow: its row, its rules.
    One transaction; runs started before keep their version."""
    from app.services.company import posts

    with transaction():
        definitions.lock(company_id)
        row = _row(company_id, key, lock=True)
        new = definitions.save(
            company_id, KIND, key, body, actor=actor, based_on=based_on, went_back=went_back
        )
        row.definition = new.body
        row.version = new.version
        posts.refresh_workflows(company_id, actor=actor)
        details = {"key": key, "version": new.version}
        audit(
            company_id,
            "workflow.version_saved",
            actor=actor,
            target_type="workflow",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, "workflow.version_saved", details)
        return new


def set_one(
    company_id: uuid.UUID, key: str, name: str, value: int, *, actor: Actor
) -> Definition | None:
    """One setting (the CEO's card, the follow-up page): a new version, and the old event
    ``workflow.setting_changed``. The same value again changes nothing."""
    found = workflows.settings_of(company_id, key).get(name)
    if found is None:
        raise NotFoundError("We could not find that.", code="setting_not_found")
    allowed, before = found
    if not allowed.lowest <= value <= allowed.highest:
        raise ValidationFailedError(f"Choose a number from {allowed.lowest} to {allowed.highest}.")
    if value == before:
        return None
    with transaction():
        definitions.lock(company_id)
        _, body = build(company_id, key, {"settings": {name: value}})
        new = apply(company_id, key, body, actor=actor)
        details = {"setting": f"{key}.{name}", "before": before, "after": value}
        audit(
            company_id,
            "workflow.setting_changed",
            actor=actor,
            target_type="workflow",
            target_id=_row(company_id, key).id,
            details=details | {"version": new.version},
        )
        emit_event(company_id, "workflow.setting_changed", details)
        announce(company_id, "workflow.setting_changed")
        return new


# --- The card on the page of workflows ----------------------------------------------------------


def _numbers(doc: WorkflowDoc) -> dict[str, int]:
    """Steps with the same number happen at the same time (the file check refused circles)."""
    numbers: dict[str, int] = {}
    left = list(doc.steps)
    while left:
        ready = [step for step in left if all(key in numbers for key in step.after)]
        if not ready:
            break
        for step in ready:
            numbers[step.key] = 1 + max((numbers[key] for key in step.after), default=0)
        left = [step for step in left if step.key not in numbers]
    return numbers


def card_of(company_id: uuid.UUID, key: str, language: str = "en") -> dict[str, Any]:
    """A workflow in plain words: who does what in which order, what starts it, the settings it
    allows with the value in use, the steps that may be switched off, the version in use."""
    row = _row(company_id, key)
    body, version, found = in_use(company_id, key)
    doc = WorkflowDoc.model_validate(body)
    members = workflows.members_by_role(company_id)
    numbers = _numbers(doc)
    fixed = _file_waits(doc)

    def said(line: str, **values: Any) -> str:
        return definitions.said("workflow_card", line, language, **values)

    steps = []
    for step in sorted(doc.steps, key=lambda each: numbers.get(each.key, 0)):
        number = numbers.get(step.key, 0)
        name = definitions.step_name(step.model_dump(mode="json"))
        if isinstance(step, JobStep):
            line = said("job", number=number, title=name)
        elif isinstance(step, WaitStep):
            line = said("wait", number=number, title=name.lower())
        elif isinstance(step, CallStep):
            line = said("call", number=number, title=name)
        else:
            member = members.get(step.role)
            who = member.display_name if member else said("nobody")
            title = workflows._title(member, step.task_type) if member else name
            line = said("work", number=number, name=who, title=title)
        optional = getattr(step, "optional", False)
        off = getattr(step, "off", False)
        if off:
            line = f"{line} ({said('off')})"
        steps.append(
            {
                "key": step.key,
                "kind": getattr(step, "kind", "work"),
                "number": number,
                "name": name,
                "line": line,
                "optional": optional,
                "off": off,
                "after": list(step.after),
                "fixed_after": fixed.get(step.key, []),
            }
        )
    last = 1 + max(numbers.values(), default=0)
    leader = members.get(doc.lead.role)
    lead_line = said(
        "lead",
        number=last,
        name=leader.display_name if leader else said("nobody"),
        title=workflows._title(leader, doc.lead.task_type) if leader else doc.title,
    )
    units = definitions.words()["units"]
    settings = [
        {
            "key": each.key,
            "label": (each.hi if language == "hi" and each.hi else each.label),
            "unit": each.unit,
            "unit_label": units[each.unit].get(language) or units[each.unit]["en"],
            "lowest": each.lowest,
            "highest": each.highest,
            "default": each.default,
            "value": int(doc.settings.get(each.key, each.default)),
        }
        for each in workflows.may_change_of(doc)
    ]
    as_it_came = found is None
    return {
        "key": key,
        "title": doc.title,
        "version": version,
        "as_it_came": as_it_came,
        "label": definitions.said(
            "origin", "as_it_came" if as_it_came else "yours", language, version=version
        ),
        "enabled": row.enabled,
        "starts_when": [rule.label for rule in doc.starts_when]
        + [rule.label for rule in doc.schedules]
        or [said("by_hand")],
        "steps": steps,
        "lead": lead_line,
        "settings": settings,
        "switchable": [step["key"] for step in steps if step["optional"]],
    }


def cards(company_id: uuid.UUID, language: str = "en") -> list[dict[str, Any]]:
    keys = db.session.scalars(
        scoped(Workflow, company_id).with_only_columns(Workflow.key).order_by(Workflow.key)
    )
    return [card_of(company_id, key, language) for key in keys]
