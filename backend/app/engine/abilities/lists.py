"""Step lists, text plans and checklists: data that the owner may change (D174, D304).

Files of the catalogs ``steps``, ``texts`` and ``checklists``, and since sprint 47 a company's own
versions of them (S47-03). The engine imports no service: the company's versions are read
through a reader that ``app/services/company/definitions.py`` registers at start
(``set_company_lists``). ``plan_for``, ``checklist_for`` and ``steps_for`` give the company's
version (a pinned one, else its newest in use), else the file. No industry words in this module."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from functools import cache, lru_cache
from typing import Annotated, Any, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.engine.catalog.paths import catalog_file

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]
Sentence = Annotated[str, StringConstraints(min_length=1, max_length=200)]
MOST_STEPS = 15
LONGEST_DAYS = 60


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Step(_Strict):
    key: Key
    title: Sentence
    # What a person needs to be able to do it, "" for anybody
    skill: Annotated[str, StringConstraints(max_length=40)] = ""
    days: int = Field(ge=1, le=LONGEST_DAYS)
    # The keys of the order's details that make this step needed
    when: tuple[Key, ...] = ()
    # Added by code, whatever the model says
    always: bool = False


class StepList(_Strict):
    title: Sentence
    steps: tuple[Step, ...] = Field(min_length=1, max_length=MOST_STEPS)

    @model_validator(mode="after")
    def _one_each(self) -> Self:
        keys = [each.key for each in self.steps]
        if len(set(keys)) != len(keys):
            raise ValueError("a step key is there twice")
        return self

    def step(self, key: str) -> Step | None:
        return next((each for each in self.steps if each.key == key), None)


class Line(_Strict):
    """One line of a text with a fixed layout, "Label: words". Code checks it (S39-03)."""

    label: Annotated[str, StringConstraints(min_length=1, max_length=30)]
    most_chars: int | None = Field(default=None, ge=1, le=600)
    fewest_sentences: int | None = Field(default=None, ge=1, le=20)
    most_sentences: int | None = Field(default=None, ge=1, le=20)
    # A line of several short pieces, "one | two | three"
    pieces: int | None = Field(default=None, ge=2, le=10)
    most_words_each: int | None = Field(default=None, ge=1, le=30)
    # A line of hashtags, split by spaces, each starting with "#", from ``fewest`` to ``most``
    # (S46-02). None, not False, when it is no such line: the other plans' layouts read the same
    tags: bool | None = None
    fewest: int | None = Field(default=None, ge=1, le=30)
    most: int | None = Field(default=None, ge=1, le=30)

    @model_validator(mode="after")
    def _tag_line(self) -> Self:
        if self.tags:
            if self.fewest is None or self.most is None or self.fewest > self.most:
                raise ValueError(f"{self.label}: a hashtag line needs fewest and most, in order")
            if self.pieces or self.most_words_each or self.fewest_sentences or self.most_sentences:
                raise ValueError(f"{self.label}: a hashtag line has no pieces and no sentences")
        elif self.fewest is not None or self.most is not None:
            raise ValueError(f"{self.label}: fewest and most are for a hashtag line")
        return self


class TextPlan(_Strict):
    about: Annotated[str, StringConstraints(min_length=1, max_length=600)]
    # Keys of facts that the text must name, when the facts have them
    must_contain: tuple[Key, ...] = ()
    # Keys of facts that the model never gets to see
    leave_out: tuple[Key, ...] = ()
    longest: int = Field(default=160, ge=10, le=600)
    longest_line: int = Field(default=30, ge=5, le=100)
    # How many sentences the whole text has (when it has no fixed layout)
    fewest_sentences: int | None = Field(default=None, ge=1, le=30)
    most_sentences: int | None = Field(default=None, ge=1, le=30)
    # No sentence is longer than this (a line that a voice speaks in one breath)
    most_words_a_sentence: int | None = Field(default=None, ge=3, le=60)
    # A fixed layout: one "Label: ..." line each, in this order
    layout: tuple[Line, ...] = ()
    # A name-like word (a capital letter, not the first word of a sentence) must stand in the facts
    names_from_facts: bool = False
    # Words that may never stand in the text, not even when a fact has them (S46-08); a receiver
    # adds more from ``given`` (a platform's own words)
    never_say: tuple[Annotated[str, StringConstraints(min_length=1, max_length=40)], ...] = ()
    # The fact whose list every hashtag of the text must come from (S46-08)
    tags_from: Key | None = None
    # What code writes when the model could not: {fact_key} stands for a fact; empty = a list
    plain: str = Field(default="", max_length=600)


class ChecklistItem(_Strict):
    key: Key
    text: Sentence
    # "code:link_given", "code:all_ticked" or "read" (the model reads the editor's note)
    how: str = Field(pattern=r"^(read|code:link_given|code:all_ticked)$")
    # Words (or the start of words) that the note must use about this point. A note that says
    # "everything is done" and names none of them shows nothing about this point
    cues: tuple[str, ...] = ()


class Checklist(_Strict):
    title: Sentence
    items: tuple[ChecklistItem, ...] = Field(min_length=1, max_length=20)


def _load[T: BaseModel](folder: str, key: str, model: type[T]) -> T | None:
    path = catalog_file(folder, f"{key}.json")
    if not key or key.startswith("_") or not path.exists():
        return None
    return model.model_validate(json.loads(path.read_text(encoding="utf-8")))


@cache
def get_steps(key: str) -> StepList | None:
    return _load("steps", key, StepList)


@cache
def get_plan(key: str) -> TextPlan | None:
    return _load("texts", key, TextPlan)


@cache
def get_checklist(key: str) -> Checklist | None:
    return _load("checklists", key, Checklist)


@lru_cache(maxsize=1)
def _forms_map() -> dict[str, str]:
    return json.loads(catalog_file("steps", "_forms.json").read_text(encoding="utf-8"))


def steps_for_form(form_key: str) -> str | None:
    """The step list of the order form a company uses (S32-02)."""
    return _forms_map().get(form_key)


# --- A company's own versions (S47-03, D304) ---------------------------------------------------

# (company_id, kind, key, version or None) -> (body, version) of the company's row, or None
ListReader = Callable[[uuid.UUID, str, str, int | None], tuple[dict[str, Any], int] | None]
KINDS = ("steps", "checklist", "text")
_MODELS: dict[str, type[BaseModel]] = {"steps": StepList, "checklist": Checklist, "text": TextPlan}
_FILES: dict[str, Callable[[str], Any]] = {
    "steps": get_steps,
    "checklist": get_checklist,
    "text": get_plan,
}
# The start of the key of a list the company made itself; no file has it
OWN = "own_"
_reader: list[ListReader] = []


def set_company_lists(reader: ListReader) -> None:
    """Registered once at start by the service that keeps the versions."""
    _reader[:] = [reader]


def file_of(kind: str, key: str) -> Any:
    return _FILES[kind](key)


def known(kind: str, key: str) -> bool:
    """A key that a job file may name: a file, or a list of the company's own (checked against
    the company when an own post is saved)."""
    return file_of(kind, key) is not None or (key.startswith(OWN) and len(key) > len(OWN))


def read_list(
    kind: str, company_id: uuid.UUID | None, key: str, version: int | None = None
) -> tuple[Any, str]:
    """The list and the words of what was read: "key@2" for the company's version 2,
    "key@file" for the file. A pinned ``version`` is read even when it is older."""
    if company_id is not None and _reader:
        found = _reader[0](company_id, kind, key, version)
        if found is not None:
            body, number = found
            return _MODELS[kind].model_validate(body), f"{key}@{number}"
    return file_of(kind, key), f"{key}@file"


def plan_for(company_id: uuid.UUID | None, key: str, version: int | None = None) -> TextPlan | None:
    return read_list("text", company_id, key, version)[0]


def checklist_for(
    company_id: uuid.UUID | None, key: str, version: int | None = None
) -> Checklist | None:
    return read_list("checklist", company_id, key, version)[0]


def steps_for(
    company_id: uuid.UUID | None, key: str, version: int | None = None
) -> StepList | None:
    return read_list("steps", company_id, key, version)[0]


def from_case(case: dict[str, Any], kind: str, key: str) -> Any:
    """The list of an exam case: the body the in-app exam put into the case (``lists``, by kind
    and key), else the file. The file exams have no ``lists`` and grade as before."""
    body = ((case.get("lists") or {}).get(kind) or {}).get(key)
    if body:
        return _MODELS[kind].model_validate(body)
    return file_of(kind, key)
