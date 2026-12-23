"""The versions of a company's own definitions (sprint 47, S47-01, S47-05, D300, D303).

A company keeps the owner's designs of posts and every version of its own workflows, step lists,
checklists and text plans in the table ``definitions``. A version is never edited and never
deleted. Built-in definitions stay files until a company first changes one; then the file's body
is kept as the first row (``retired``) and the change is the next one. **Go back to version N**
makes a new version with N's body. Every save and every go-back is the owner's press, audited,
with its event, in one transaction (D81). This module knows no industry.

Forms keep their own table (sprint 31); ``history`` and ``go_back`` read them with the same
words, so the page shows them alike.
"""

from __future__ import annotations

import contextlib
import json
import uuid
from collections.abc import Callable
from functools import lru_cache
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.abilities import lists
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.extensions import db
from app.models.company import Company
from app.models.definitions import KINDS, Definition
from app.models.forms import CompanyForm
from app.models.work import Workflow

LIST_KINDS = lists.KINDS
IN_USE = ("active", "probation")
FORM = "form"
# (company_id, key, body) -> the body as it is kept; raises ValidationFailedError with a sentence
Check = Callable[[uuid.UUID, str, dict[str, Any]], dict[str, Any]]
_checks: dict[str, Check] = {}


@lru_cache(maxsize=1)
def words() -> dict[str, Any]:
    return json.loads(catalog_file("company", "versions.json").read_text(encoding="utf-8"))


def said(group: str, key: str, language: str = "en", **values: Any) -> str:
    """One line of ``versions.json`` in the user's language, with code's values."""
    entry = words()[group][key]
    return (entry.get(language) or entry["en"]).format(**values)


def register_check(kind: str, check: Check) -> None:
    """The strict check of a kind that lives elsewhere (the own post's design, S47-06)."""
    _checks[kind] = check


def register() -> None:
    """At start: the abilities read the company's lists through this module (S47-03)."""
    lists.set_company_lists(_read_list)


# --- Reading ------------------------------------------------------------------------------------


def _rows(company_id: uuid.UUID, kind: str, key: str) -> list[Definition]:
    return list(
        db.session.scalars(
            scoped(Definition, company_id)
            .where(Definition.kind == kind, Definition.key == key)
            .order_by(Definition.version.desc())
        )
    )


def active(company_id: uuid.UUID, kind: str, key: str) -> Definition | None:
    """The newest version in use (``active`` or ``probation``)."""
    return db.session.scalar(
        scoped(Definition, company_id)
        .where(Definition.kind == kind, Definition.key == key, Definition.state.in_(IN_USE))
        .order_by(Definition.version.desc())
        .limit(1)
    )


def version_of(company_id: uuid.UUID, kind: str, key: str, version: int) -> Definition | None:
    return db.session.scalar(
        scoped(Definition, company_id).where(
            Definition.kind == kind, Definition.key == key, Definition.version == version
        )
    )


def newest(company_id: uuid.UUID, kind: str, key: str) -> Definition | None:
    """The newest version of any state (a post's draft too)."""
    return db.session.scalar(
        scoped(Definition, company_id)
        .where(Definition.kind == kind, Definition.key == key)
        .order_by(Definition.version.desc())
        .limit(1)
    )


def _read_list(
    company_id: uuid.UUID, kind: str, key: str, version: int | None
) -> tuple[dict[str, Any], int] | None:
    """The reader the abilities use: a pinned version, else the newest in use."""
    row = (
        version_of(company_id, kind, key, version)
        if version is not None
        else active(company_id, kind, key)
    )
    return (row.body, row.version) if row else None


def file_body(company_id: uuid.UUID, kind: str, key: str) -> tuple[dict[str, Any], int, str] | None:
    """What a company had before its first change: (body, version, based_on). For a workflow the
    company's own row, which is the version its runs recorded; for a list the file."""
    if kind == "workflow":
        row = db.session.scalar(scoped(Workflow, company_id).where(Workflow.key == key))
        if row is None:
            return None
        return dict(row.definition), row.version, f"file:{key}:{row.version}"
    if kind in LIST_KINDS:
        found = lists.file_of(kind, key)
        if found is None:
            return None
        return found.model_dump(mode="json"), 1, f"file:{key}"
    return None


