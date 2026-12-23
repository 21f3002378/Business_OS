"""The Researcher (Vikram, S45-08, D277): which teams a business like this usually needs.

He reads only our own library, ``catalog/research/<kind>.json``: notes on about 20 kinds of
business, each file naming where its lines come from. There is no web search (D169): nothing
here reaches the internet, and the model is asked only through the gateway, by ``ab.answer``.

Code finds the kind of business from the words of the question (the names of the library in
English, Hindi and Hinglish), else the company's own kind; the model sees that entry only (at
most two). Code links the catalog teams that the answer names, and writes a kind that the
library does not know on the list of wishes.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Annotated, Any, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.hide import hide_contact_details
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.core.words import list_words
from app.engine.catalog.employee_spec import Key
from app.engine.catalog.paths import catalog_dir
from app.engine.tools.receivers import Receiver
from app.extensions import db
from app.models.work import Task
from app.services.company import posts
from app.services.company.building_blocks import building_blocks
from app.services.company.companies import get_company
from app.services.records.contacts import without_people
from app.services.talk import wishes
from app.services.work import tasks

POST = "researcher"
WORK = "ab.answer.research"
KEY = "research.answer"
LEAST, MOST = 3, 300
NO_VIKRAM = "Add Vikram, the Researcher, first."
# The model never sees more than this many entries of the library
MOST_KINDS = 2
MOST_WORDS = 600
MOST_TEAMS, MOST_NOTES, MOST_PEOPLE, MOST_MISSING = 8, 10, 5, 5

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]

# What would point to a real person or a way to reach one: the repo is public
_PERSON = re.compile(r"(?i:\b(?:mr|mrs|ms|shri|smt|sri)\b\.?)\s+[A-Z]")
_EMAIL = re.compile(r"\S+@\S+\.\w+")
_PHONE = re.compile(r"\d[\d -]{6,}\d")
_RECORDING = re.compile(r"(?i)recording|\baudio\b|\.(?:mp3|m4a|wav|ogg)\b")


class LibraryError(ValueError):
    """A file of ``catalog/research`` is wrong. Raised when the library is loaded."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class KindTeam(_Strict):
    # The key of a team of ``catalog/teams``
    team: Key
    why: Text


class Missing(_Strict):
    """A team or a post that a business like this has, and the catalog does not."""

    title: Name
    why: Text


class Kind(_Strict):
    key: Key
    version: int = Field(ge=1)
    # How an owner names this kind of business: English, Hindi as written, Hinglish
    names: list[Name] = Field(min_length=1, max_length=12)
    # Lines of business of ``company.json``
    lines: list[Key] = Field(min_length=1)
    # The kind a company with this line is, when its words name no kind (one kind for a line)
    default_for: list[Key] = Field(default_factory=list)
    about: Text
    teams: list[KindTeam] = Field(min_length=1, max_length=MOST_TEAMS)
    not_in_catalog: list[Missing] = Field(default_factory=list, max_length=MOST_MISSING)
    first_people: list[Text] = Field(default_factory=list, max_length=MOST_PEOPLE)
    notes: list[Text] = Field(default_factory=list, max_length=MOST_NOTES)
    # Where the lines come from: our own notes, never a web page read for it (D169)
    sources: list[Text] = Field(min_length=1)

    @model_validator(mode="after")
    def check_itself(self) -> Self:
        teams = [each.team for each in self.teams]
        names = [each.casefold() for each in self.names]
        for what, values in (("team", teams), ("name", names)):
            twice = sorted({value for value in values if values.count(value) > 1})
            if twice:
                raise ValueError(f"the {what} {twice[0]!r} is named twice")
        if extra := sorted(set(self.default_for) - set(self.lines)):
            raise ValueError(f"default_for names {extra[0]!r}, which is not one of its lines")
        for text in self.texts():
            if _PERSON.search(text) or _EMAIL.search(text) or _PHONE.search(text):
                raise ValueError(f"{text!r} looks like a person or a way to reach one")
        for source in self.sources:
            if _RECORDING.search(source):
                raise ValueError(f"the source {source!r} is a recording; recordings stay out")
        if (words := len(list_words(" ".join(self.texts())))) > MOST_WORDS:
            raise ValueError(f"it has {words} words; at most {MOST_WORDS}")
        return self

    def texts(self) -> list[str]:
        """Every line the model may read."""
        return [
            self.about,
            *(each.why for each in self.teams),
            *(f"{each.title}: {each.why}" for each in self.not_in_catalog),
            *self.first_people,
            *self.notes,
        ]

    @property
    def title(self) -> str:
        return self.names[0]


def _team_docs() -> dict[str, Any]:
    from app.services.company import teams

    return dict(teams.all_teams())


