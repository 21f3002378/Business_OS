"""Writing down what happened (sprint 11, decision D103).

The owner says or fills in what happened: "paid 2,000 for the rent", "sold 3 for 450".
Every kind of thing that can be written down is a ``WriteKind`` with three steps:

- ``look``: check it and say it back in words. Writes nothing. This is the card.
- ``save``: write the records. Only after the owner saw the card.
- ``undo``: take the records back. Nothing is deleted; they are marked as cancelled or
  an opposite stock movement is added.

The AI may read a sentence into the fields of a kind (words copied from the sentence),
but every number and date is made by code and every record by ``save``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.core.history import Actor
from app.models.company import Company

# A day further back than this is probably a mistake in the date
MAX_DAYS_BACK = 60


@dataclass(frozen=True)
class Field:
    """One blank of a form. ``kind`` is money, text, date, quantity, unit or choice."""

    name: str
    label: str
    kind: str
    required: bool = True
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class Question:
    """Something code cannot decide: does "Soy Bar" mean the item we already have?"""

    key: str
    text: str
    # (value, label); the value goes back in ``answers``
    options: tuple[tuple[str, str], ...]


@dataclass
class Understood:
    """What one kind made of the data: the card the owner looks at before saving."""

    kind: str
    data: dict[str, Any]
    sentence: str = ""
    # Things that will be added besides: "A new item, Oil, will be added."
    notes: list[str] = field(default_factory=list)
    questions: list[Question] = field(default_factory=list)
    # Why it cannot be saved as it stands
    problems: list[str] = field(default_factory=list)

    @property
    def ready(self) -> bool:
        return not self.questions and not self.problems


Look = Callable[[Company, dict[str, Any], dict[str, str]], Understood]
Save = Callable[[Company, Understood, Actor], list[dict[str, str]]]
Undo = Callable[[Company, list[dict[str, str]], Actor], None]


@dataclass(frozen=True)
class WriteKind:
    key: str
    label: str
    fields: tuple[Field, ...]
    look: Look
    save: Save
    undo: Undo
    # The pack whose records it writes; None for the ledger that every company has
    pack: str | None = None


_kinds: dict[str, WriteKind] = {}


def register_write_kinds(*kinds: WriteKind) -> None:
    for kind in kinds:
        _kinds[kind.key] = kind


def write_kind(key: str) -> WriteKind | None:
    return _kinds.get(key)


def all_write_kinds() -> list[WriteKind]:
    return list(_kinds.values())


# --- Small checks that every kind needs -------------------------------------------------


def day_of(data: dict[str, Any], today: date, problems: list[str]) -> date:
    """The day it happened: ``data["on"]`` as ``YYYY-MM-DD``, else today. Never in the
    future, and not more than 60 days back."""
    raw = data.get("on")
    if raw in (None, ""):
        return today
    try:
        day = date.fromisoformat(str(raw))
    except ValueError:
        problems.append("That date is not a date.")
        return today
    if day > today:
        problems.append("That day has not come yet.")
    elif day < today - timedelta(days=MAX_DAYS_BACK):
        problems.append(f"That is more than {MAX_DAYS_BACK} days ago. Check the date.")
    return day


def amount_of(data: dict[str, Any], key: str, problems: list[str], *, label: str) -> int:
    """A whole number of paise above zero, or 0 with a problem noted."""
    value = data.get(key)
    if isinstance(value, str) and value.isascii() and value.isdigit():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        problems.append(f"Say how much the {label} was.")
        return 0
    if value >= 10**13:
        problems.append(f"That {label} is too large.")
        return 0
    return value


def text_of(data: dict[str, Any], key: str, *, limit: int = 120) -> str:
    return " ".join(str(data.get(key) or "").replace("\x00", " ").split())[:limit]


# --- Finding what the owner means by a name ------------------------------------------------


def _plain(text: str) -> str:
    return " ".join("".join(c if c.isalnum() else " " for c in text.lower()).split())


def _alike(first: str, second: str) -> bool:
    from difflib import SequenceMatcher

    if not first or not second:
        return False
    one, other = set(first.split()), set(second.split())
    if one <= other or other <= one:
        return True
    return SequenceMatcher(None, first, second).ratio() >= 0.8


def pick(
    what: str,
    name: str,
    known: dict[Any, str],
    answers: dict[str, str],
    questions: list[Question],
) -> tuple[Any | None, bool]:
    """Which one of ``known`` (id -> name) does ``name`` mean?

    Returns ``(id, False)`` for one we have, ``(None, True)`` for a new one. When the name only
    looks like one we have, a question is added and the owner decides (never guessed).
    """
    want = _plain(name)
    for key, known_name in known.items():
        if _plain(known_name) == want:
            return key, False
    similar = [
        (key, known_name) for key, known_name in known.items() if _alike(want, _plain(known_name))
    ]
    if not similar:
        return None, True
    key = f"{what}:{want}"
    answer = answers.get(key)
    if answer == "new":
        return None, True
    for known_id, _ in similar:
        if answer == str(known_id):
            return known_id, False
    options = tuple((str(known_id), known_name) for known_id, known_name in similar[:3])
    questions.append(
        Question(
            key=key,
            text=f"Is “{name}” the same as one of these?",
            options=(*options, ("new", f"No, “{name}” is a new {what}")),
        )
    )
    return None, True