def body_in_use(company_id: uuid.UUID, kind: str, key: str) -> tuple[dict[str, Any], int] | None:
    """The body in use and its version: the company's row, else the file."""
    row = active(company_id, kind, key)
    if row is not None:
        return row.body, row.version
    found = file_body(company_id, kind, key)
    return (found[0], found[1]) if found else None


# --- Checking -----------------------------------------------------------------------------------


def first_error(error: ValidationError) -> str:
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"])
    message = str(first["msg"]).removeprefix("Value error, ")
    return f"{where}: {message}" if where else message


def _model_body(model: type[BaseModel], body: dict[str, Any]) -> dict[str, Any]:
    try:
        return model.model_validate(body).model_dump(mode="json")
    except ValidationError as error:
        raise ValidationFailedError(first_error(error)) from error


def _check_workflow(company_id: uuid.UUID, key: str, body: dict[str, Any]) -> dict[str, Any]:
    from app.engine.catalog.workflow_files import WorkflowError, check_workflow

    try:
        doc = WorkflowDoc.model_validate(body)
    except ValidationError as error:
        raise ValidationFailedError(first_error(error)) from error
    if doc.key != key:
        raise ValidationFailedError(f"This is the workflow {doc.key!r}, not {key!r}.")
    try:
        check_workflow(doc)
    except WorkflowError as error:
        raise ValidationFailedError(str(error)) from error
    return doc.model_dump(mode="json")


_LIST_MODELS: dict[str, type[BaseModel]] = {
    "steps": lists.StepList,
    "checklist": lists.Checklist,
    "text": lists.TextPlan,
}


def checked(company_id: uuid.UUID, kind: str, key: str, body: dict[str, Any]) -> dict[str, Any]:
    """The body as it is kept, checked by its kind's model; anything unknown is refused."""
    if kind not in KINDS:
        raise ValidationFailedError(f"There is no kind {kind!r}.")
    if kind == "workflow":
        return _check_workflow(company_id, key, body)
    if kind in LIST_KINDS:
        return _model_body(_LIST_MODELS[kind], body)
    check = _checks.get(kind)
    if check is None:
        raise ValidationFailedError(f"A {kind} cannot be saved here yet.")
    return check(company_id, key, body)


def _comparable(kind: str, body: dict[str, Any]) -> dict[str, Any]:
    """A workflow's ``version`` field follows the row, and ``may_change`` comes from its file
    (a row from before sprint 47 has none): neither is a change of the owner's."""
    if kind == "workflow":
        with contextlib.suppress(ValidationError):
            body = WorkflowDoc.model_validate(body).model_dump(mode="json")
        return {
            name: value for name, value in body.items() if name not in ("version", "may_change")
        }
    return body


def same(kind: str, one: dict[str, Any] | None, other: dict[str, Any] | None) -> bool:
    if one is None or other is None:
        return False
    return _comparable(kind, one) == _comparable(kind, other)


# --- Saving -------------------------------------------------------------------------------------


def lock(company_id: uuid.UUID) -> None:
    """Two saves at once wait for each other: the second one sees the first one's version."""
    db.session.scalar(select(Company.id).where(Company.id == company_id).with_for_update())


def _made_by(actor: Actor) -> int | None:
    if actor.kind != "user" or actor.id is None:
        return None
    try:
        return int(actor.id)
    except ValueError:
        return None


