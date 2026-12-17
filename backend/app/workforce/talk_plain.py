"""What the head understands without any AI (S16-02, D127).

When the owner has not allowed an AI service to read the company, a sentence must still not end in a
wall. Three things are read here by plain code, from word lists in ``talk_data/plain_words.json``:
a ready question, a "how do I" question and a wish to add people. Everything else gets help and a
button that allows the AI. Nothing is sent to a model and nothing is saved: the people card still
needs the owner's press (D81).
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.scope import scoped
from app.extensions import db
from app.models.org import Department

_FILE = Path(__file__).resolve().parents[2] / "talk_data" / "plain_words.json"
MOST_ROWS = 10
_EDGES = ".!?\"'“”()।:"


@dataclass(frozen=True)
class Plain:
    """What was understood: ``kind`` is ``ready``, ``how_to``, ``people`` or ``company``."""

    kind: str
    key: str = ""
    rows: tuple[dict[str, Any], ...] = ()
    department_id: uuid.UUID | None = None


@lru_cache(maxsize=1)
def _words() -> dict[str, Any]:
    return json.loads(_FILE.read_text(encoding="utf-8"))


def words() -> dict[str, Any]:
    """The word lists, for the other places that read plain words."""
    return _words()


def tokens(text: str) -> list[str]:
    spaced = re.sub(r"([,;&])", r" \1 ", text.lower())
    found = [each.strip(_EDGES) for each in spaced.split()]
    return [each for each in found if each]


def understand(text: str, company_id: uuid.UUID, ready_keys: tuple[str, ...]) -> Plain | None:
    """A ready question, then a how-to, then people. None: only the Allow button helps."""
    found = tokens(text)
    if not found:
        return None
    asked = _ready(found, ready_keys)
    if asked:
        return Plain("ready", asked)
    how = _how_to(found)
    if how:
        return Plain("how_to", how)
    people = _people(text, found, company_id)
    if people is not None:
        return people
    # "What does my company do?", "who works here?": answered from the company's profile
    return (
        Plain("company") if any(_has(group, set(found)) for group in _words()["company"]) else None
    )


def _has(group: list[str], seen: set[str]) -> bool:
    return all(word in seen for word in group)


def _ready(found: list[str], keys: tuple[str, ...]) -> str | None:
    seen = set(found)
    for key, groups in _words()["ready"].items():
        if key in keys and any(_has(group, seen) for group in groups):
            return key
    return None


def _how_to(found: list[str]) -> str | None:
    seen = set(found)
    if not seen & set(_words()["how_words"]):
        return None
    for key, groups in _words()["how_to"].items():
        if any(_has(group, seen) for group in groups):
            return key
    return None


def _singular(word: str) -> str:
    jobs = set(_words()["job_words"])
    if word in jobs:
        return word
    if word.endswith("ies") and word[:-3] + "y" in jobs:
        return word[:-3] + "y"
    if word.endswith("s") and word[:-1] in jobs:
        return word[:-1]
    return word


def _department(text: str, company_id: uuid.UUID) -> tuple[uuid.UUID | None, set[str]]:
    lowered = text.lower()
    rows = db.session.scalars(scoped(Department, company_id)).all()
    # The longest name first: "Customer support" before "Support"
    for each in sorted(rows, key=lambda row: -len(row.name)):
        if each.name.lower() in lowered:
            return each.id, set(tokens(each.name))
    return None, set()


def _people(text: str, found: list[str], company_id: uuid.UUID) -> Plain | None:
    words = _words()
    if not set(found) & set(words["people_verbs"]):
        return None
    if set(found) & set(words["how_words"]):
        return None
    department_id, department_words = _department(text, company_id)
    skip = set(words["people_verbs"]) | department_words
    joiners, fillers = set(words["joiners"]), set(words["fillers"])
    counts, people_words = words["count_words"], set(words["people_words"])
    jobs = set(words["job_words"])
    segments: list[list[str]] = [[]]
    for each in found:
        if each in joiners:
            segments.append([])
        elif each not in skip:
            segments[-1].append(each)
    rows: list[dict[str, Any]] = []
    for segment in segments:
        count, named = 1, []
        for each in segment:
            if each.isdigit():
                count = max(1, min(int(each), MOST_ROWS))
            elif each in counts and each not in people_words:
                count = counts[each]
            elif each not in fillers:
                named.append(each)
        if not named:
            continue
        job = [_singular(each) for each in named if each not in people_words]
        if not any(each in jobs for each in job) and not (set(named) & people_words):
            # Words that name neither a job nor a person: not a wish for people ("add 5 kg flour")
            return None
        if any(each in jobs for each in job):
            title = " ".join(job).capitalize()
        else:
            # "a person in marketing" where the company has no such department: keep the word
            left = [each for each in named if each not in people_words]
            title = " ".join([*left, "team member"]).capitalize()
        rows += [{"title": title, "name": "", "skills": []}] * count
    if not rows:
        return None
    return Plain("people", rows=tuple(rows[: MOST_ROWS + 1]), department_id=department_id)


def allow_words(text: str) -> bool:
    """Whether a sentence talks of approving or paying: used by the job card (S16-10)."""
    return bool(set(tokens(text)) & set(_words()["money_words"]))
