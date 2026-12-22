"""The voice engine's settings and its own requirements file (sprint 43, S43-01)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.engine.catalog.paths import catalog_file
from app.engine.tools.media.voice_settings import VoiceSettings, voice_settings

REQUIREMENTS = Path(__file__).resolve().parents[2] / "voice-requirements.txt"


def test_voice_settings_load():
    settings = voice_settings()
    assert settings.local.languages == ["en", "hi"]
    assert settings.sample.least_seconds <= settings.sample.most_seconds


def test_voice_settings_refuse_a_wrong_value():
    data = json.loads(catalog_file("video", "voice.json").read_text(encoding="utf-8"))
    data["sample"]["gap_share"] = [0.5, 0.1]
    with pytest.raises(ValidationError):
        VoiceSettings.model_validate(data)
    data = json.loads(catalog_file("video", "voice.json").read_text(encoding="utf-8"))
    data["surprise"] = 1
    with pytest.raises(ValidationError):
        VoiceSettings.model_validate(data)


def test_voice_requirements_never_name_a_gpl_package():
    names = [
        line.split("==")[0].strip().lower()
        for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert names
    for banned in ("pykakasi", "gradio", "spacy-pkuseg"):
        assert banned not in names
