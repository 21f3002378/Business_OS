"""The settings of the media desk, from ``catalog/video/settings.json``."""

from __future__ import annotations

import json
from functools import cache

from pydantic import BaseModel, ConfigDict, Field

from app.engine.catalog.paths import catalog_file


class VideoSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    # Silence is quieter than this many dB, and at least this long
    pause_threshold_db: float = Field(le=0)
    pause_min_seconds: float = Field(gt=0)
    # A pause this long splits a phrase
    phrase_split_seconds: float = Field(gt=0)
    pictures_count: int = Field(ge=4, le=8)
    proxy_height: int = Field(ge=144)
    # A phrase whose mean confidence is lower is marked unsure
    unsure_below: float = Field(gt=0, le=1)
    # A phrase is a likely retake of an earlier one when its first words look this much alike
    repeat_ratio: float = Field(gt=0, le=1)
    repeat_words: int = Field(ge=1)
    repeat_look_back: int = Field(ge=1)


@cache
def video_settings() -> VideoSettings:
    text = catalog_file("video", "settings.json").read_text(encoding="utf-8")
    return VideoSettings.model_validate(json.loads(text))
