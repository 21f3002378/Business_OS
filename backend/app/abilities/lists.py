"""Step lists, text plans and checklists: data that the owner will change one day (D174).

Files in ``steps_data/``, ``texts_data/`` and ``checklists_data/``. A company's own copies come
with sprint 36; now only these files. No industry words in this module."""

from __future__ import annotations

import json
from functools import cache, lru_cache
from pathlib import Path
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ROOT = Path(__file__).resolve().parents[2]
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


class TextPlan(_Strict):
    about: Annotated[str, StringConstraints(min_length=1, max_length=600)]
    # Keys of facts that the text must name, when the facts have them
    must_contain: tuple[Key, ...] = ()
    # Keys of facts that the model never gets to see
    leave_out: tuple[Key, ...] = ()
    longest: int = Field(default=160, ge=10, le=600)
    longest_line: int = Field(default=30, ge=5, le=100)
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
    path = ROOT / folder / f"{key}.json"
    if not key or key.startswith("_") or not path.exists():
        return None
    return model.model_validate(json.loads(path.read_text(encoding="utf-8")))


@cache
def get_steps(key: str) -> StepList | None:
    return _load("steps_data", key, StepList)


@cache
def get_plan(key: str) -> TextPlan | None:
    return _load("texts_data", key, TextPlan)


@cache
def get_checklist(key: str) -> Checklist | None:
    return _load("checklists_data", key, Checklist)


@lru_cache(maxsize=1)
def _forms_map() -> dict[str, str]:
    return json.loads((ROOT / "steps_data" / "_forms.json").read_text(encoding="utf-8"))


def steps_for_form(form_key: str) -> str | None:
    """The step list of the order form a company uses (S32-02)."""
    return _forms_map().get(form_key)


def all_keys(folder: str) -> list[str]:
    return sorted(each.stem for each in (ROOT / folder).glob("*.json") if each.stem[0] != "_")
