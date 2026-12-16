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


WEEKDAYS_HI = ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार")
MONTHS_HI = (
    "जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
    "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर",
)  # fmt: skip


def day_in_hindi(day: date, today: date) -> str:
    if day == today:
        return "आज"
    if day == today - timedelta(days=1):
        return "कल"
    if today - timedelta(days=6) <= day < today:
        return f"{WEEKDAYS_HI[day.weekday()]} को"
    year = f" {day.year}" if day.year != today.year else ""
    return f"{day.day} {MONTHS_HI[day.month - 1]}{year} को"
