"""Skill packs for people: a click fills the skills of one kind of job (S17-05, D113).

The packs are files in ``catalog/people_skills/``. An AI employee has no pack: its skills are
its job.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from flask import current_app
from pydantic import BaseModel, ConfigDict, Field

from app.services.company.people import MOST_SKILLS


class Pack(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=60)
    # Words of job titles that it fits
    titles: list[str] = Field(min_length=1)
    words: list[str] = Field(min_length=1, max_length=MOST_SKILLS)


@lru_cache(maxsize=4)
def _load(folder: str) -> tuple[Pack, ...]:
    files = sorted(Path(folder).glob("*.json"))
    return tuple(Pack.model_validate(json.loads(f.read_text(encoding="utf-8"))) for f in files)


def load_packs() -> tuple[Pack, ...]:
    return _load(current_app.config["SKILLS_DATA_DIR"])


def packs_for(title: str) -> list[Pack]:
    """The packs that fit a job title, the ones that fit the most words first."""
    said = {word.strip(".,;:!?").lower() for word in title.split()}
    scored = [(len(said & {w.lower() for w in pack.titles}), pack) for pack in load_packs()]
    return [pack for score, pack in sorted(scored, key=lambda each: -each[0]) if score]
