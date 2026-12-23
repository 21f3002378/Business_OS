"""The company's own step lists, checklists and text plans (sprint 47, S47-03, D304).

**Make your own copy** keeps the file as version 1 of the company. A change is checked against
what ``catalog/company/own_lists.json`` allows and saved as the next version through
``definitions.save``. A point of a checklist that code checks (``code:...``) stays as the file has
it. The abilities read the company's newest version (an own post a pinned one), else the file.
This module knows no industry.
"""

from __future__ import annotations

import json
import re
import uuid
from functools import lru_cache
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.task_kinds import ability_key
from app.engine.abilities import lists
from app.engine.abilities.check import _cues
from app.engine.catalog.paths import catalog_file
from app.extensions import db
from app.models.definitions import Definition
from app.models.org import Member
from app.services.company import definitions
from app.services.work import tasks

KINDS = lists.KINDS
CODE = "code:"


@lru_cache(maxsize=1)
def data() -> dict[str, Any]:
    return json.loads(catalog_file("company", "own_lists.json").read_text(encoding="utf-8"))


def field_label(name: str) -> dict[str, str]:
    return data()["fields"].get(name) or {"en": name.replace("_", " ").capitalize()}


_BOUNDS = data()["bounds"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StepIn(_Strict):
    key: str | None = None
    title: Annotated[Short, StringConstraints(max_length=_BOUNDS["step_title"])]
    days: int = Field(ge=_BOUNDS["days"][0], le=_BOUNDS["days"][1])
    skill: Annotated[str, StringConstraints(strip_whitespace=True, max_length=_BOUNDS["skill"])] = (
        ""
    )


class StepsValues(_Strict):
    title: Annotated[Short, StringConstraints(max_length=_BOUNDS["title"])] | None = None
    steps: list[StepIn] | None = Field(
        default=None, min_length=_BOUNDS["steps"][0], max_length=_BOUNDS["steps"][1]
    )


class PointIn(_Strict):
    key: str | None = None
    text: Annotated[Short, StringConstraints(max_length=_BOUNDS["point"])]


class ChecklistValues(_Strict):
    title: Annotated[Short, StringConstraints(max_length=_BOUNDS["title"])] | None = None
    items: list[PointIn] | None = Field(
        default=None, min_length=_BOUNDS["points"][0], max_length=_BOUNDS["points"][1]
    )


NeverWord = Annotated[Short, StringConstraints(max_length=_BOUNDS["never_word"])]


class TextValues(_Strict):
    about: Annotated[Short, StringConstraints(max_length=_BOUNDS["about"])] | None = None
    longest: int | None = Field(default=None, ge=_BOUNDS["longest"][0], le=_BOUNDS["longest"][1])
    fewest_sentences: int | None = Field(
        default=None, ge=_BOUNDS["sentences"][0], le=_BOUNDS["sentences"][1]
    )
    most_sentences: int | None = Field(
        default=None, ge=_BOUNDS["sentences"][0], le=_BOUNDS["sentences"][1]
    )
    never_say: list[NeverWord] | None = Field(default=None, max_length=_BOUNDS["never_say"])


_VALUES: dict[str, type[_Strict]] = {
    "steps": StepsValues,
    "checklist": ChecklistValues,
    "text": TextValues,
}


def _kind(kind: str) -> str:
    if kind not in KINDS:
        raise NotFoundError("We could not find that.", code="list_not_found")
    return kind


def _values(kind: str, values: dict[str, Any]) -> Any:
    try:
        return _VALUES[kind].model_validate(values)
    except ValidationError as error:
        raise ValidationFailedError(definitions.first_error(error)) from error


def _slug(words: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", words.casefold()).strip("_")
    return slug if slug and slug[0].isalpha() else f"x_{slug}".strip("_")


def _new_key(taken: set[str], words: str, most: int = 40) -> str:
    base = f"{lists.OWN}{_slug(words)}"[: most - 3].rstrip("_")
    key, number = base, 2
    while key in taken:
        key, number = f"{base}_{number}", number + 1
    return key


# --- Changing -----------------------------------------------------------------------------------


def _changed_steps(body: dict[str, Any], asked: StepsValues) -> dict[str, Any]:
    new = dict(body)
    if asked.title is not None:
        new["title"] = asked.title
    if asked.steps is not None:
        old = {step["key"]: step for step in body["steps"]}
        taken = set(old)
        steps = []
        for each in asked.steps:
            if each.key is not None and each.key not in old:
                raise ValidationFailedError(f"There is no step {each.key!r} to change.")
            kept = old.get(each.key) if each.key else None
            key = each.key or _new_key(taken, each.title)
            taken.add(key)
            # "when" and "always" are code's: as the file had them, none for a new step
            steps.append(
                {
                    "key": key,
                    "title": each.title,
                    "days": each.days,
                    "skill": each.skill,
                    "when": list(kept.get("when") or []) if kept else [],
                    "always": bool(kept.get("always")) if kept else False,
                }
            )
        new["steps"] = steps
    return new


def _changed_checklist(body: dict[str, Any], asked: ChecklistValues) -> dict[str, Any]:
    new = dict(body)
    if asked.title is not None:
        new["title"] = asked.title
    if asked.items is not None:
        old = {item["key"]: item for item in body["items"]}
        given = {each.key for each in asked.items if each.key}
        for item in body["items"]:
            if item["how"].startswith(CODE) and item["key"] not in given:
                raise ValidationFailedError(
                    f"{item['text']}: a point checked by the app cannot be removed."
                )
        taken = set(old)
        items = []
        for each in asked.items:
            if each.key is not None and each.key not in old:
                raise ValidationFailedError(f"There is no point {each.key!r} to change.")
            kept = old.get(each.key) if each.key else None
            if kept and kept["how"].startswith(CODE):
                if each.text != kept["text"]:
                    raise ValidationFailedError(
                        f"{kept['text']}: a point checked by the app cannot be changed."
                    )
                items.append(kept)
                continue
            key = each.key or _new_key(taken, each.text)
            taken.add(key)
            same = kept is not None and kept["text"] == each.text
            # The cue words are code's, made from the owner's text as for a client's wish
            cues = list(kept.get("cues") or []) if same else list(_cues(each.text))
            items.append({"key": key, "text": each.text, "how": "read", "cues": cues})
        new["items"] = items
    return new


def _changed_text(body: dict[str, Any], asked: TextValues) -> dict[str, Any]:
    new = dict(body)
    for name in ("about", "longest", "fewest_sentences", "most_sentences"):
        value = getattr(asked, name)
        if value is not None:
            new[name] = value
    if asked.never_say is not None:
        new["never_say"] = list(dict.fromkeys(asked.never_say))
    fewest, most = new.get("fewest_sentences"), new.get("most_sentences")
    if fewest is not None and most is not None and fewest > most:
        raise ValidationFailedError("The fewest sentences cannot be more than the most.")
    return new


_CHANGES = {"steps": _changed_steps, "checklist": _changed_checklist, "text": _changed_text}


def changed_body(kind: str, body: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    """The new body: only what ``own_lists.json`` allows; anything else is refused."""
    return _CHANGES[_kind(kind)](body, _values(kind, values))


def copy(company_id: uuid.UUID, kind: str, file_key: str, *, actor: Actor) -> Definition:
    """**Make your own copy**: the file, as the company's version 1, in use."""
    file = lists.file_of(_kind(kind), file_key)
    if file is None:
        raise NotFoundError("We could not find that.", code="list_not_found")
    return definitions.keep_copy(
        company_id,
        kind,
        file_key,
        file.model_dump(mode="json"),
        actor=actor,
        based_on=f"file:{file_key}",
    )


def change(
    company_id: uuid.UUID, kind: str, key: str, values: dict[str, Any], *, actor: Actor
) -> Definition:
    """The owner's **Save**: the next version (the first change of a file keeps the file as the
    version before it)."""
    found = definitions.body_in_use(company_id, _kind(kind), key)
    if found is None:
        raise NotFoundError("We could not find that.", code="list_not_found")
    row = definitions.active(company_id, kind, key)
    return definitions.save(
        company_id,
        kind,
        key,
        changed_body(kind, found[0], values),
        actor=actor,
        attributes=dict(row.attributes or {}) if row else None,
    )


def new_plan(
    company_id: uuid.UUID, title: str, values: dict[str, Any], *, actor: Actor
) -> Definition:
    """A text plan of the company's own (``own_`` + a slug), from the plain template."""
    title = " ".join(str(title).split())
    if not 1 <= len(title) <= _BOUNDS["plan_title"]:
        raise ValidationFailedError(f"A title has 1 to {_BOUNDS['plan_title']} letters.")
    template = json.loads(
        catalog_file("texts", f"{data()['new_plan']}.json").read_text(encoding="utf-8")
    )
    taken = set(
        db.session.scalars(
            scoped(Definition, company_id)
            .with_only_columns(Definition.key)
            .where(Definition.kind == "text")
        )
    )
    key = _new_key(taken | _file_keys("text"), title)
    body = changed_body("text", template, values)
    return definitions.keep_copy(
        company_id,
        "text",
        key,
        body,
        actor=actor,
        based_on=f"template:{data()['new_plan']}",
        attributes={"title": title},
    )


def _file_keys(kind: str) -> set[str]:
    folder = {"steps": "steps", "checklist": "checklists", "text": "texts"}[kind]
    return {path.stem for path in catalog_file(folder).glob("*.json")}


# --- Reading ------------------------------------------------------------------------------------


def _used_by(company_id: uuid.UUID) -> dict[tuple[str, str], list[str]]:
    """The lists the company's AI posts read, with the titles of the posts."""
    from app.services.records import forms

    order = forms.form_row(company_id, forms.ORDER)
    form_steps = lists.steps_for_form(order.based_on or "") if order else None
    found: dict[tuple[str, str], list[str]] = {}
    members = db.session.scalars(
        scoped(Member, company_id).where(Member.kind == "ai", Member.status != "retired")
    )
    for member in members:
        spec = tasks.spec_doc(member)
        if spec is None:
            continue
        for work in spec.task_types:
            settings = work.settings or {}
            ability = ability_key(work.key)
            pairs = []
            if ability in ("ab.write", "ab.chase") and settings.get("plan"):
                pairs.append(("text", settings["plan"]))
            elif ability == "ab.check" and settings.get("checklist"):
                pairs.append(("checklist", settings["checklist"]))
            elif ability == "ab.plan_steps":
                pairs.append(("steps", settings.get("steps") or form_steps or "general_job"))
            for pair in pairs:
                titles = found.setdefault(pair, [])
                if member.title not in titles:
                    titles.append(member.title)
    return found


def _title(kind: str, key: str, body: dict[str, Any], row: Definition | None) -> str:
    if kind != "text":
        return str(body.get("title") or key)
    own = (row.attributes or {}).get("title") if row else None
    return own or key.removeprefix(lists.OWN).replace("_", " ").capitalize()


def summary(
    company_id: uuid.UUID, kind: str, key: str, language: str = "en", used_by=()
) -> dict[str, Any]:
    row = definitions.active(company_id, kind, key)
    found = definitions.body_in_use(company_id, kind, key)
    if found is None:
        raise NotFoundError("We could not find that.", code="list_not_found")
    body, version = found
    as_it_came = row is None or (
        (row.based_on or "").startswith("file:") and row.change[:1] == [{"word": "first"}]
    )
    labels = data()["kinds"][kind]
    return {
        "kind": kind,
        "kind_label": labels.get(language) or labels["en"],
        "key": key,
        "title": _title(kind, key, body, row),
        "version": version,
        "state": row.state if row else "active",
        "as_it_came": as_it_came,
        "yours": row is not None,
        "label": definitions.said(
            "origin", "as_it_came" if as_it_came else "yours", language, version=version
        ),
        "used_by": list(used_by),
    }


def company_lists(company_id: uuid.UUID, language: str = "en") -> list[dict[str, Any]]:
    """Each list the company uses or owns: kind, key, title, version, state, where it came from,
    and which posts read it."""
    used = _used_by(company_id)
    owned = db.session.execute(
        scoped(Definition, company_id)
        .with_only_columns(Definition.kind, Definition.key)
        .where(Definition.kind.in_(KINDS))
        .distinct()
    ).all()
    pairs = list(dict.fromkeys([*used, *((kind, key) for kind, key in owned)]))
    found = []
    for kind, key in sorted(pairs, key=lambda pair: (KINDS.index(pair[0]), pair[1])):
        if definitions.body_in_use(company_id, kind, key) is None:
            continue
        found.append(summary(company_id, kind, key, language, used.get((kind, key), [])))
    return found


def one_list(company_id: uuid.UUID, kind: str, key: str, language: str = "en") -> dict[str, Any]:
    """A list for its editor: the summary, the body in use, the points the owner cannot change,
    and the labels and bounds of the page."""
    item = summary(
        company_id, _kind(kind), key, language, _used_by(company_id).get((kind, key), [])
    )
    body, _ = definitions.body_in_use(company_id, kind, key) or ({}, 0)
    locked = [
        each["key"] for each in body.get("items") or [] if str(each.get("how", "")).startswith(CODE)
    ]
    fields = {name: words.get(language) or words["en"] for name, words in data()["fields"].items()}
    return item | {
        "body": body,
        "locked": locked,
        "locked_label": data()["locked"].get(language) or data()["locked"]["en"],
        "fields": fields,
        "bounds": _BOUNDS,
    }
