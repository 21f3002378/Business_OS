"""S11-04: words become amounts, quantities and days by code, never by a model."""

from datetime import date
from decimal import Decimal

import pytest

from app.workforce.reading import build, parse_day, parse_money, parse_quantity, quick

TODAY = date(2026, 12, 15)  # a Tuesday


@pytest.mark.parametrize(
    ("words", "paise"),
    [
        ("₹2,000", 200_000), ("Rs. 450.50", 45_050), ("2k", 200_000), ("1.5 lakh", 15_000_000),
        ("1,50,000", 15_000_000), ("do hazaar rupaye", 200_000), ("दो हज़ार रुपये", 200_000),
        ("paanch sau", 50_000), ("₹10", 1_000), ("a lot", None), ("0", None), ("", None),
        ("₹0.001", None),
    ],
)  # fmt: skip
def test_amounts(words, paise):
    assert parse_money(words) == paise


@pytest.mark.parametrize(
    ("words", "found"),
    [
        ("7", (Decimal(7), None)), ("7 pieces", (Decimal(7), "pcs")), ("2 kg", (Decimal(2), "kg")),
        ("500 g", (Decimal(500), "g")), ("half kilo", (Decimal("0.5"), "kg")),
        ("aadha kilo", (Decimal("0.5"), "kg")), ("a dozen", (Decimal(12), "pcs")),
        ("do", (Decimal(2), None)), ("teen pcs", (Decimal(3), "pcs")), ("many", None), ("", None),
    ],
)  # fmt: skip
def test_quantities(words, found):
    assert parse_quantity(words) == found


@pytest.mark.parametrize(
    ("words", "day"),
    [
        ("", TODAY), ("today", TODAY), ("aaj", TODAY), ("yesterday", date(2026, 12, 14)),
        ("kal", date(2026, 12, 14)), ("कल", date(2026, 12, 14)), ("parson", date(2026, 12, 13)),
        ("Monday", date(2026, 12, 14)), ("Tuesday", TODAY), ("last Tuesday", date(2026, 12, 8)),
        ("3 days ago", date(2026, 12, 12)), ("12 December", date(2026, 12, 12)),
        ("12/12", date(2026, 12, 12)), ("2026-12-01", date(2026, 12, 1)),
        ("31 December", date(2025, 12, 31)), ("someday", None),
    ],
)  # fmt: skip
def test_days_never_look_ahead(words, day):
    assert parse_day(words, TODAY) == day


def test_simple_english_sentences_are_read_whole_or_not_at_all():
    [spent] = quick("I paid ₹450 for tea to Ravi yesterday.")
    assert (spent["kind"], spent["amount"], spent["what"], spent["party"], spent["day"]) == (
        "spent", "₹450", "tea", "Ravi", "yesterday",
    )  # fmt: skip
    [sold] = quick("sold 3 rose candles for 1350 to Meera on Monday")
    assert sold["items"] == [{"name": "rose candles", "quantity": "3", "sum": "", "each": ""}]
    assert quick("paid 100 for tea, and also sold candles") is None
    assert quick("What should I do next?") is None
    assert quick("Paid 2000 for rent tomorrow") is None


def test_a_sum_beats_a_price_of_one_and_one_amount_is_the_sum_of_one_line():
    line = {"name": "Wax", "quantity": "7", "sum": "₹100", "each": "₹20"}
    [(kind, data)] = build(
        [{"kind": "bought", "amount": "", "party": "", "day": "", "items": [line]}], TODAY
    )
    assert data["items"][0]["total_minor"] == 10_000 and data["items"][0]["quantity"] == "7"
    each = dict(line, sum="")
    [(_, data)] = build([{"kind": "bought", "items": [each]}], TODAY)
    assert data["items"][0]["total_minor"] == 14_000
    bare = dict(line, sum="", each="")
    [(_, data)] = build([{"kind": "sold", "amount": "₹450", "items": [bare]}], TODAY)
    assert data["items"][0]["total_minor"] == 45_000


def test_what_cannot_be_read_stays_empty_so_the_card_asks():
    [(_, data)] = build([{"kind": "spent", "amount": "plenty", "day": "someday"}], TODAY)
    assert data["amount_minor"] is None and data["on"] == "unreadable"
    assert build([{"kind": "dance"}], TODAY) == []
