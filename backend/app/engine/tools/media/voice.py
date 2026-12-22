"""Saying lines aloud in a voice (sprint 43).

This module knows lines, a language and a sample of a voice. It never knows orders, clients or
consents: the pack makes a ``ConsentedSample`` only through its guard (D243), and every engine
takes a sample of that type, or ``None`` for a standard voice that is nobody's copy.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Line:
    id: str
    text: str


@dataclass(frozen=True)
class Spoken:
    id: str
    path: Path
    seconds: float


@dataclass(frozen=True)
class ConsentedSample:
    """A sample of a voice that its speaker agreed to copy. Made only by the pack's guard
    (``voice_consents.require_valid``); an engine asks for this type, never for a path."""

    path: Path
    speaker: str
    consent_id: str
    # The id of a copy already made at a service, kept on the consent
    voice_id: str | None = None


@dataclass(frozen=True)
class VoiceMade:
    engine: str
    model: str
    device: str
    lines: list[Spoken]
    characters: int
    watermarked: bool | None
