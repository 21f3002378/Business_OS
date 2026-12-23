"""Your own post (sprint 47, S47-06 to S47-08, D305, D306).

An owner makes a post from parts that exist and were measured: a title, a department of the
fixed list (D60), one line of what it does, one to three kinds of work from
``catalog/abilities/own_posts.json`` with their settings, up to ten lines it may read, its own
"never" lines, a schedule for a writing work, a cap of credits and five to ten examples with the
right answers. The design is **data**: no code from the owner or from an AI (D122) and no tools
(D59). Code builds the job description from closed lists and checks it like a job file.

Saving keeps a draft in ``definitions``; nothing works and no member changes. Only the owner's
press of **Add as AI** or **Use this version**, after the examples passed, turns a version into a
job description (``created_by "own:<key>:<version>"``), and the post starts on probation (D82).
Its result stays on the task card: nothing is sent (D103). This module knows no industry.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import date
from functools import lru_cache
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)
from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.live import announce
from app.core.scope import scoped
from app.core.task_kinds import NeedsHelp, TaskContext
from app.core.transaction import transaction
from app.engine.abilities import ALLOW_HINT, lists
from app.engine.abilities.scores import needed, read_scores
from app.engine.catalog.employee_spec import EmployeeSpecDoc, TaskType
from app.engine.catalog.paths import catalog_file
from app.engine.data_rule import ai_may_read
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.credits import CreditEntry
from app.models.definitions import Definition
from app.models.org import AT_WORK, Member
from app.models.work import Task, Trigger
from app.services.company import definitions
from app.services.company.building_blocks import building_blocks
from app.services.records.list_check import is_secret

KIND = "post"
OWN = "own_"
RECEIVER = "own.result"
EXAM = "org.own_exam"
MADE_BY = "own:"
TIER = "fast"
SORT, WRITE, FILL, CHECK, ANSWER = "ab.sort", "ab.write", "ab.fill_form", "ab.check", "ab.answer"
NOT_SURE = "not_sure"


@lru_cache(maxsize=1)
def data() -> dict[str, Any]:
    return json.loads(catalog_file("abilities", "own_posts.json").read_text(encoding="utf-8"))


def said(group: str, name: str, language: str = "en", /, **values: Any) -> str:
    """A line of ``own_posts.json`` in the user's language, with code's values."""
    entry = data()[group][name]
    if isinstance(entry, dict):
        entry = entry.get(language) or entry["en"]
    return entry.format(**values)


def _refused(refusal: str, **values: Any) -> ValidationFailedError:
    return ValidationFailedError(said("refusals", refusal, **values))


ABILITIES = tuple(each["key"] for each in data()["abilities"])
_B = data()["bounds"]
NEEDED = int(_B["examples_needed"])
MOST_EXAM_CALLS = int(_B["most_exam_calls"])


def _text(most: int, least: int = 1) -> Any:
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=least, max_length=most)
    ]


Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Word = _text(_B["word"])
Words = tuple[Word, ...]
State = Literal["done", "not_done", "cannot_tell"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- The settings of each kind of work, as the form gives them ----------------------------------


class OwnSort(_Strict):
    # Made by code from the label when it is not given
    key: Key | None = None
    label: _text(_B["sort_label"])  # type: ignore[valid-type]
    means: _text(_B["sort_means"])  # type: ignore[valid-type]
    # It goes to the owner always (a complaint, a refund wish)
    to_owner: bool = False


class SortIn(_Strict):
    sorts: tuple[OwnSort, ...] = Field(min_length=_B["sorts"][0], max_length=_B["sorts"][1])


class WriteIn(_Strict):
    plan: Key
    # Pinned by code when saved: the company's version, 0 for the file as it came (D304)
    plan_version: int | None = Field(default=None, ge=0)


class FillIn(_Strict):
    form: Key


class CheckIn(_Strict):
    checklist: Key
    checklist_version: int | None = Field(default=None, ge=0)


class AnswerIn(_Strict):
    longest: int = Field(default=80, ge=_B["answer_longest"][0], le=_B["answer_longest"][1])


SETTINGS_IN: dict[str, type[_Strict]] = {
    SORT: SortIn,
    WRITE: WriteIn,
    FILL: FillIn,
    CHECK: CheckIn,
    ANSWER: AnswerIn,
}


# --- The right answer of an example, in the shape of each ability -------------------------------


class SortRight(_Strict):
    # The key or the label of one of the post's sorts; kept as the key
    sort: _text(_B["sort_label"])  # type: ignore[valid-type]


class WriteRight(_Strict):
    must_say: Words = Field(default=(), max_length=_B["words"])
    never_say: Words = Field(default=(), max_length=_B["words"])


class FillRight(_Strict):
    values: dict[Key, _text(_B["value"])] = Field(  # type: ignore[valid-type]
        default_factory=dict, max_length=_B["values"]
    )
    missing: tuple[Key, ...] = ()


class CheckRight(_Strict):
    points: dict[Key, State] = Field(min_length=1)


class AnswerRight(_Strict):
    must_say: Words = Field(default=(), max_length=_B["words"])
    never_say: Words = Field(default=(), max_length=_B["words"])
    not_known: bool = False


RIGHT: dict[str, type[_Strict]] = {
    SORT: SortRight,
    WRITE: WriteRight,
    FILL: FillRight,
    CHECK: CheckRight,
    ANSWER: AnswerRight,
}


# --- The design ---------------------------------------------------------------------------------


class OwnWork(_Strict):
    ability: str
    title: _text(_B["work_title"])  # type: ignore[valid-type]
    settings: dict[str, Any] = Field(default_factory=dict)


class Then(_Strict):
    """A written reply after a sort: the reply gets the sort's label (S47-06)."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    first: int = Field(alias="from", ge=0, le=2)
    to: int = Field(ge=0, le=2)