def load_library(directory: Path, team_keys: set[str], line_keys: set[str]) -> dict[str, Kind]:
    """Every file of the library, checked: every team is a catalog team, every line a line of
    the Company Builder, no name of a kind twice, at most one kind by default for a line."""
    found: dict[str, Kind] = {}
    owners: dict[str, str] = {}
    defaults: dict[str, str] = {}
    for path in sorted(directory.glob("*.json")):
        where = f"research/{path.name}"
        try:
            kind = Kind.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (ValidationError, json.JSONDecodeError) as error:
            raise LibraryError(f"{where}: {_first_error(error)}") from None
        if kind.key != path.stem:
            raise LibraryError(f"{where}: the key must be {path.stem!r}, the name of the file")
        if unknown := sorted({each.team for each in kind.teams} - team_keys):
            raise LibraryError(f"{where}: {unknown[0]!r} is not a team of the catalog")
        if unknown := sorted(set(kind.lines) - line_keys):
            raise LibraryError(f"{where}: {unknown[0]!r} is not a line of business")
        for name in kind.names:
            other = owners.setdefault(name.casefold(), kind.key)
            if other != kind.key:
                raise LibraryError(f"{where}: the name {name!r} is the name of {other} already")
        for line in kind.default_for:
            other = defaults.setdefault(line, kind.key)
            if other != kind.key:
                raise LibraryError(f"{where}: {other} is the kind for the line {line!r} already")
        found[kind.key] = kind
    return found


def _first_error(error: Exception) -> str:
    if isinstance(error, ValidationError):
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"])
        message = str(first["msg"]).removeprefix("Value error, ")
        return f"{where}: {message}" if where else message
    return f"not JSON: {error}"


@cache
def _cached(directory: str, team_keys: frozenset[str], line_keys: frozenset[str]):
    return load_library(Path(directory), set(team_keys), set(line_keys))


def library() -> dict[str, Kind]:
    return _cached(
        str(catalog_dir("research")),
        frozenset(_team_docs()),
        frozenset(line.key for line in building_blocks().lines),
    )


# --- Finding the kind, by code ---------------------------------------------------------------


@dataclass(frozen=True)
class Found:
    kinds: tuple[Kind, ...]
    # "question": named in the question; "company": the company's own kind; "": none
    by: str


def _spans(name: str, text: str) -> list[tuple[int, int]]:
    """Where a name stands in a text: as whole words for Latin letters, as written otherwise."""
    folded, wanted = text.casefold(), name.casefold()
    if wanted.isascii():
        pattern = rf"(?<![0-9a-z]){re.escape(wanted)}(?![0-9a-z])"
        return [match.span() for match in re.finditer(pattern, folded)]
    spans, start = [], folded.find(wanted)
    while start >= 0:
        spans.append((start, start + len(wanted)))
        start = folded.find(wanted, start + 1)
    return spans


def kinds_in(text: str, kinds: dict[str, Kind] | None = None) -> list[Kind]:
    """The kinds whose names stand in the text, the longest name first; a name inside a longer
    name that was found counts for nothing ("studio" in "video studio"). At most two."""
    kinds = library() if kinds is None else kinds
    matches = [
        (end - start, start, end, kind)
        for kind in kinds.values()
        for name in kind.names
        for start, end in _spans(name, text)
    ]
    taken: list[tuple[int, int]] = []
    found: list[Kind] = []
    for _, start, end, kind in sorted(matches, key=lambda each: (-each[0], each[1])):
        if any(start < last and first < end for first, last in taken):
            continue
        taken.append((start, end))
        if kind not in found:
            found.append(kind)
    return found[:MOST_KINDS]


def _company_lines(company_id: uuid.UUID) -> list[dict[str, Any]]:
    company = get_company(company_id)
    return list((company.settings.get("business") or {}).get("lines", []))


def kind_of_company(company_id: uuid.UUID) -> Kind | None:
    """The company's own kind: from the owner's words for its lines, else the kind of its first
    line that has one."""
    lines = _company_lines(company_id)
    words = " ".join(str(line.get(part) or "") for line in lines for part in ("what", "label"))
    if found := kinds_in(words):
        return found[0]
    kinds = library().values()
    for line in lines:
        for kind in kinds:
            if line.get("key") in kind.default_for:
                return kind
    return None


def find(company_id: uuid.UUID, question: str) -> Found:
    if found := kinds_in(question):
        return Found(tuple(found), "question")
    own = kind_of_company(company_id)
    return Found((own,), "company") if own else Found((), "")


# --- What Vikram reads, and what is kept -----------------------------------------------------


def _clean(company_id: uuid.UUID, text: str) -> str:
    return " ".join(without_people(company_id, hide_contact_details(text)).split())


