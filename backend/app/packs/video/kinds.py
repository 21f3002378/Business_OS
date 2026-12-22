"""The kinds of video a studio makes, as data (``catalog/video/kinds.json``, S38-02, D194).

A kind says which workflow does it (none: a person edits), the shape, the platforms, the length
choices, the loudness aimed at and what a machine must be able to do."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.engine.catalog.paths import catalog_file

Key = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]*$", max_length=40)]


class ClipSettings(BaseModel):
    """What a kind that makes several short clips from one talk needs (S41-03)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    count_field: Key
    counts: dict[Key, int]
    own_field: Key
    hook_field: Key
    from_field: Key
    captions_default: Key
    frame: tuple[int, int]
    most_seconds: int


class TalkSettings(BaseModel):
    """What a kind that edits a talk of several people needs (S42-01)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    names_field: Key
    count_field: Key
    tracks_field: Key
    sound_only_field: Key
    notes_field: Key
    clips_field: Key
    longest_pause: float = Field(gt=0)
    switch_at_least: float = Field(gt=0)
    wide_every: float = Field(gt=0)
    wide_seconds: float = Field(gt=0)
    overlap_to_wide_after: float = Field(gt=0)
    snap_to_pause_within: float = Field(ge=0)
    chapter_least_seconds: float = Field(gt=0)
    chapters_least: int = Field(ge=1)
    chapters_most: int = Field(ge=1)
    still_colour: str = Field(pattern=r"^[0-9a-fA-F]{6}$")
    still_frame: tuple[int, int]


class NarrationSettings(BaseModel):
    """What a kind that tells a story with a narrated voice needs (S43-10)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    narrator_field: Key
    name_field: Key
    language_field: Key
    script_field: Key
    rights_field: Key
    music_field: Key
    copy_value: Key
    standard_value: Key
    recorded_value: Key
    lines_least: int = Field(ge=1)
    lines_most: int = Field(ge=1)
    words_a_second: float = Field(gt=0)
    pause_between: float = Field(ge=0)
    pause_after_section: float = Field(ge=0)
    lead_in: float = Field(ge=0)
    tail: float = Field(ge=0)
    shot_least: float = Field(gt=0)
    photo_most: float = Field(gt=0)
    photo_zoom: float = Field(ge=1)
    frame: tuple[int, int]
    fps: int = Field(ge=1, le=60)


class VideoKind(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: Key
    label: str
    hint: str
    # The workflow that makes it; none means that a person edits (the machine only prepares)
    workflow: Key | None
    shape: Literal["landscape", "portrait", "square"]
    platforms: tuple[Key, ...]
    lengths: tuple[Key, ...]
    loudness: int
    needs: tuple[str, ...]
    sections: tuple[Key, ...]
    # The sprint that builds the workflow (for the owner's page); none for a person's work
    built_in: int | None
    # Only for a kind that makes clips (short clips); Python asks "is it there", never for a name
    clips: ClipSettings | None = None
    # Only for a kind that edits a talk of several people (the same: Python never names it)
    talk: TalkSettings | None = None
    # Only for a kind that tells a story with a narrated voice
    narration: NarrationSettings | None = None


class Kinds(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kinds: tuple[VideoKind, ...]
    old_values: dict[Key, Key]


@lru_cache(maxsize=1)
def _kinds() -> Kinds:
    return Kinds.model_validate(json.loads(catalog_file("video", "kinds.json").read_text("utf-8")))


def all_kinds() -> dict[str, VideoKind]:
    return {each.key: each for each in _kinds().kinds}


def get_kind(key: str | None) -> VideoKind | None:
    """The kind of a key, or of an old value of the first video form (the old word for clips)."""
    if not key:
        return None
    found = all_kinds().get(key)
    if found is not None:
        return found
    return all_kinds().get(_kinds().old_values.get(key, ""))