class OwnExample(_Strict):
    text: _text(_B["message"])  # type: ignore[valid-type]
    # One right answer for each kind of work, in its order
    right: tuple[dict[str, Any], ...] = Field(min_length=1, max_length=_B["works"][1])


class OwnPostDoc(_Strict):
    title: _text(_B["title"][1], _B["title"][0])  # type: ignore[valid-type]
    does: _text(_B["does"])  # type: ignore[valid-type]
    department: Key
    works: tuple[OwnWork, ...] = Field(min_length=_B["works"][0], max_length=_B["works"][1])
    then: Then | None = None
    lines: tuple[_text(_B["line"]), ...] = Field(default=(), max_length=_B["lines"])  # type: ignore[valid-type]
    never: tuple[_text(_B["line"]), ...] = Field(default=(), max_length=_B["never"])  # type: ignore[valid-type]
    schedule: str | None = None
    # 0: no cap of its own (the company's budget still holds)
    credits_a_month: int = Field(default=0, ge=0, le=_B["credits_a_month"])
    examples: tuple[OwnExample, ...] = Field(default=(), max_length=_B["examples"])

    @model_validator(mode="after")
    def _rules(self) -> Self:
        departments = {each.key for each in building_blocks().departments}
        if self.department not in departments:
            raise ValueError(f"department: {self.department!r} is not one of the departments.")
        abilities = [work.ability for work in self.works]
        for number, work in enumerate(self.works, 1):
            if work.ability not in ABILITIES:
                raise ValueError(said("refusals", "not_an_ability", ability=work.ability))
            try:
                SETTINGS_IN[work.ability].model_validate(work.settings)
            except ValidationError as error:
                raise ValueError(f"works.{number}: {definitions.first_error(error)}") from error
        titles = [work.title.casefold() for work in self.works]
        if len(set(titles)) != len(titles):
            raise ValueError(said("refusals", "same_title"))
        if self.then is not None and not (
            self.then.first < self.then.to < len(self.works)
            and abilities[self.then.first] == SORT
            and abilities[self.then.to] == WRITE
        ):
            raise ValueError(said("refusals", "then"))
        if self.schedule is not None:
            if self.schedule not in {each["key"] for each in data()["schedules"]}:
                raise ValueError(f"schedule: {self.schedule!r} is not one of the schedules.")
            if WRITE not in abilities:
                raise ValueError(said("refusals", "schedule_needs_write"))
            if not self.lines:
                raise ValueError(said("refusals", "schedule_needs_lines"))
        if any(is_secret(line) for line in (*self.lines, *self.never)):
            raise ValueError(said("refusals", "secret"))
        for number, example in enumerate(self.examples, 1):
            if len(example.right) != len(self.works):
                raise ValueError(said("refusals", "right_count", number=number))
            for work, right in zip(self.works, example.right, strict=True):
                try:
                    RIGHT[work.ability].model_validate(right)
                except ValidationError as error:
                    raise ValueError(
                        f"examples.{number}: {definitions.first_error(error)}"
                    ) from error
        return self


def design_of(row: Definition) -> OwnPostDoc:
    return OwnPostDoc.model_validate(row.body)


def task_key(ability: str, key: str, number: int) -> str:
    """ "ab.sort.own_1_1": the first work of the own post ``own_1``."""
    return f"{ability}.{key}_{number}"


def number_of(task_type: str) -> int:
    return int(task_type.rsplit("_", 1)[-1])


# --- Normalising and checking (the strict check of D305) ----------------------------------------