def save(
    company_id: uuid.UUID,
    kind: str,
    key: str,
    body: dict[str, Any],
    *,
    actor: Actor,
    state: str = "active",
    based_on: str | None = None,
    exam: dict[str, Any] | None = None,
    went_back: int | None = None,
    attributes: dict[str, Any] | None = None,
) -> Definition:
    """The next version. The first change of a file keeps the file as the version before it.
    A body equal to the one in use is refused ("Nothing changed."). A new version in use makes
    the older ones in use ``retired``; a new draft makes older drafts ``retired``."""
    with transaction():
        lock(company_id)
        body = checked(company_id, kind, key, body)
        rows = _rows(company_id, kind, key)
        current = next((row for row in rows if row.state in IN_USE), None)
        file = None if rows else file_body(company_id, kind, key)
        if kind == "post":
            # A design is compared with its newest version, a draft too
            before = rows[0].body if rows else None
        else:
            before = current.body if current else (file[0] if file else None)
        if same(kind, before, body):
            raise ValidationFailedError(said("refusals", "nothing_changed"), code="nothing_changed")
        data_origin = "entered" if actor.kind == "user" else "system"
        if rows:
            version = rows[0].version + 1
        elif file is not None:
            first_body, first_version, first_based = file
            first = Definition(
                id=uuid.uuid4(),
                company_id=company_id,
                kind=kind,
                key=key,
                version=first_version,
                body=_kept_first(kind, first_body, first_version),
                state="retired",
                based_on=first_based,
                change=[{"word": "first"}],
                made_by=None,
                data_origin="system",
            )
            db.session.add(first)
            version = first_version + 1
            based_on = based_on or first_based
        else:
            version = 1
        retiring = IN_USE if state in IN_USE else ("draft",)
        for row in rows:
            if row.state in retiring:
                row.state = "retired"
        if kind == "workflow":
            body = body | {"version": version}
        change = ([{"word": "went_back", "version": went_back}] if went_back else []) + (
            differences_raw(kind, before, body) if before is not None else [{"word": "made"}]
        )
        row = Definition(
            id=uuid.uuid4(),
            company_id=company_id,
            kind=kind,
            key=key,
            version=version,
            body=body,
            state=state,
            based_on=based_on,
            change=change,
            exam=exam,
            made_by=_made_by(actor),
            attributes=attributes or {},
            data_origin=data_origin,
        )
        db.session.add(row)
        db.session.flush()
        details = {"kind": kind, "key": key, "version": version}
        audit(
            company_id,
            "definition.saved",
            actor=actor,
            target_type="definition",
            target_id=row.id,
            details=details | {"state": state},
        )
        emit_event(company_id, "definition.saved", details)
        return row


def keep_copy(
    company_id: uuid.UUID,
    kind: str,
    key: str,
    body: dict[str, Any],
    *,
    actor: Actor,
    based_on: str,
    attributes: dict[str, Any] | None = None,
) -> Definition:
    """**Make your own copy** (S47-03): the first version, in use at once, with the body of the
    file it came from (or of a template). Only when the company has no version of the key."""
    with transaction():
        lock(company_id)
        body = checked(company_id, kind, key, body)
        if _rows(company_id, kind, key):
            raise AppError("This company has its own copy already.", code="copy_exists", status=409)
        row = Definition(
            id=uuid.uuid4(),
            company_id=company_id,
            kind=kind,
            key=key,
            version=1,
            body=body,
            state="active",
            based_on=based_on,
            change=[{"word": "first"}] if based_on.startswith("file:") else [{"word": "made"}],
            made_by=_made_by(actor),
            attributes=attributes or {},
            data_origin="entered" if actor.kind == "user" else "system",
        )
        db.session.add(row)
        db.session.flush()
        details = {"kind": kind, "key": key, "version": 1}
        audit(
            company_id,
            "definition.saved",
            actor=actor,
            target_type="definition",
            target_id=row.id,
            details=details | {"state": "active", "copy": True},
        )
        emit_event(company_id, "definition.saved", details)
        return row


def _kept_first(kind: str, body: dict[str, Any], version: int) -> dict[str, Any]:
    if kind == "workflow":
        return body | {"version": version}
    return body


