"""What the head of a company may look at to answer the owner (S10-03).

A look reads and never writes: every one runs inside ``read_only()``. It gives the model
the facts, with the names of people replaced, teaches the check what is true, and names
the pages where the owner can see the same. The core and the packs register their own.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from app.core.fact_check import FactBook
from app.core.names import Names
from app.core.periods import Period
from app.models.company import Company


@dataclass(frozen=True)
class Source:
    """Where the owner can check it: a page of the app."""

    label: str
    to: str


@dataclass(frozen=True)
class Seen:
    facts: dict[str, Any]
    teach: Callable[[FactBook], None] = lambda book: None
    sources: tuple[Source, ...] = ()
    # False: there is nothing written down that could answer a question
    enough: bool = True
    # The units its quantities have, for the check
    units: tuple[str, ...] = ()


@dataclass(frozen=True)
class Look:
    key: str
    # What the owner reads while it happens: "Looks at the stock"
    label: str
    # For the model: which questions need it
    when: str
    run: Callable[[Company, Period | None, Names], Seen]
    pack: str | None = None
    periods: bool = False
    # For a look that searches with the owner's words; used in place of ``run``
    search: Callable[[Company, str, Names], Seen] | None = None
    # Offered only when this says so, for example only when there is something to search
    there: Callable[[Company], bool] | None = None


_looks: dict[str, Look] = {}


def register_looks(*looks: Look) -> None:
    for look in looks:
        _looks[look.key] = look


def get_look(key: str) -> Look | None:
    return _looks.get(key)


@dataclass(frozen=True)
class Nudge:
    """One thing the owner should look after, as a sentence of ``core.sentences``."""

    sentence: str
    values: dict[str, Any]
    source: Source


@dataclass(frozen=True)
class Urgent:
    """What a pack knows that cannot wait. ``rank`` sorts it between the other things."""

    key: str
    rank: int
    find: Callable[[Company], Nudge | None]
    pack: str | None = None


_urgent: dict[str, Urgent] = {}


def register_urgent(*things: Urgent) -> None:
    for thing in things:
        _urgent[thing.key] = thing


def urgent_for(packs: Iterable[str]) -> list[Urgent]:
    used = {None, *packs}
    return sorted(
        (thing for thing in _urgent.values() if thing.pack in used),
        key=lambda thing: (thing.rank, thing.key),
    )


def looks_for(packs: Iterable[str]) -> list[Look]:
    """Those of the core and of the packs a company uses."""
    used = {None, *packs}
    return [look for _, look in sorted(_looks.items()) if look.pack in used]