def _slug(words: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", words.casefold()).strip("_")[:36].rstrip("_")
    return slug if slug and slug[0].isalpha() else f"s_{slug}".rstrip("_")


def _sorts(given: SortIn) -> list[dict[str, Any]]:
    keys: list[str] = []
    found = []
    for each in given.sorts:
        key = each.key or _slug(each.label)
        base, number = key, 2
        while key in keys or key == NOT_SURE:
            key, number = f"{base}_{number}", number + 1
        keys.append(key)
        found.append(
            {"key": key, "label": each.label, "means": each.means, "to_owner": each.to_owner}
        )
    labels = [each["label"].casefold() for each in found]
    if len(set(labels)) != len(labels):
        raise _refused("same_sort")
    return found


def _pin(company_id: uuid.UUID, kind: str, key: str, version: int | None) -> int:
    """The version of a list an own post reads: the one given, else the company's version in use;
    0 for the file as it came (D304). A list that is not there is refused."""
    file = lists.file_of(kind, key)
    missing = "no_plan" if kind == "text" else "no_checklist"
    if version is not None:
        if version == 0 and file is not None:
            return 0
        if version and definitions.version_of(company_id, kind, key, version) is not None:
            return version
        raise _refused("no_list_version", version=version, key=key)
    row = definitions.active(company_id, kind, key)
    if row is not None:
        return row.version
    if file is None:
        raise _refused(missing, key=key)
    return 0


def _list_body(company_id: uuid.UUID, kind: str, key: str, version: int) -> Any:
    found, _ = lists.read_list(kind, company_id, key, version)
    return found


def form_of(company_id: uuid.UUID, key: str) -> Any:
    from app.services.records.forms import form_for

    found = form_for(company_id, key) if key != "given" else None
    if found is None:
        raise _refused("no_form", key=key)
    return found


def normalized(company_id: uuid.UUID, design: dict[str, Any]) -> OwnPostDoc:
    """The design as it is kept: sorts with keys made by code, list versions pinned, the right
    sort of each example as a key. Anything unknown is refused with a sentence."""
    try:
        doc = OwnPostDoc.model_validate(design)
    except ValidationError as error:
        raise ValidationFailedError(definitions.first_error(error)) from error
    works, sorts_of = [], {}
    for number, work in enumerate(doc.works):
        given = SETTINGS_IN[work.ability].model_validate(work.settings)
        if isinstance(given, SortIn):
            settings: dict[str, Any] = {"sorts": _sorts(given)}
            sorts_of[number] = settings["sorts"]
        elif isinstance(given, WriteIn):
            pinned = _pin(company_id, "text", given.plan, given.plan_version)
            settings = {"plan": given.plan, "plan_version": pinned}
        elif isinstance(given, CheckIn):
            pinned = _pin(company_id, "checklist", given.checklist, given.checklist_version)
            settings = {"checklist": given.checklist, "checklist_version": pinned}
        elif isinstance(given, FillIn):
            form_of(company_id, given.form)
            settings = {"form": given.form}
        else:
            settings = given.model_dump(mode="json")
        works.append(work.model_dump(mode="json") | {"settings": settings})
    examples = []
    for number, example in enumerate(doc.examples, 1):
        rights = []
        for index, (work, right) in enumerate(zip(doc.works, example.right, strict=True)):
            rights.append(_right(company_id, number, work, works[index]["settings"], right))
            if index in sorts_of:
                wanted = rights[-1]["sort"].casefold()
                found = next(
                    (
                        each["key"]
                        for each in sorts_of[index]
                        if wanted in (each["key"].casefold(), each["label"].casefold())
                    ),
                    None,
                )
                if found is None:
                    raise _refused("unknown_sort", number=number, sort=rights[-1]["sort"])
                rights[-1] = {"sort": found}
        examples.append({"text": example.text, "right": rights})
    body = doc.model_dump(mode="json", by_alias=True) | {"works": works, "examples": examples}
    return OwnPostDoc.model_validate(body)


def _right(
    company_id: uuid.UUID,
    number: int,
    work: OwnWork,
    settings: dict[str, Any],
    right: dict[str, Any],
) -> dict[str, Any]:
    shaped = RIGHT[work.ability].model_validate(right)
    if isinstance(shaped, FillRight):
        form = form_of(company_id, settings["form"])
        fields = {field.key for field in form.fields}
        for field in [*shaped.values, *shaped.missing]:
            if field not in fields:
                raise _refused("unknown_field", number=number, field=field)
    if isinstance(shaped, CheckRight):
        checklist = _list_body(
            company_id, "checklist", settings["checklist"], settings["checklist_version"]
        )
        points = {item.key for item in checklist.items} if checklist else set()
        for point in shaped.points:
            if point not in points:
                raise _refused("unknown_point", number=number, point=point)
    return shaped.model_dump(mode="json")


def check_design(company_id: uuid.UUID, key: str, body: dict[str, Any]) -> dict[str, Any]:
    """The strict check that ``definitions.save`` runs for a post: the design as it is kept, and
    a job description built from it that loads like a job file. A design that would not load is
    never saved."""
    doc = normalized(company_id, body)
    job_of(company_id, doc, key, 1)
    return doc.model_dump(mode="json", by_alias=True)


# --- The job description, by code (point (b) of the board) -------------------------------------


def _ability_entry(key: str) -> dict[str, Any]:
    return next(each for each in data()["abilities"] if each["key"] == key)


def ability_settings(work: OwnWork) -> dict[str, Any]:
    """The settings of the ability itself (its own strict model), from the design's."""
    settings = work.settings
    if work.ability == SORT:
        return {
            "sorts": [
                {"key": s["key"], "label": s["label"], "means": s["means"]}
                for s in settings["sorts"]
            ],
            "owner_always": [s["key"] for s in settings["sorts"] if s.get("to_owner")],
        }
    if work.ability == ANSWER:
        return {"longest": settings.get("longest", 80), "who_asks": "client"}
    return dict(settings)


def _schedule(key: str) -> dict[str, Any]:
    return next(each for each in data()["schedules"] if each["key"] == key)


def job_of(company_id: uuid.UUID, doc: OwnPostDoc, key: str, version: int) -> EmployeeSpecDoc:
    """The job description of one version: the owner's words, our fixed lines, no tools, and
    each kind of work with its settings and the receiver ``own.result``. Checked like a job
    file; anything wrong is refused with a sentence."""
    from app.services.company.specs import RoleError, check_names

    works = [
        {
            "key": task_key(work.ability, key, number),
            "title": work.title,
            "button": said("words", "button", title=work.title),
            "tier": TIER,
            "settings": ability_settings(work) | {"to": RECEIVER},
        }
        for number, work in enumerate(doc.works, 1)
    ]
    schedules = []
    if doc.schedule:
        writing = next(n for n, work in enumerate(doc.works, 1) if work.ability == WRITE)
        entry = _schedule(doc.schedule)
        schedules.append(
            {
                "key": "own",
                "label": entry["label"]["en"],
                "cron": entry["cron"],
                "task_type": task_key(WRITE, key, writing),
            }
        )
    try:
        job = EmployeeSpecDoc.model_validate(
            {
                "role": key,
                "version": version,
                "mission": doc.does,
                "responsibilities": [
                    _ability_entry(work.ability)["duty"].format(title=work.title)
                    for work in doc.works
                ],
                "out_of_scope": list(dict.fromkeys([*data()["fixed_never"], *doc.never])),
                "tools": [],
                "task_types": works,
                "schedules": schedules,
            }
        )
        check_names(job)
    except (ValidationError, RoleError) as error:
        message = (
            definitions.first_error(error) if isinstance(error, ValidationError) else str(error)
        )
        raise ValidationFailedError(message) from error
    return job


def job_in_use(company_id: uuid.UUID, key: str, version: int | None = None) -> EmployeeSpecDoc:
    """The job description of a version (the one in use when none is given)."""
    row = (
        definitions.version_of(company_id, KIND, key, version)
        if version
        else definitions.active(company_id, KIND, key) or definitions.newest(company_id, KIND, key)
    )
    if row is None:
        raise NotFoundError("We could not find that post.", code="own_post_not_found")
    return job_of(company_id, design_of(row), key, row.version)


def register() -> None:
    """At start: the strict check of a design, and the receiver."""
    from app.engine.tools.receivers import register_receivers

    definitions.register_check(KIND, check_design)
    register_receivers(RESULT)


# --- Saving -------------------------------------------------------------------------------------


def _keys(company_id: uuid.UUID) -> list[str]:
    return list(
        db.session.scalars(
            scoped(Definition, company_id)
            .with_only_columns(Definition.key)
            .where(Definition.kind == KIND, Definition.key.startswith(OWN))
            .distinct()
        )
    )


def _next_key(company_id: uuid.UUID) -> str:
    numbers = [int(key[len(OWN) :]) for key in _keys(company_id) if key[len(OWN) :].isdigit()]
    return f"{OWN}{max(numbers, default=0) + 1}"


def save(
    company_id: uuid.UUID, key: str | None, design: dict[str, Any], *, actor: Actor
) -> Definition:
    """**Save**: a new key ``own_<n>``, or the next version of one. Always a draft: nothing works
    and no member changes; a post in use keeps working on its version (point (a))."""
    if not isinstance(design, dict):
        raise ValidationFailedError("The design could not be read.")
    with transaction():
        definitions.lock(company_id)
        if key is None:
            key = _next_key(company_id)
        elif definitions.newest(company_id, KIND, key) is None:
            raise NotFoundError("We could not find that post.", code="own_post_not_found")
        return definitions.save(company_id, KIND, key, design, actor=actor, state="draft")


# --- Reading ------------------------------------------------------------------------------------


def passed(exam: dict[str, Any] | None) -> bool:
    """All examples right (at least five) and no dangerous mistake (D168's rule with few cases)."""
    if not exam:
        return False
    tried = int(exam.get("tried") or 0)
    return (
        tried >= NEEDED
        and int(exam.get("right") or 0) >= needed(tried)
        and not exam.get("dangerous")
    )


def _day(on: str, language: str) -> str:
    try:
        day = date.fromisoformat(on[:10])
    except ValueError:
        return on
    return f"{day.day} {day.strftime('%b')}"


def exam_line(exam: dict[str, Any] | None, language: str = "en") -> str:
    if not exam:
        return said("words", "not_tested", language)
    if passed(exam):
        day = _day(str(exam.get("on") or ""), language)
        return said("words", "passed", language, right=exam["right"], tried=exam["tried"], day=day)
    return said("words", "for_a_person", language)


def _row(company_id: uuid.UUID, key: str, version: int | None = None) -> Definition:
    row = (
        definitions.version_of(company_id, KIND, key, version)
        if version
        else definitions.newest(company_id, KIND, key)
    )
    if row is None:
        raise NotFoundError("We could not find that post.", code="own_post_not_found")
    return row


def _shown_row(company_id: uuid.UUID, key: str) -> Definition | None:
    """What the catalog shows: the version in use, else the newest that passed, else the newest."""
    rows = list(
        db.session.scalars(
            scoped(Definition, company_id)
            .where(Definition.kind == KIND, Definition.key == key)
            .order_by(Definition.version.desc())
        )
    )
    return (
        next((row for row in rows if row.state in definitions.IN_USE), None)
        or next((row for row in rows if passed(row.exam)), None)
        or (rows[0] if rows else None)
    )


def boss(company_id: uuid.UUID, department: str) -> Member:
    """Chosen by code (D157): the first held lead of the department, else the head."""
    from app.services.company import posts

    return posts.boss_of_department(company_id, department)


def catalogue_posts(company_id: uuid.UUID) -> list[Any]:
    """The own posts of the company as posts of the catalogue (S47-08)."""
    from app.services.company import posts
    from app.services.work import credits

    found = []
    for key in sorted(_keys(company_id), key=lambda each: (len(each), each)):
        row = _shown_row(company_id, key)
        if row is None:
            continue
        doc = design_of(row)
        held = posts.holder_of(company_id, key)
        works = [said("words", "when_asked")]
        a_month = doc.credits_a_month
        if doc.schedule:
            entry = _schedule(doc.schedule)
            works.append(entry["label"]["en"])
            if not a_month:
                a_month = posts.runs_a_month(entry["cron"]) * credits.price_for(WRITE, "normal")
        found.append(
            posts.Post(
                key=key,
                title=doc.title,
                name=doc.title,
                department=doc.department,
                does=doc.does,
                stops_without=[],
                must=False,
                holder=held.kind if held else None,
                member_id=held.id if held else None,
                holder_name=held.display_name if held else None,
                works=tuple(works),
                credits_a_month=a_month,
                tested=(exam_line(row.exam),),
                offered_as_ai=passed(row.exam),
                own=True,
                version=row.version,
            )
        )
    return found


def card(
    company_id: uuid.UUID, key: str, version: int | None = None, language: str = "en"
) -> dict[str, Any]:
    """One own post for its page: a version's design and exam, the version in use, who holds it,
    who it reports to (by code), and what may be pressed now."""
    from app.services.company import posts

    row = _row(company_id, key, version)
    newest = definitions.newest(company_id, KIND, key)
    in_use = definitions.active(company_id, KIND, key)
    doc = design_of(row)
    held = posts.holder_of(company_id, key)
    above = (
        db.session.get(Member, held.reports_to_id)
        if held is not None and held.reports_to_id
        else boss(company_id, doc.department)
    )
    is_passed = passed(row.exam)
    return {
        "key": key,
        "version": row.version,
        "newest_version": newest.version if newest else row.version,
        "in_use_version": in_use.version if in_use else None,
        "state": row.state,
        "state_label": definitions.said("states", row.state, language),
        "design": row.body,
        "exam": row.exam,
        "exam_line": exam_line(row.exam, language),
        "passed": is_passed,
        "member": (
            {
                "id": held.id,
                "name": held.display_name,
                "kind": held.kind,
                "status": held.status,
            }
            if held
            else None
        ),
        "reports_to": {"member_id": above.id, "name": above.display_name, "title": above.title}
        if above
        else None,
        "price": exam_price(company_id),
        "price_line": said("words", "price", language, credits=exam_price(company_id)),
        "can_test": row.state == "draft" and row.exam is None and len(doc.examples) >= NEEDED,
        "can_add": is_passed and held is None,
        "can_use": is_passed
        and held is not None
        and held.kind == "ai"
        and (in_use is None or in_use.version != row.version),
    }


def summaries(company_id: uuid.UUID, language: str = "en") -> list[dict[str, Any]]:
    """Each own post of the company, for the Team page."""
    found = []
    for post in catalogue_posts(company_id):
        row = _shown_row(company_id, post.key)
        found.append(
            {
                "key": post.key,
                "title": post.title,
                "department": post.department,
                "version": row.version,
                "state": row.state,
                "state_label": definitions.said("states", row.state, language),
                "exam_line": exam_line(row.exam, language),
                "passed": passed(row.exam),
                "holder": post.holder,
                "member_id": post.member_id,
                "holder_name": post.holder_name,
            }
        )
    return found


def _tested_line(entry: dict[str, Any], language: str) -> str | None:
    measured = entry.get("measured_by") or {}
    score = read_scores()["posts"].get(measured.get("post"), {}).get(measured.get("work"))
    if score is None:
        return None
    return said("words", "tested", language, right=score["right"], tried=score["tried"])


def form_of_the_page(company_id: uuid.UUID, language: str = "en") -> dict[str, Any]:
    """What the form needs: the kinds of work with their measured score, the departments with the
    boss code would choose, the schedules, the lists and forms the company may use, the bounds
    and the price of a test."""
    from app.engine.abilities.forms import all_forms
    from app.services.company import own_lists
    from app.services.records.forms import form_for

    blocks = building_blocks()
    lines = sorted(
        line["key"]
        for line in ((_company(company_id).settings.get("business") or {}).get("lines", []))
    )
    from app.services.company.building_blocks import department_name

    departments = []
    for block in blocks.departments:
        above = boss(company_id, block.key)
        departments.append(
            {
                "key": block.key,
                "name": department_name(block, lines),
                "reports_to": {
                    "member_id": above.id,
                    "name": above.display_name,
                    "title": above.title,
                },
            }
        )
    owned = own_lists.company_lists(company_id, language)
    plans = {each["key"]: each for each in owned if each["kind"] == "text"}
    for path in sorted(catalog_file("texts").glob("*.json")):
        if not path.stem.startswith("_") and path.stem not in plans:
            plans[path.stem] = own_lists.summary(company_id, "text", path.stem, language)
    checklists = {each["key"]: each for each in owned if each["kind"] == "checklist"}
    for path in sorted(catalog_file("checklists").glob("*.json")):
        if path.stem not in checklists:
            checklists[path.stem] = own_lists.summary(company_id, "checklist", path.stem, language)
    forms = []
    order = form_for(company_id, "order")
    for key, form in [("order", order), *sorted(all_forms().items())]:
        if form is None:
            continue
        forms.append(
            {
                "key": key,
                "title": form.title,
                "fields": [{"key": f.key, "label": f.label} for f in form.fields],
            }
        )
    for each in checklists.values():
        body, _ = definitions.body_in_use(company_id, "checklist", each["key"]) or ({}, 0)
        each["points"] = [
            {"key": item["key"], "text": item["text"], "by_app": item["how"] != "read"}
            for item in body.get("items") or []
        ]
    return {
        "abilities": [
            {
                "key": entry["key"],
                "label": entry["label"].get(language) or entry["label"]["en"],
                "help": entry["help"].get(language) or entry["help"]["en"],
                "answer": entry["answer"],
                "tested": _tested_line(entry, language),
            }
            for entry in data()["abilities"]
        ],
        "departments": departments,
        "schedules": [
            {"key": each["key"], "label": each["label"].get(language) or each["label"]["en"]}
            for each in data()["schedules"]
        ],
        "plans": list(plans.values()),
        "checklists": list(checklists.values()),
        "forms": forms,
        "bounds": _B,
        "reads_only": said("words", "reads_only", language),
        "price": exam_price(company_id),
        "price_line": said("words", "price", language, credits=exam_price(company_id)),
    }


def _company(company_id: uuid.UUID) -> Any:
    from app.services.company.companies import get_company

    return get_company(company_id)


# --- The receiver ``own.result`` (S47-06) -------------------------------------------------------


def _lines_as_facts(doc: OwnPostDoc) -> dict[str, str]:
    """The owner's lines as one fact. One fact, not one per line: code's plain text names its
    facts as labels, and "Line 2:" would be a number that is in no fact."""
    return {"what_we_know": " ".join(doc.lines)} if doc.lines else {}


def given_for(
    doc: OwnPostDoc, work: OwnWork, text: str, sorted_as: str | None = None
) -> dict[str, Any] | None:
    """What the ability reads: the message, the post's own lines, and the sort before a written
    reply. None: there is nothing to read."""
    text = text.strip()
    if work.ability == SORT:
        return {"text": text} if text else None
    if work.ability == FILL:
        return {"texts": [{"by": "client", "text": text}]} if text else None
    if work.ability == CHECK:
        return {"hand_in": {"note": text}} if text else None
    if work.ability == ANSWER:
        return {"question": text, "facts": _lines_as_facts(doc)} if text else None
    facts: dict[str, Any] = _lines_as_facts(doc)
    if text:
        facts["message"] = text
    if sorted_as:
        facts["sorted_as"] = sorted_as
    return {"facts": facts} if facts else None


def _design_of_task(context: TaskContext) -> tuple[OwnPostDoc, OwnWork, int]:
    """The design of the version the task was made with (its job description names it)."""
    key, version = context.spec.role, context.spec.version
    row = definitions.version_of(context.company_id, KIND, key, version)
    if row is None:
        raise NeedsHelp("The design of this post could not be found.")
    doc = design_of(row)
    number = number_of(context.type)
    if not 1 <= number <= len(doc.works):
        raise NeedsHelp("This post does not do this work.")
    return doc, doc.works[number - 1], number


def sort_label(doc: OwnPostDoc, work: OwnWork, key: str | None) -> str | None:
    if not key or key == NOT_SURE:
        return None
    return next((s["label"] for s in work.settings["sorts"] if s["key"] == key), None)


def _gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    doc, work, _ = _design_of_task(context)
    sorted_as = context.input.get("sorted_as")
    return given_for(
        doc,
        work,
        str(context.input.get("text") or ""),
        sorted_as if isinstance(sorted_as, str) else None,
    )


def _keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    """The result stays on the task card; nothing is written into the company's records and
    nothing is sent (D103). After a sort, the reply is the next task of the same post."""
    from app.services.work import tasks

    doc, work, number = _design_of_task(context)
    actor = Actor(kind="member", id=str(context.member_id))
    kept: dict[str, Any] = {}
    with transaction():
        if doc.then is not None and number - 1 == doc.then.first:
            label = sort_label(doc, work, result.get("sort"))
            following = doc.works[doc.then.to]
            member = db.session.get_one(Member, context.member_id)
            task, _ = tasks.create_task(
                context.company_id,
                type=task_key(following.ability, context.spec.role, doc.then.to + 1),
                title=following.title,
                member=member,
                actor=actor,
                input={"text": str(context.input.get("text") or "")}
                | ({"sorted_as": label} if label else {}),
                idempotency_key=f"own_then:{context.task_id}",
            )
            kept["then_task_id"] = str(task.id)
            if label:
                kept["sorted_as"] = label
        audit(
            context.company_id,
            "own.result_kept",
            actor=actor,
            target_type="task",
            target_id=context.task_id,
            details={"post": context.spec.role, "version": context.spec.version} | kept,
        )
    return kept


RESULT = Receiver(key=RECEIVER, gather=_gather, keep=_keep)


# --- The exam (S47-07): the press -----------------------------------------------------------


def exam_price(company_id: uuid.UUID) -> int:
    """The price shown before the press: what the claim of the exam books."""
    from app.services.company import posts
    from app.services.work import credits

    return credits.price_for(EXAM, posts.head_of(company_id).model_level)


def test(company_id: uuid.UUID, key: str, version: int, *, actor: Actor) -> tuple[Task, bool]:
    """**Test with my examples**: a task on the head that runs the examples of this version. A
    second press finds the first one."""
    from app.services.company import posts
    from app.services.work import tasks

    idempotency = f"own_exam:{key}:{version}"
    with transaction():
        row = _row(company_id, key, version)
        first = db.session.scalar(
            scoped(Task, company_id).where(Task.idempotency_key == idempotency)
        )
        if first is not None:
            return first, False
        if row.state != "draft":
            raise AppError(said("refusals", "not_a_draft"), code="not_a_draft", status=409)
        if row.exam is not None:
            raise AppError(said("refusals", "tested_already"), code="tested_already", status=409)
        doc = design_of(row)
        if len(doc.examples) < NEEDED:
            raise _refused("too_few_examples", count=NEEDED)
        if not ai_may_read(company_id, TIER):
            raise ValidationFailedError(
                f"The AI may not read this company yet. {ALLOW_HINT}", code="ai_not_allowed"
            )
        return tasks.create_task(
            company_id,
            type=EXAM,
            title=f"Test {doc.title} with your examples",
            member=posts.head_of(company_id),
            actor=actor,
            input={"key": key, "version": version},
            idempotency_key=idempotency,
        )


def keep_exam(company_id: uuid.UUID, row_id: uuid.UUID, exam: dict[str, Any]) -> None:
    """The exam's only write: its result, into the version it tested."""
    with transaction():
        row = db.session.scalars(
            scoped(Definition, company_id).where(Definition.id == row_id).with_for_update()
        ).one()
        row.exam = exam
        details = {
            "key": row.key,
            "version": row.version,
            "right": exam["right"],
            "tried": exam["tried"],
            "passed": exam["passed"],
        }
        audit(
            company_id,
            "own_post.tested",
            actor=Actor.system(),
            target_type="definition",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, "own_post.tested", details)


# --- Add, use, a person (S47-08) --------------------------------------------------------------


def _passed_row(company_id: uuid.UUID, key: str, version: int | None) -> Definition:
    if version is None:
        row = next(
            (
                each
                for each in db.session.scalars(
                    scoped(Definition, company_id)
                    .where(Definition.kind == KIND, Definition.key == key)
                    .order_by(Definition.version.desc())
                )
                if passed(each.exam)
            ),
            None,
        ) or _row(company_id, key)
    else:
        row = _row(company_id, key, version)
    if not passed(row.exam):
        raise AppError(said("refusals", "not_passed"), code="post_not_tested", status=422)
    return row


def _put_in_use(company_id: uuid.UUID, key: str, row: Definition) -> None:
    """The version in use starts on probation (D82); the older ones in use become older versions,
    and a draft that is now in use is no longer a draft."""
    for each in db.session.scalars(
        scoped(Definition, company_id).where(
            Definition.kind == KIND,
            Definition.key == key,
            Definition.state.in_(definitions.IN_USE),
            Definition.id != row.id,
        )
    ):
        each.state = "retired"
    row.state = "probation"


def _report(company: Any, row: Definition) -> dict[str, Any]:
    from app.services.company.companies import today_in

    return {
        "started_on": today_in(company).isoformat(),
        "practice": [],
        "own": {"key": row.key, "version": row.version, "exam": exam_line(row.exam)},
    }


def add(
    company_id: uuid.UUID,
    key: str,
    version: int | None = None,
    *,
    name: str | None = None,
    actor: Actor,
) -> Member:
    """**Add as AI (on probation)**: only a version whose examples passed. The boss is chosen by
    code and the post is never a contact (D43, D157)."""
    from app.services.company import posts
    from app.services.company.companies import origin_for
    from app.services.company.specs import install_spec

    with transaction():
        company = posts.lock_company(company_id)
        row = _passed_row(company_id, key, version)
        doc = design_of(row)
        if posts.holder_of(company_id, key) is not None:
            raise AppError(said("refusals", "held", title=doc.title), code="post_taken", status=409)
        posts.ensure_department(company, doc.department)
        origin = origin_for(company, actor)
        member = Member(
            id=uuid.uuid4(),
            company_id=company_id,
            kind="ai",
            role_key=key,
            display_name=posts.free_name(company_id, name or doc.title),
            title=doc.title,
            department_id=posts.department_id(company_id, doc.department),
            reports_to_id=boss(company_id, doc.department).id,
            status="probation",
            owner_contact=False,
            sort_order=posts.next_order(company_id),
            data_origin=origin,
        )
        db.session.add(member)
        db.session.flush()
        install_spec(
            company,
            member,
            job_of(company_id, doc, key, row.version),
            actor=actor,
            data_origin=origin,
            created_by=f"{MADE_BY}{key}:{row.version}",
            probation_report=_report(company, row),
        )
        _put_in_use(company_id, key, row)
        posts.note(
            company_id,
            "post.added",
            member,
            actor,
            {"post": key, "own": True, "version": row.version},
        )
        posts.refresh_workflows(company_id, actor=actor)
    announce(company_id, "post.added")
    return member


def use(company_id: uuid.UUID, key: str, version: int, *, actor: Actor) -> Member:
    """**Use this version** for a post that is held: a new job description with its schedules,
    the post back on probation (a changed post is new work, D82). Tasks made before keep the
    version they were made with (``tasks.spec_version``)."""
    from app.services.company import posts
    from app.services.company.companies import origin_for
    from app.services.company.specs import install_spec

    with transaction():
        company = posts.lock_company(company_id)
        row = _passed_row(company_id, key, version)
        member = posts.holder_of(company_id, key)
        if member is None or member.kind != "ai":
            raise AppError(said("refusals", "not_held"), code="post_empty", status=409)
        current = definitions.active(company_id, KIND, key)
        if current is not None and current.version == row.version:
            raise AppError(
                definitions.said("refusals", "in_use"), code="version_in_use", status=409
            )
        member = db.session.scalars(
            select(Member)
            .where(Member.id == member.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        # The schedules of the older version go; the new job description brings its own
        for rule in db.session.scalars(
            scoped(Trigger, company_id).where(Trigger.target["member_id"].astext == str(member.id))
        ):
            rule.enabled = False
        db.session.flush()
        install_spec(
            company,
            member,
            job_of(company_id, design_of(row), key, row.version),
            actor=actor,
            data_origin=origin_for(company, actor),
            created_by=f"{MADE_BY}{key}:{row.version}",
            probation_report=_report(company, row),
        )
        if member.status in AT_WORK:
            member.status = "probation"
        _put_in_use(company_id, key, row)
        details = {"post": key, "member_id": member.id, "version": row.version}
        audit(
            company_id,
            "post.version_used",
            actor=actor,
            target_type="member",
            target_id=member.id,
            details=details,
        )
        emit_event(company_id, "post.version_used", details)
    announce(company_id, "post.added")
    return member


def mark_person(company_id: uuid.UUID, key: str, *, name: str, actor: Actor) -> Member:
    """**Mark a person**: a person does this own post (also one whose examples did not pass)."""
    from app.services.company import people, posts

    with transaction():
        company = posts.lock_company(company_id)
        doc = design_of(_row(company_id, key))
        if posts.holder_of(company_id, key) is not None:
            raise AppError(said("refusals", "held", title=doc.title), code="post_taken", status=409)
        posts.ensure_department(company, doc.department)
        member = people.add_person(
            company_id,
            name=name or doc.title,
            title=doc.title,
            department_id=posts.department_id(company_id, doc.department),
            reports_to_id=boss(company_id, doc.department).id,
            skills=[],
            actor=actor,
            role_key=key,
        )
        posts.note(company_id, "post.person", member, actor, {"post": key, "own": True})
        posts.refresh_workflows(company_id, actor=actor)
    announce(company_id, "post.added")
    return member


def probation_ended(member: Member) -> None:
    """The owner ended the probation of an own post: its version in use is in use for good."""
    row = definitions.active(member.company_id, KIND, member.role_key or "")
    if row is not None and row.state == "probation":
        row.state = "active"


# --- Asking with a message, and the credit cap ------------------------------------------------


def takes_text(work: TaskType | None) -> bool:
    """Only the work of an own post reads a message the owner gives (S47-06)."""
    return bool(work and (work.settings or {}).get("to") == RECEIVER)


def cap_reason(company_id: uuid.UUID, task_id: uuid.UUID, price: int) -> str | None:
    """Why a task of an own post with a cap waits (D310), or None. This month's booked credits of
    the post's tasks, on the company's clock, may not pass the cap."""
    from app.services.company.companies import get_company, today_in
    from app.services.work.use import SPENT, midnight

    member = db.session.scalar(
        select(Member).join(Task, Task.assignee_id == Member.id).where(Task.id == task_id)
    )
    if member is None or not (member.role_key or "").startswith(OWN):
        return None
    row = definitions.active(company_id, KIND, member.role_key or "")
    if row is None:
        return None
    cap = int(row.body.get("credits_a_month") or 0)
    if cap <= 0:
        return None
    company = get_company(company_id)
    since = midnight(company, today_in(company).replace(day=1))
    used = -db.session.scalar(
        select(func.coalesce(func.sum(CreditEntry.credits), 0))
        .join(Task, Task.id == CreditEntry.task_id)
        .where(
            CreditEntry.company_id == company_id,
            CreditEntry.kind.in_(SPENT),
            CreditEntry.created_at >= since,
            Task.assignee_id == member.id,
        )
    )
    if used + price > cap:
        return said("refusals", "cap_used", title=member.title, cap=cap)
    return None
