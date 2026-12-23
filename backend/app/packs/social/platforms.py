"""The platforms, the plan's rules and the words of the Posts page, as data (S46-02, D287).

Files of ``catalog/social/``. The loader is strict: an unknown key, a kind of material that is not
``video``, ``clip`` or ``photo``, a layout line that is no valid text line, a wrong time: each stops
the app at start with a sentence. No trade word stands here; the platforms' own words for their
formats live in the data.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.engine.abilities.lists import Line
from app.engine.catalog.paths import catalog_file

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=30)]
Kind = Literal["video", "clip", "photo"]
Shape = Literal["16:9", "9:16", "1:1", "4:5"]
Day = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class SocialDataError(ValueError):
    """A file of ``catalog/social`` is broken. Raised when it is read; the app does not start."""


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Words(_Strict):
    en: str = Field(min_length=1)
    hi: str = Field(min_length=1)


class Format(_Strict):
    key: Key
    label: Words
    kinds: tuple[Kind, ...] = Field(min_length=1)
    shapes: tuple[Shape, ...] = Field(min_length=1)
    longest_seconds: int | None = Field(default=None, ge=5, le=600)


class Platform(_Strict):
    key: Key
    name: Words
    formats: tuple[Format, ...] = Field(min_length=1)
    usual_days: tuple[Day, ...] = Field(min_length=1)
    usual_time: str
    layout: tuple[Line, ...] = Field(min_length=1, max_length=6)
    tone: str = Field(min_length=1, max_length=200)
    never_say: tuple[str, ...] = ()
    export: Key
    source: str = Field(min_length=1, max_length=300)

    @model_validator(mode="after")
    def check(self) -> Self:
        if not _TIME.match(self.usual_time):
            raise ValueError(f"{self.key}: the usual time {self.usual_time!r} is not HH:MM")
        keys = [each.key for each in self.formats]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{self.key}: a format is there twice")
        labels = [each.label.casefold() for each in self.layout]
        if len(set(labels)) != len(labels):
            raise ValueError(f"{self.key}: a layout line is there twice")
        if len(set(self.usual_days)) != len(self.usual_days):
            raise ValueError(f"{self.key}: a usual day is there twice")
        return self

    def takes(self) -> tuple[Kind, ...]:
        """The kinds of material any of its formats takes, in the formats' order."""
        return tuple(dict.fromkeys(kind for each in self.formats for kind in each.kinds))

    def format_for(self, kind: str, shape: str | None) -> Format | None:
        """The first format that takes this kind (and this shape, when it is known)."""
        for each in self.formats:
            if kind in each.kinds and (shape is None or shape in each.shapes):
                return each
        return None


class PlatformsFile(_Strict):
    about: str
    platforms: tuple[Platform, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def check(self) -> Self:
        keys = [each.key for each in self.platforms]
        if len(set(keys)) != len(keys):
            raise ValueError("a platform is there twice")
        return self


class Goal(_Strict):
    key: Key
    en: str = Field(min_length=1, max_length=80)
    hi: str = Field(min_length=1, max_length=80)


class Bounds(_Strict):
    fewest: int = Field(ge=1)
    most: int = Field(le=31)


class PlanRules(_Strict):
    about: str
    most_material: int = Field(ge=1, le=40)
    most_slots: int = Field(ge=1, le=31)
    most_facts: int = Field(ge=0, le=20)
    most_new_clips: int = Field(ge=0, le=5)
    most_clip_sources: int = Field(ge=1, le=1)
    plan_on_day: int = Field(ge=1, le=28)
    fewest_days_ahead: int = Field(ge=0, le=14)
    finished_within_days: int = Field(ge=7, le=730)
    sold_within_days: int = Field(ge=7, le=365)
    per_month: Bounds
    most_tags: int = Field(ge=1, le=30)
    most_contact_chars: int = Field(ge=20, le=300)
    most_about_chars: int = Field(ge=20, le=500)
    most_posts_a_week: int = Field(ge=1, le=50)
    most_pack_mb: int = Field(ge=1, le=4096)
    goals: tuple[Goal, ...] = Field(min_length=1, max_length=10)

    def goal(self, key: str) -> Goal | None:
        return next((each for each in self.goals if each.key == key), None)


def _read(name: str) -> Any:
    return json.loads(catalog_file("social", name).read_text(encoding="utf-8"))


def check_platforms(data: Any) -> dict[str, Platform]:
    try:
        found = PlatformsFile.model_validate(data)
    except ValueError as error:
        raise SocialDataError(f"platforms.json is not valid: {error}") from error
    return {each.key: each for each in found.platforms}


def check_plan(data: Any) -> PlanRules:
    try:
        return PlanRules.model_validate(data)
    except ValueError as error:
        raise SocialDataError(f"plan.json is not valid: {error}") from error


@lru_cache(maxsize=1)
def platforms() -> dict[str, Platform]:
    """Every platform by its key, in the file's order."""
    return check_platforms(_read("platforms.json"))


@lru_cache(maxsize=1)
def plan_rules() -> PlanRules:
    return check_plan(_read("plan.json"))


@lru_cache(maxsize=1)
def words() -> dict[str, Any]:
    return _read("words.json")


def said(entry: dict[str, str], language: str = "en", **values: Any) -> str:
    """A line of the words in the language asked, English when there is none, filled in."""
    return (entry.get(language) or entry["en"]).format(**values)


def word(path: str, language: str = "en", **values: Any) -> str:
    """A line of ``words.json`` by its dotted path: ``word("errors.no_settings")``."""
    entry: Any = words()
    for part in path.split("."):
        entry = entry[part]
    return said(entry, language, **values)


def check_all() -> None:
    """Read every file once: a broken one stops the app at start."""
    platforms()
    plan_rules()
    words()
