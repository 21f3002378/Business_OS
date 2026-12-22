"""S42: who speaks when, from the loudness of the sound files."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from app.engine.catalog.paths import catalog_file
from app.engine.tools.media.speakers import SpeakerSettings, speaker_settings


def test_the_speaker_settings_load():
    settings = speaker_settings()
    assert settings.frame_seconds == 0.01 and settings.sync.trust_ratio > 1


@pytest.mark.parametrize(
    "change",
    [
        {"frame_seconds": 0},
        {"lead_db": -1},
        {"speech_percentile": 20},
        {"unknown_setting": 1},
        {"sync": {"window_seconds": 180}},
    ],
)
def test_speakers_settings_refuse_a_wrong_value(change):
    data = json.loads(catalog_file("video", "speakers.json").read_text("utf-8"))
    data.update(change)
    with pytest.raises(ValidationError):
        SpeakerSettings.model_validate(data)


def test_every_role_of_a_file_has_a_place_in_the_order_of_a_talk():
    from app.engine.tools.media.phrases import ROLE_ORDER
    from app.models.media import MEDIA_ROLES

    assert set(ROLE_ORDER) == set(MEDIA_ROLES)
    assert ROLE_ORDER.index("track") < ROLE_ORDER.index("music")


def test_speakers_score_counts_by_time_overlap():
    from types import SimpleNamespace as P

    from app.engine.tools.media.speakers import expected_speaker, score_speakers

    lines = [
        {"name": "Vikram", "start": 0.0, "end": 5.0},
        {"name": "Asha", "start": 4.4, "end": 9.0},
    ]
    assert expected_speaker(0.0, 4.0, lines) == "Vikram"
    assert expected_speaker(4.0, 9.0, lines) == "Asha"
    assert expected_speaker(20.0, 21.0, lines) is None
    phrases = [
        P(start=0, end=4, speaker="Vikram"),
        P(start=5, end=9, speaker="Vikram"),
        P(start=30, end=31, speaker="x"),
    ]
    assert score_speakers(phrases, lines) == (1, 2)
