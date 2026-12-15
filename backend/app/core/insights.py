"""Numbers that fit the kind of business, compared with before (decision D102, sprint 10).

Code calculates every one from the records. Below a line of "enough" a number says why it
says nothing, instead of showing a trend that is not there. Packs register their own, and
the template names which ones a kind of business sees.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.core.key_numbers import Unit
from app.models.company import Company


@dataclass(frozen=True)
class Row:
    name: str
    # Money in minor units, a count or days, as the insight's unit says
    value: int
    # The same in the time before. None: there are no records of that time
    before: int | None = None
    note: str | None = None


@dataclass(frozen=True)
class InsightResult:
    rows: tuple[Row, ...] = ()
    since: date | None = None
    enough: bool = True
    why_not: str | None = None


def too_little(why_not: str, since: date | None = None) -> InsightResult:
    return InsightResult(since=since, enough=False, why_not=why_not)


@dataclass(frozen=True)
class Insight:
    key: str
    label: str
    unit: Unit
    calculate: Callable[[Company, date], InsightResult]


_insights: dict[str, Insight] = {}


def register_insights(*insights: Insight) -> None:
    for insight in insights:
        _insights[insight.key] = insight


def get_insight(key: str) -> Insight | None:
    return _insights.get(key)


def registered_insights() -> list[Insight]:
    return list(_insights.values())
