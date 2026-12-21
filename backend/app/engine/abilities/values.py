"""Reading the words of a client into a value, by code (D174). The model only copies words and
chooses from lists; numbers and days are worked out here."""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import Decimal

from app.core.spoken_numbers import in_digits
from app.core.words import LETTER, list_words
from app.engine.abilities.forms import FormField

_DIGITS = re.compile(r"(?<![\d.,])\d[\d,]*(?:\.\d+)?")
_LINK = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.I)
_MOST = Decimal(100_000)

_MONTHS = (
    "jan january जनवरी", "feb february फरवरी फ़रवरी", "mar march मार्च", "apr april अप्रैल",
    "may मई", "jun june जून", "jul july जुलाई", "aug august अगस्त", "sep sept september सितंबर सितम्बर",
    "oct october अक्टूबर", "nov november नवंबर नवम्बर", "dec december दिसंबर दिसम्बर",
)  # fmt: skip
_MONTH_NAMES = "|".join(name for each in _MONTHS for name in each.split())
_DAY_THEN_MONTH = re.compile(
    rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_NAMES})(?!{LETTER})"
)
_MONTH_THEN_DAY = re.compile(rf"(?<!{LETTER})({_MONTH_NAMES})\s+(\d{{1,2}})(?!\d)")
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
_SOON = {"tomorrow": 1, "parso": 2, "parson": 2, "aaj": 0, "today": 0}


def number_in(words: str) -> Decimal | None:
    found = _DIGITS.findall(in_digits(words))
    return Decimal(found[0].replace(",", "")) if found else None


def link_in(words: str) -> str | None:
    found = _LINK.search(words)
    return found.group(0).rstrip(".,;)") if found else None


def day_ahead(words: str, today: date) -> date | None:
    """A day that is meant for later: "25 december", "by friday", "in 10 days", "tomorrow"."""
    text = in_digits(words)
    tokens = list_words(text)
    if "day after tomorrow" in text:
        return today + timedelta(days=2)
    for token in tokens:
        if token in _SOON:
            return today + timedelta(days=_SOON[token])
    soon = re.search(r"in (\d+) (days?|weeks?)", text)
    if soon:
        return today + timedelta(days=int(soon.group(1)) * (7 if "week" in soon.group(2) else 1))
    if (iso := re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)) is not None:
        return _make(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
    year = re.search(r"\b(20\d{2})\b", text)
    named = _DAY_THEN_MONTH.search(text)
    if named is not None:
        return _next(today, _month_of(named.group(2)), int(named.group(1)), _year(year))
    named = _MONTH_THEN_DAY.search(text)
    if named is not None:
        return _next(today, _month_of(named.group(1)), int(named.group(2)), _year(year))
    if (slash := re.search(r"\b(\d{1,2})/(\d{1,2})\b", text)) is not None:
        return _next(today, int(slash.group(2)), int(slash.group(1)), None)
    for token in tokens:
        if token in _WEEKDAYS:
            ahead = (_WEEKDAYS.index(token) - today.weekday()) % 7 or 7
            return today + timedelta(days=ahead)
    return None


def _month_of(name: str) -> int:
    return next(i for i, names in enumerate(_MONTHS, 1) if name in names.split())


def _year(found: re.Match | None) -> int | None:
    return int(found.group(1)) if found else None


def _make(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _next(today: date, month: int, day: int, year: int | None) -> date | None:
    if year is not None:
        return _make(year, month, day)
    this = _make(today.year, month, day)
    if this is None:
        return None
    return this if this >= today else _make(today.year + 1, month, day)


def read_value(
    field: FormField, words: str, option: str, today: date
) -> tuple[object | None, str | None]:
    """(value, None) or (None, what is wrong, in words that the model can act on)."""
    if not words.strip():
        return None, f"{field.key}: no words. Leave the field out when the client does not say."
    match field.kind:
        case "choice":
            if option not in field.options:
                return None, f"{field.key}: option must be one of {', '.join(field.options)}."
            return option, None
        case "choices":
            picked = [each.strip() for each in option.split(",") if each.strip()]
            if not picked or any(each not in field.options for each in picked):
                return (
                    None,
                    f"{field.key}: options, comma between, from {', '.join(field.options)}.",
                )
            return list(dict.fromkeys(picked)), None
        case "yes_no":
            if option not in ("yes", "no"):
                return None, f"{field.key}: option must be yes or no."
            return option, None
        case "number" | "count":
            number = number_in(words)
            if number is None or not 0 < number < _MOST:
                return None, f"{field.key}: the words do not say a number. Copy the words with it."
            if field.kind == "count" and number != number.to_integral_value():
                return None, f"{field.key}: a count is a whole number."
            return (int(number) if field.kind == "count" else str(number)), None
        case "duration":
            if number_in(words) is None:
                return None, f"{field.key}: the words do not say a length of time."
            return " ".join(words.split()), None
        case "date":
            day = day_ahead(words, today)
            if day is None:
                return None, f"{field.key}: no day can be read from these words."
            return day.isoformat(), None
        case "web_link":
            link = link_in(words)
            if link is None:
                return None, f"{field.key}: the words have no link. Leave the field out."
            return link, None
        case _:
            return " ".join(words.split()), None


def stands_in(words: str, text: str) -> bool:
    """The words, letter by letter, but without looking at capitals, spaces and punctuation."""
    wanted = " ".join(list_words(words))
    return bool(wanted) and f" {wanted} " in f" {' '.join(list_words(text))} "
