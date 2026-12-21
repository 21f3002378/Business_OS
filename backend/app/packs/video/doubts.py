"""The kinds of doubt about a video order, as data (``catalog/video/doubts.json``, S38-06).

A doubt is a question to the client with choices and a default. Code writes the question and the
choices from this file; the model only chooses which kind of doubt applies and where (D31, D122).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.engine.catalog.paths import catalog_file

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    label: str


class DoubtKind(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    sources: tuple[Literal["code", "editor"], ...]
    means: str
    question: str
    choices: tuple[Choice, ...]
    default: Key
    # The end of "if we do not hear from you, we will ..."
    if_not_answered: str


class Doubts(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    answer_within_hours: int
    length_seconds: dict[Key, tuple[int, int]]
    doubts: tuple[DoubtKind, ...]


@lru_cache(maxsize=1)
def _doubts() -> Doubts:
    found = Doubts.model_validate(
        json.loads(catalog_file("video", "doubts.json").read_text("utf-8"))
    )
    for each in found.doubts:
        if each.default not in {choice.key for choice in each.choices}:
            raise ValueError(f"{each.key}: the default is not one of the choices")
    return found


def all_doubts() -> dict[str, DoubtKind]:
    return {each.key: each for each in _doubts().doubts}


def get_doubt(key: str) -> DoubtKind | None:
    return all_doubts().get(key)


def answer_within_hours() -> int:
    return _doubts().answer_within_hours


def length_range(option: str | None) -> tuple[int, int] | None:
    """The shortest and the longest seconds of a length choice of the form."""
    return _doubts().length_seconds.get(option or "")


def editor_kinds() -> list[DoubtKind]:
    return [each for each in _doubts().doubts if "editor" in each.sources]


def write_question(kind: DoubtKind, **slots: str) -> str:
    """The question of a kind, slots filled. A slot nobody gave stays empty, never an error."""
    return re.sub(r"\{(\w+)\}", lambda each: str(slots.get(each.group(1), "")), kind.question)