def go_back(
    company_id: uuid.UUID, kind: str, key: str, version: int, *, actor: Actor
) -> dict[str, Any]:
    """One press (D303): a new version with the body of version N. Runs started before keep
    theirs. A post's new version is a draft with N's exam: **Use this version** follows (S47-08).
    Returns {kind, key, from, to, new}."""
    if kind == FORM:
        from app.services.records import forms

        return forms.back_to(company_id, key, version, actor=actor)
    with transaction():
        lock(company_id)
        target = version_of(company_id, kind, key, version)
        current = active(company_id, kind, key)
        in_use = current.version if current else _file_version(company_id, kind, key)
        if version == in_use and (kind != "post" or current is not None):
            raise ValidationFailedError(said("refusals", "in_use"), code="version_in_use")
        if target is None:
            raise NotFoundError(said("refusals", "unknown_version"), code="version_not_found")
        based_on = f"version:{version}"
        if kind == "workflow":
            from app.services.company import own_workflows

            new = own_workflows.apply(
                company_id, key, target.body, actor=actor, based_on=based_on, went_back=version
            )
        elif kind == "post":
            new = save(
                company_id,
                kind,
                key,
                target.body,
                actor=actor,
                state="draft",
                based_on=based_on,
                exam=target.exam,
                went_back=version,
                attributes=dict(target.attributes or {}),
            )
        else:
            new = save(
                company_id,
                kind,
                key,
                target.body,
                actor=actor,
                based_on=based_on,
                went_back=version,
                attributes=dict(target.attributes or {}),
            )
        details = {"kind": kind, "key": key, "from": in_use, "to": version, "new": new.version}
        audit(
            company_id,
            "definition.went_back",
            actor=actor,
            target_type="definition",
            target_id=new.id,
            details=details,
        )
        emit_event(company_id, "definition.went_back", details)
        return details


def _file_version(company_id: uuid.UUID, kind: str, key: str) -> int | None:
    found = file_body(company_id, kind, key)
    return found[1] if found else None


# --- History ------------------------------------------------------------------------------------


def history(
    company_id: uuid.UUID, kind: str, key: str, language: str = "en"
) -> list[dict[str, Any]]:
    """Each version, newest first: its number, state, where it came from, who made it, when, and
    what changed in plain words. A workflow or a list never changed has one line, "Version 1, as
    it came", from the file; it is not written as a row."""
    if kind == FORM:
        return _form_history(company_id, key, language)
    if kind not in KINDS:
        raise NotFoundError("We could not find that.", code="definition_not_found")
    rows = _rows(company_id, kind, key)
    if not rows:
        found = file_body(company_id, kind, key)
        if found is None:
            raise NotFoundError("We could not find that.", code="definition_not_found")
        return [
            _line(
                language,
                version=found[1],
                state="active",
                as_it_came=True,
                made_by=None,
                made_on=None,
                change=[{"word": "first"}],
                based_on=found[2],
                exam=None,
            )
        ]
    return [
        _line(
            language,
            version=row.version,
            state=row.state,
            as_it_came=(row.based_on or "").startswith("file:")
            and row.change[:1] == [{"word": "first"}],
            made_by=row.made_by,
            made_on=row.created_at,
            change=row.change,
            based_on=row.based_on,
            exam=row.exam,
        )
        for row in rows
    ]


def _line(language: str, *, version, state, as_it_came, made_by, made_on, change, based_on, exam):
    return {
        "version": version,
        "state": state,
        "state_label": said("states", state, language),
        "label": said("origin", "as_it_came" if as_it_came else "yours", language, version=version),
        "as_it_came": as_it_came,
        "in_use": state in IN_USE,
        "made_by": made_by,
        "made_on": made_on,
        "based_on": based_on,
        "change": render(change, language),
        "exam": exam,
    }


def _form_history(company_id: uuid.UUID, key: str, language: str) -> list[dict[str, Any]]:
    rows = list(
        db.session.scalars(
            scoped(CompanyForm, company_id)
            .where(CompanyForm.key == key)
            .order_by(CompanyForm.version.desc())
        )
    )
    if not rows:
        raise NotFoundError("We could not find that.", code="definition_not_found")
    found = []
    for number, row in enumerate(rows):
        older = rows[number + 1] if number + 1 < len(rows) else None
        first = older is None
        change: list[dict[str, Any]] = [{"word": "first"}] if first else []
        if older is not None:
            change += _form_changes(older.fields, row.fields)
            if older.title != row.title:
                change.append({"word": "title", "before": older.title, "after": row.title})
        found.append(
            _line(
                language,
                version=row.version,
                state="active" if number == 0 else "retired",
                as_it_came=first,
                made_by=None,
                made_on=row.created_at,
                change=change,
                based_on=f"file:{row.based_on}" if row.based_on else None,
                exam=None,
            )
        )
    return found


