"""Turning the words of a sentence into the fields of a thing to write down (sprint 11).

The AI (or the strict patterns below, for simple English sentences) only copies words out of
the sentence: "₹2k", "kal", "7 pieces". Code turns them into paise, quantities and days. No
number and no date is ever made up by a model: what cannot be read stays empty, and the card
says so.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from app.core.spoken_numbers import VALUES, in_digits
from app.core.words import one_spelling

_CURRENCY = re.compile(r"₹|\brs\.?|\binr\b|\brupees?\b|\brupaye\b|\brupay\b|रुपये|रुपए|रुपया|रु\.?|/-")
_NUMBER = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|hazaar|hazar|हज़ार|हजार|lakhs?|lacs?|लाख|crores?|cr|करोड़)?"
)
_SCALE = {
    **dict.fromkeys(("k", "thousand", "hazaar", "hazar", "हज़ार", "हजार"), 1_000),
    **dict.fromkeys(("lakh", "lakhs", "lac", "lacs", "लाख"), 100_000),
    **dict.fromkeys(("crore", "crores", "cr", "करोड़"), 10_000_000),
}
_LIMIT = Decimal(10) ** 11


def parse_money(text: Any) -> int | None:
    """ "₹1,500", "2k", "1.5 lakh", "do hazaar rupaye" as paise; None when it is no amount."""
    words = in_digits(str(text or "").lower())
    words = _CURRENCY.sub(" ", words)
    found = _NUMBER.search(words)
    if not found:
        return None
    try:
        value = Decimal(found.group(1).replace(",", ""))
    except InvalidOperation:
        return None
    value *= _SCALE.get(found.group(2) or "", 1)
    paise = value * 100
    if paise != paise.to_integral_value() or not 0 < paise < _LIMIT:
        return None
    return int(paise)


_UNITS = {
    **dict.fromkeys(("kg", "kgs", "kilo", "kilos", "kilogram", "kilograms", "किलो", "केजी"), "kg"),
    **dict.fromkeys(("g", "gm", "gms", "gram", "grams", "ग्राम"), "g"),
    **dict.fromkeys(("l", "ltr", "litre", "litres", "liter", "liters", "लीटर"), "l"),
    **dict.fromkeys(("ml", "millilitre", "milliliter", "मिली"), "ml"),
    **dict.fromkeys(
        ("pcs", "pc", "piece", "pieces", "nos", "no", "unit", "units", "पीस", "नग"), "pcs"
    ),
}
_HALF = ("half", "aadha", "adha", "aadhe", "आधा", "आधे")
_DOZEN = ("dozen", "darjan", "दर्जन")


def parse_quantity(text: Any) -> tuple[Decimal, str | None] | None:
    """ "7", "2 kg", "500 g", "half kilo", "a dozen" as (number, unit or None)."""
    words = in_digits(str(text or "").lower()).strip()
    if not words:
        return None
    unit = None
    for word in re.findall(r"[^\W\d_]+|\d+(?:\.\d+)?", words):
        if word in _UNITS and unit is None:
            unit = _UNITS[word]
    amount: Decimal | None = None
    found = re.search(r"\d+(?:\.\d+)?", words)
    if not found:
        # As a quantity, "do" is two: the sentence is about things, not about doing
        known = [VALUES[one_spelling(w)] for w in words.split() if one_spelling(w) in VALUES]
        amount = known[0] if len(known) == 1 else None
    if any(word in words.split() for word in _HALF) and not found:
        amount = Decimal("0.5")
    elif found:
        amount = Decimal(found.group(0))
    elif any(word in words.split() for word in _DOZEN):
        amount = Decimal(1)
    if amount is None:
        return None
    if any(word in words.split() for word in _DOZEN):
        amount, unit = amount * 12, unit or "pcs"
    return (amount, unit) if 0 <= amount < _LIMIT else None


_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_HINDI_DAYS = {
    "somvar": 0, "mangalvar": 1, "budhvar": 2, "guruvar": 3, "veervar": 3, "shukravar": 4,
    "shanivar": 5, "ravivar": 6, "सोमवार": 0, "मंगलवार": 1, "बुधवार": 2, "गुरुवार": 3,
    "शुक्रवार": 4, "शनिवार": 5, "रविवार": 6,
}  # fmt: skip
_MONTHS = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)  # fmt: skip
_YESTERDAY = {"yesterday", "kal", "kl", "बीता", "कल", "beeta", "bita"}
_TODAY = {"today", "aaj", "आज", "abhi", "now"}
_BEFORE = {"parson", "parsoon", "परसों", "parso"}


def parse_day(text: Any, today: date) -> date | None:
    """The day it happened. Blank is today. A day that cannot be read is None.

    "kal" is yesterday, because only what already happened is written down."""
    words = in_digits(str(text or "").lower()).strip(" .,")
    if not words:
        return today
    tokens = re.findall(r"[^\W_]+", words)
    joined = " ".join(tokens)
    if "day before yesterday" in joined or any(token in _BEFORE for token in tokens):
        return today - timedelta(days=2)
    if any(token in _TODAY for token in tokens):
        return today
    ago = re.search(r"(\d+)\s*(?:days?|din)\s*(?:ago|pehle|pahle|पहले|दिन)?", joined)
    if ago and ("ago" in tokens or "pehle" in tokens or "pahle" in tokens or "पहले" in tokens):
        return today - timedelta(days=int(ago.group(1)))
    if any(token in _YESTERDAY for token in tokens):
        return today - timedelta(days=1)
    for token in tokens:
        number = _HINDI_DAYS.get(token)
        if token in _WEEKDAYS:
            number = _WEEKDAYS.index(token)
        if number is not None:
            back = (today.weekday() - number) % 7
            if "last" in tokens and back == 0:
                back = 7
            return today - timedelta(days=back)
    return _dated(joined, tokens, words, today)


def _dated(joined: str, tokens: list[str], words: str, today: date) -> date | None:
    iso = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", words)
    try:
        if iso:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        numeric = re.search(r"(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?", words)
        if numeric:
            year = int(numeric.group(3) or today.year)
            year += 2000 if year < 100 else 0
            return _not_ahead(date(year, int(numeric.group(2)), int(numeric.group(1))), today)
        months = [
            i + 1 for i, month in enumerate(_MONTHS) if month in tokens or month[:3] in tokens
        ]
        numbers = [int(token) for token in tokens if token.isdigit()]
        if months and numbers:
            day = next((n for n in numbers if n <= 31), None)
            year = next((n for n in numbers if n > 31), today.year)
            if day:
                return _not_ahead(date(year, months[0], day), today, same_year=year == today.year)
    except ValueError:
        return None
    return None


def _not_ahead(day: date, today: date, *, same_year: bool = True) -> date:
    """ "12 December" said in January means last December."""
    if day > today and same_year:
        try:
            return day.replace(year=day.year - 1)
        except ValueError:
            return day
    return day


def total_from(thing: dict[str, Any], quantity: Decimal | None) -> int | None:
    """What a line cost together: the sum as said, or the price of one times the quantity."""
    total = parse_money(thing.get("sum"))
    if total is not None:
        return total
    each = parse_money(thing.get("each"))
    if each is not None and quantity is not None:
        paise = (Decimal(each) * quantity).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        return int(paise) if paise > 0 else None
    return None


_CATEGORIES = (
    ("rent", ("rent", "kiraya", "किराया", "kiraaya")),
    (
        "wages",
        (
            "salary",
            "salaries",
            "wage",
            "wages",
            "payroll",
            "tankhwah",
            "तनख्वाह",
            "वेतन",
            "pagar",
            "पगार",
        ),
    ),
    (
        "utilities",
        (
            "electricity",
            "water",
            "internet",
            "wifi",
            "phone bill",
            "gas",
            "bijli",
            "बिजली",
            "utilities",
        ),
    ),
    (
        "marketing",
        ("ads", "ad ", "advert", "marketing", "promotion", "instagram", "facebook", "विज्ञापन"),
    ),
    ("platform_fees", ("commission", "platform fee", "marketplace fee")),
    ("supplies", ("supplies", "material", "wax", "packaging", "raw", "stock", "सामान")),
)


def category_of(what: str) -> str:
    low = f"{what.lower()} "
    for category, words in _CATEGORIES:
        if any(word in low for word in words):
            return category
    return "other"


_OWN_MONEY = (
    "my own money",
    "own money",
    "invested",
    "investment",
    "capital",
    "owner",
    "put in",
    "अपना पैसा",
)


def build(things: list[dict[str, Any]], today: date) -> list[tuple[str, dict[str, Any]]]:
    """From copied words to ``(kind, data)`` for ``writing.look``. Whatever cannot be read
    stays out, and the card of that kind says what is missing."""
    built = []
    for thing in things:
        kind = str(thing.get("kind") or "")
        what = " ".join(str(thing.get("what") or "").split())
        party = " ".join(str(thing.get("party") or "").split())
        day = parse_day(thing.get("day"), today)
        data: dict[str, Any] = {}
        if day is None:
            data["on"] = "unreadable"  # day_of() calls it "not a date"
        elif day != today:
            data["on"] = day.isoformat()
        amount = parse_money(thing.get("amount"))
        if kind == "spent":
            data |= {
                "amount_minor": amount,
                "what": what,
                "to": party,
                "category": category_of(what),
            }
        elif kind == "came_in":
            own = any(word in what.lower() for word in _OWN_MONEY)
            data |= {
                "amount_minor": amount,
                "from": party,
                "what": what,
                "category": "owner_funds" if own else "sales",
            }
        elif kind in ("bought", "sold", "made", "used", "counted"):
            data |= _stock_data(thing, kind, amount, what, party)
        else:
            continue
        built.append((kind, data))
    return built


def _stock_data(
    thing: dict[str, Any], kind: str, amount: int | None, what: str, party: str
) -> dict[str, Any]:
    lines = []
    raw = [entry for entry in thing.get("items") or [] if isinstance(entry, dict)]
    for entry in raw:
        read = parse_quantity(entry.get("quantity"))
        quantity, unit = read if read else (None, None)
        line: dict[str, Any] = {
            "name": " ".join(str(entry.get("name") or "").split()),
            "quantity": None if quantity is None else format(quantity, "f"),
            "unit": unit,
        }
        total = total_from(entry, quantity)
        if total is None and amount is not None and len(raw) == 1 and kind in ("bought", "sold"):
            total = amount
        if kind in ("bought", "sold") and total is not None:
            line["total_minor"] = total
        lines.append(line)
    paid = str(thing.get("paid") or "not_said") != "no"
    data: dict[str, Any] = {"items": lines}
    if kind == "bought":
        data |= {"seller": party, "paid": paid}
    elif kind == "sold":
        data |= {"customer": party, "paid": paid}
    elif kind == "used":
        data["what"] = what
    return data


# --- Simple English sentences, read by code (no AI needed) ---------------------------------------

_AMOUNT = r"(?:₹\s*|rs\.?\s*|inr\s*)?\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lac)?"
_QUANTITY = r"\d+(?:\.\d+)?\s*(?:kg|g|ml|l|pcs|pieces?|nos)?"
_DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday"
_DAY = rf"(?:today|yesterday|day before yesterday|\d+ days ago|on (?:{_DAYS})|last (?:{_DAYS}))"
_END = rf"(?:\s+(?P<day>{_DAY}))?\s*\.?$"
_I = r"^(?:i\s+)?"
_AHEAD = re.compile(r"\b(?:tomorrow|will|next|going to|shall|tonight)\b", re.I)
_SIMPLE = (
    (
        "spent",
        re.compile(
            rf"{_I}(?:paid|spent)\s+(?P<amount>{_AMOUNT})\s+(?:for|on)\s+(?P<what>[a-z][a-z ]*?)"
            rf"(?:\s+to\s+(?P<party>[a-z][a-z ]*?))?{_END}",
            re.I,
        ),
    ),
    (
        "came_in",
        re.compile(
            rf"{_I}(?:received|got)\s+(?P<amount>{_AMOUNT})\s+from\s+(?P<party>[a-z][a-z ]*?)"
            rf"(?:\s+for\s+(?P<what>[a-z][a-z ]*?))?{_END}",
            re.I,
        ),
    ),
    (
        "sold",
        re.compile(
            rf"{_I}sold\s+(?P<quantity>{_QUANTITY})\s+(?P<name>[a-z][a-z ]*?)\s+for\s+"
            rf"(?P<amount>{_AMOUNT})(?:\s+to\s+(?P<party>[a-z][a-z ]*?))?{_END}",
            re.I,
        ),
    ),
    (
        "bought",
        re.compile(
            rf"{_I}bought\s+(?P<quantity>{_QUANTITY})\s+(?P<name>[a-z][a-z ]*?)\s+for\s+"
            rf"(?P<amount>{_AMOUNT})(?:\s+from\s+(?P<party>[a-z][a-z ]*?))?{_END}",
            re.I,
        ),
    ),
)


def quick(text: str) -> list[dict[str, Any]] | None:
    """One thing from a simple English sentence, else None and the AI reads it."""
    sentence = " ".join(text.split())
    if _AHEAD.search(sentence):
        return None  # only what already happened is written down
    for kind, pattern in _SIMPLE:
        found = pattern.match(sentence)
        if found:
            parts = found.groupdict()
            thing: dict[str, Any] = {
                "kind": kind,
                "amount": parts.get("amount") or "",
                "what": parts.get("what") or "",
                "party": parts.get("party") or "",
                "day": parts.get("day") or "",
                "paid": "not_said",
            }
            if kind in ("bought", "sold"):
                thing["items"] = [
                    {"name": parts["name"], "quantity": parts["quantity"], "sum": "", "each": ""}
                ]
            return [thing]
    return None
