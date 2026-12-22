"""The settings of the voice engine, from ``catalog/video/voice.json`` (D194)."""

from __future__ import annotations

import json
from functools import cache

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.engine.catalog.paths import catalog_file


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LocalSettings(_Strict):
    package: str
    repo: str
    revision: str
    t3_model: str
    files: list[str] = Field(min_length=1)
    languages: list[str] = Field(min_length=1)
    exaggeration: float = Field(ge=0, le=2)
    cfg_weight: float = Field(ge=0, le=2)
    seed: int


class ElevenLabsSettings(_Strict):
    output_format: str
    stability: float = Field(ge=0, le=1)
    similarity_boost: float = Field(ge=0, le=1)


class SampleSettings(_Strict):
    least_seconds: float = Field(gt=0)
    most_seconds: float = Field(gt=0)
    step_seconds: float = Field(gt=0)
    speech_least_db: float = Field(le=0)
    above_floor_least_db: float = Field(gt=0)
    peak_most_db: float = Field(le=0)
    speech_share_least: float = Field(gt=0, le=1)
    gap_share: tuple[float, float]

    @model_validator(mode="after")
    def _ordered(self) -> SampleSettings:
        if self.most_seconds < self.least_seconds:
            raise ValueError("most_seconds is less than least_seconds")
        if not 0 <= self.gap_share[0] < self.gap_share[1] <= 1:
            raise ValueError("gap_share must be two shares, the first smaller")
        return self


class LineCheck(_Strict):
    heard_least: float = Field(gt=0, le=1)
    tries: int = Field(ge=1, le=3)


class VoiceSettings(_Strict):
    local: LocalSettings
    elevenlabs: ElevenLabsSettings
    sample: SampleSettings
    line_check: LineCheck
    line_most_words: int = Field(ge=1)


@cache
def voice_settings() -> VoiceSettings:
    text = catalog_file("video", "voice.json").read_text(encoding="utf-8")
    return VoiceSettings.model_validate(json.loads(text))
