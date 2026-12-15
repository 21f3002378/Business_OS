"""A day in plain words: "today", "yesterday", "on Monday 14 December"."""

from __future__ import annotations

from datetime import date, timedelta


def day_in_words(day: date, today: date) -> str:
    if day == today:
        return "today"
    if day == today - timedelta(days=1):
        return "yesterday"
    if today - timedelta(days=6) <= day < today:
        return f"on {day:%A}"
    return f"on {day.day} {day:%B}" + (f" {day.year}" if day.year != today.year else "")