def _form_changes(before: list[dict], after: list[dict]) -> list[dict[str, Any]]:
    old = {each["key"]: each for each in before}
    new = {each["key"]: each for each in after}
    items = [{"word": "point_added", "text": new[k]["label"]} for k in new if k not in old]
    items += [{"word": "point_removed", "text": old[k]["label"]} for k in old if k not in new]
    items += [
        {"word": "point_changed", "text": new[k]["label"]}
        for k in new
        if k in old and new[k] != old[k]
    ]
    return items


# --- Differences in plain words (S47-05) --------------------------------------------------------


def differences(
    kind: str, before: dict[str, Any], after: dict[str, Any], language: str = "en"
) -> list[str]:
    """What changed, in code's words: at most ``most_lines`` lines, then "and N more changes"."""
    return render(differences_raw(kind, before, after), language)


def render(items: list[dict[str, Any]], language: str = "en") -> list[str]:
    most = int(words()["most_lines"])
    lines = [_said_item(item, language) for item in items]
    if len(lines) > most:
        rest = len(lines) - most
        return [*lines[:most], said("changes", "more", language, count=rest)]
    return lines


def _said_item(item: dict[str, Any], language: str) -> str:
    values = {name: value for name, value in item.items() if name != "word"}
    if language == "hi" and item.get("hi"):
        values["label"] = item["hi"]
    values.pop("hi", None)
    try:
        return said("changes", item["word"], language, **values)
    except (KeyError, IndexError):
        return said("changes", "other", language, text=item.get("word", ""))


def differences_raw(
    kind: str, before: dict[str, Any], after: dict[str, Any]
) -> list[dict[str, Any]]:
    """The items of what changed; kept with the version and said in the reader's language."""
    if kind == "workflow":
        return _workflow_changes(before, after)
    if kind == "post":
        return _post_changes(before, after)
    items = _title_change(before, after)
    if kind == "steps":
        items += _keyed_changes(before.get("steps") or [], after.get("steps") or [], "step")
    elif kind == "checklist":
        items += _keyed_changes(before.get("items") or [], after.get("items") or [], "point")
    elif kind == "text":
        items += _text_changes(before, after)
    return items


