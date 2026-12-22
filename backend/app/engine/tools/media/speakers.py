"""Who speaks when, from the loudness of the sound files (S42). Settings: ``speakers.json``."""

from __future__ import annotations

import json
from functools import cache

from pydantic import BaseModel, ConfigDict, Field

from app.engine.catalog.paths import catalog_file


class SyncSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    window_seconds: float = Field(gt=0)
    search_seconds: float = Field(gt=0)
    trust_ratio: float = Field(gt=1)
    drift_at_most: float = Field(gt=0)


class LevellingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    voice_lufs: float = Field(le=0)
    gain_at_most_db: float = Field(gt=0)


class SpeakerSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    frame_seconds: float = Field(gt=0, le=0.1)
    floor_percentile: float = Field(ge=0, le=50)
    speech_percentile: float = Field(ge=50, le=100)
    active_above_floor_db: float = Field(gt=0)
    quietest_speech_db: float = Field(le=0)
    lead_db: float = Field(gt=0)
    smooth_seconds: float = Field(ge=0)
    shortest_turn: float = Field(gt=0)
    join_gap: float = Field(ge=0)
    word_needs_share: float = Field(gt=0, le=1)
    no_own_speech_db: float = Field(gt=0)
    sync: SyncSettings
    levelling: LevellingSettings


@cache
def speaker_settings() -> SpeakerSettings:
    text = catalog_file("video", "speakers.json").read_text(encoding="utf-8")
    return SpeakerSettings.model_validate(json.loads(text))


def expected_speaker(start: float, end: float, lines: list[dict]) -> str | None:
    """Who the made-up talk says spoke most of ``start``..``end`` (by the time that overlaps)."""
    share: dict[str, float] = {}
    for line in lines:
        covered = min(end, line["end"]) - max(start, line["start"])
        if covered > 0:
            share[line["name"]] = share.get(line["name"], 0.0) + covered
    return max(share, key=lambda name: share[name]) if share else None


def score_speakers(phrases: list, lines: list[dict]) -> tuple[int, int]:
    """(right, counted): a phrase counts when the made-up talk has speech in its time."""
    right = counted = 0
    for each in phrases:
        want = expected_speaker(each.start, each.end, lines)
        if want is None:
            continue
        counted += 1
        right += int(each.speaker == want)
    return right, counted
