"""Working days and the dates of a plan: code, for every pack (S32-01).

Sunday is not a working day; the company has no calendar of holidays yet."""

from __future__ import annotations

from datetime import date, timedelta

OFF_DAYS = (6,)


def next_working_day(day: date) -> date:
    while day.weekday() in OFF_DAYS:
        day += timedelta(days=1)
    return day


def add_working_days(start: date, days: int) -> date:
    """The day on which ``days`` working days, the first being ``start``, are over."""
    day = next_working_day(start)
    for _ in range(days - 1):
        day = next_working_day(day + timedelta(days=1))
    return day


def plan_dates(days: list[int], after: list[int | None], start: date) -> list[tuple[date, date]]:
    """Start and last day of each piece. A piece starts on the first working day after the one
    it waits for; the others start on ``start`` (or the next working day)."""
    found: list[tuple[date, date]] = []
    for number, count in enumerate(days):
        waits = after[number]
        if waits is not None and not 1 <= waits <= number:
            raise ValueError(f"Piece {number + 1} waits for a piece that does not come before it.")
        begins = start if waits is None else found[waits - 1][1] + timedelta(days=1)
        begins = next_working_day(begins)
        found.append((begins, add_working_days(begins, count)))
    return found