def _title_change(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    if before.get("title") != after.get("title"):
        return [{"word": "title", "before": before.get("title"), "after": after.get("title")}]
    return []


def _keyed_changes(before: list[dict], after: list[dict], what: str) -> list[dict[str, Any]]:
    field = "title" if what == "step" else "text"
    old = {each["key"]: each for each in before}
    new = {each["key"]: each for each in after}
    items = [{"word": f"{what}_added", "text": new[k][field]} for k in new if k not in old]
    items += [{"word": f"{what}_removed", "text": old[k][field]} for k in old if k not in new]
    items += [
        {"word": f"{what}_changed", "text": new[k][field]}
        for k in new
        if k in old and new[k] != old[k]
    ]
    return items


def _text_changes(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    from app.services.company.own_lists import field_label

    items: list[dict[str, Any]] = []
    if before.get("about") != after.get("about"):
        items.append({"word": "about"})
    for name in ("longest", "fewest_sentences", "most_sentences"):
        if before.get(name) != after.get(name):
            label = field_label(name)
            items.append(
                {
                    "word": "setting",
                    "label": label["en"],
                    "hi": label.get("hi"),
                    "before": before.get(name) if before.get(name) is not None else "-",
                    "after": after.get(name) if after.get(name) is not None else "-",
                }
            )
    old, new = list(before.get("never_say") or []), list(after.get("never_say") or [])
    items += [{"word": "never_added", "text": word} for word in new if word not in old]
    items += [{"word": "never_removed", "text": word} for word in old if word not in new]
    return items


def step_name(step: dict[str, Any]) -> str:
    """A step of a workflow in plain words, from what it does (code's words)."""
    kind = step.get("kind", "work")
    raw = {
        "work": step.get("task_type", ""),
        "job": step.get("job", ""),
        "wait": step.get("event_type", ""),
        "workflow": step.get("workflow", ""),
    }.get(kind, step.get("key", ""))
    return str(raw).rsplit(".", 1)[-1].replace("_", " ").capitalize() or step.get("key", "")


def _workflow_changes(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    may = {
        each["key"]: each
        for each in [*(before.get("may_change") or []), *(after.get("may_change") or [])]
    }
    old_settings, new_settings = before.get("settings") or {}, after.get("settings") or {}
    for name in dict.fromkeys([*old_settings, *new_settings]):
        default = may.get(name, {}).get("default")
        was, now = old_settings.get(name, default), new_settings.get(name, default)
        if was != now:
            entry = may.get(name, {})
            items.append(
                {
                    "word": "setting",
                    "label": entry.get("label") or name.replace("_", " ").capitalize(),
                    "hi": entry.get("hi"),
                    "before": was,
                    "after": now,
                }
            )
    old_steps = {step["key"]: step for step in before.get("steps") or []}
    for step in after.get("steps") or []:
        was = old_steps.get(step["key"])
        if was is None:
            continue
        if bool(was.get("off")) != bool(step.get("off")):
            word = "step_off" if step.get("off") else "step_on"
            items.append({"word": word, "step": step_name(step)})
        names = {key: step_name(old_steps[key]) for key in old_steps}
        for other in step.get("after") or []:
            if other not in (was.get("after") or []):
                items.append(
                    {
                        "word": "wait_added",
                        "step": step_name(step),
                        "other": names.get(other, other),
                    }
                )
        for other in was.get("after") or []:
            if other not in (step.get("after") or []):
                items.append(
                    {
                        "word": "wait_removed",
                        "step": step_name(step),
                        "other": names.get(other, other),
                    }
                )
    return items


def _post_changes(before: dict[str, Any], after: dict[str, Any]) -> list[dict[str, Any]]:
    """An own post's design (S47-06): read by field names, so a field it does not have is no
    change."""
    items = _title_change(before, after)
    if before.get("department") != after.get("department"):
        items.append(
            {
                "word": "department",
                "before": before.get("department"),
                "after": after.get("department"),
            }
        )
    if before.get("does") != after.get("does"):
        items.append({"word": "does"})
    old_works = {each.get("title"): each for each in before.get("works") or []}
    new_works = {each.get("title"): each for each in after.get("works") or []}
    items += [{"word": "work_added", "text": t} for t in new_works if t not in old_works]
    items += [{"word": "work_removed", "text": t} for t in old_works if t not in new_works]
    for title, work in new_works.items():
        was = old_works.get(title)
        if was is None or was == work:
            continue
        old_settings, new_settings = was.get("settings") or {}, work.get("settings") or {}
        pinned = [name for name in new_settings if name.endswith("_version")]
        for name in pinned:
            if old_settings.get(name) != new_settings.get(name):
                items.append(
                    {
                        "word": "list_version",
                        "text": title,
                        "before": old_settings.get(name),
                        "after": new_settings.get(name),
                    }
                )
        rest = {n: v for n, v in new_settings.items() if n not in pinned}
        if rest != {n: v for n, v in old_settings.items() if n not in pinned} or {
            n: v for n, v in was.items() if n != "settings"
        } != {n: v for n, v in work.items() if n != "settings"}:
            items.append({"word": "work_changed", "text": title})
    for name, added, removed in (
        ("lines", "line_added", "line_removed"),
        ("never", "never_added", "never_removed"),
    ):
        old, new = list(before.get(name) or []), list(after.get(name) or [])
        items += [{"word": added, "text": line} for line in new if line not in old]
        items += [{"word": removed, "text": line} for line in old if line not in new]
    old_examples, new_examples = before.get("examples") or [], after.get("examples") or []
    for number in range(1, max(len(old_examples), len(new_examples)) + 1):
        if number > len(old_examples):
            items.append({"word": "example_added", "number": number})
        elif number > len(new_examples):
            items.append({"word": "example_removed", "number": number})
        elif old_examples[number - 1] != new_examples[number - 1]:
            items.append({"word": "example_changed", "number": number})
    return items