def facts_of(company_id: uuid.UUID, found: Found) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """The facts (each kind and its teams, with code's credits a month) and the pieces (the
    notes) of the found entries, nothing else of the library."""
    from app.services.company import teams as catalog_teams

    docs = _team_docs()
    kinds, pieces = [], []
    for kind in found.kinds:
        kinds.append(
            {
                "kind": kind.title,
                "teams": [
                    {
                        "title": docs[each.team].title,
                        "why": each.why,
                        "credits_a_month": catalog_teams.credits_a_month(company_id, each.team),
                    }
                    for each in kind.teams
                ],
            }
        )
        pieces.append({"kind": kind.title, "part": "about", "text": kind.about})
        pieces += [{"kind": kind.title, "part": "note", "text": each} for each in kind.notes]
        pieces += [
            {"kind": kind.title, "part": "first people", "text": each} for each in kind.first_people
        ]
        pieces += [
            {
                "kind": kind.title,
                "part": "not in the catalog yet",
                "text": f"{each.title}: {each.why}",
            }
            for each in kind.not_in_catalog
        ]
    found_by = {
        "question": "the kind named in the question",
        "company": "the kind of the owner's own business",
    }
    facts = {"found_by": found_by[found.by], "kinds": kinds} if kinds else {}
    return facts, pieces


def gather(context: TaskContext, settings: Any) -> dict[str, Any] | None:
    question = str(context.input.get("question") or "").strip()
    if not question:
        return None
    facts, pieces = facts_of(context.company_id, find(context.company_id, question))
    return {"question": _clean(context.company_id, question), "facts": facts, "pieces": pieces}


def _stands(words: list[str], text: str) -> bool:
    return any(_spans(word, text) for word in words if word)


def linked_teams(found: Found, text: str) -> list[str]:
    """The teams of the found kinds that the answer names, by their title or an alias."""
    docs = _team_docs()
    keys = dict.fromkeys(each.team for kind in found.kinds for each in kind.teams)
    linked = []
    for key in keys:
        doc = docs[key]
        title = doc.title.casefold()
        words = [title, title.removesuffix(" team"), *doc.aliases]
        if _stands(words, text):
            linked.append(key)
    return linked


def keep(context: TaskContext, settings: Any, result: dict[str, Any]) -> dict[str, Any]:
    question = str(context.input.get("question") or "")
    found = find(context.company_id, question)
    text = str(result.get("text") or "")
    linked = [] if result.get("not_known") else linked_teams(found, text)
    wished = []
    if result.get("not_known"):
        wished.append(f"Research notes for: {_clean(context.company_id, question)}")
    else:
        wished += [
            f"Not in the catalog yet: {each.title}"
            for kind in found.kinds
            for each in kind.not_in_catalog
            if _stands([each.title], text)
        ]
    kinds = [kind.key for kind in found.kinds]
    actor = Actor(kind="member", id=str(context.member_id))
    details = {"kinds": kinds, "teams": linked, "not_known": bool(result.get("not_known"))}
    with transaction():
        wishes.note(context.company_id, wished, actor=actor)
        audit(
            context.company_id,
            "research.answered",
            actor=actor,
            target_type="task",
            target_id=context.task_id,
            details=details,
        )
        emit_event(
            context.company_id, "research.answered", details | {"task_id": str(context.task_id)}
        )
    return {"teams": linked, "kinds": kinds}


RECEIVER = Receiver(KEY, gather, keep)


# --- Asking ----------------------------------------------------------------------------------


def ask(company_id: uuid.UUID, question: str, *, actor: Actor, user_id: int | None) -> uuid.UUID:
    """The owner's question becomes a task for Vikram. Returns the task id."""
    text = " ".join(question.split())
    if not LEAST <= len(text) <= MOST:
        raise ValidationFailedError(f"Write the question in {LEAST} to {MOST} letters.")
    member = posts.holder_of(company_id, POST)
    if member is None or member.kind != "ai":
        raise AppError(NO_VIKRAM, code="no_researcher", status=409)
    task, _ = tasks.create_task(
        company_id,
        type=WORK,
        title="Which teams a business like this needs",
        member=member,
        actor=actor,
        input={"question": text, "asked_by": "owner", "user_id": user_id},
    )
    return task.id


_WORKING = ("pending", "ready", "running", "retry_scheduled", "waiting_credits")


def answer_of(company_id: uuid.UUID, task_id: uuid.UUID) -> dict[str, Any]:
    """Vikram's answer to one question, or that he is still at it."""
    task = db.session.scalars(
        scoped(Task, company_id).where(Task.id == task_id, Task.type == WORK)
    ).one_or_none()
    if task is None:
        raise NotFoundError("This question was not found.")
    shown: dict[str, Any] = {"state": "working", "lines": [], "teams": [], "reason": None}
    if task.status in _WORKING:
        return shown
    result = task.result or {}
    if task.status != "done":
        return shown | {"state": "needs_help", "reason": task.status_reason}
    docs = _team_docs()
    return shown | {
        "state": "not_known" if result.get("not_known") else "answered",
        "lines": list(result.get("lines") or []),
        "teams": [
            {"key": key, "title": docs[key].title}
            for key in result.get("teams") or []
            if key in docs
        ],
    }
