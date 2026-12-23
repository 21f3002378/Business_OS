"""Step lists, text plans and checklists: data that the owner will change one day (D174).

Files of the catalogs ``steps``, ``texts`` and ``checklists``. A company's own copies come
with sprint 36; now only these files. No industry words in this module."""

from __future__ import annotations

import json
from functools import cache, lru_cache
from typing import Annotated, Self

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
