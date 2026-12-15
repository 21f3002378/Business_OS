"""Months and quarters, counted back from a day."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

Kind = Literal["month", "quarter"]

# What somebody can ask about, in words a model can choose from
PERIODS = ("this_month", "last_month", "this_quarter", "last_quarter", "last_30_days")


@dataclass(frozen=True)
class Period:
    key: str
    start: date
    end: date


def period_of(today: date, kind: Kind, back: int = 0) -> tuple[date, date]:
    """The month or quarter ``back`` steps before this one. This one ends today."""
    months = 1 if kind == "month" else 3
    first_month = (today.month - 1) // months * months
    index = today.year * 12 + first_month - back * months
    start = date(index // 12, index % 12 + 1, 1)
    after = index + months
    end = date(after // 12, after % 12 + 1, 1) - timedelta(days=1)
    return start, min(end, today)


def period_named(key: str, today: date) -> Period:
    if key == "last_30_days":
        return Period(key, today - timedelta(days=29), today)
    kind: Kind = "quarter" if key.endswith("quarter") else "month"
    return Period(key, *period_of(today, kind, back=1 if key.startswith("last") else 0))
