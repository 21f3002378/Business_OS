"""Exact quantities as text, and what a quantity costs. Never a float."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def plain(quantity: Decimal) -> str:
    """``Decimal("5.000000")`` as ``"5"``: no trailing zeros, no exponent."""
    text = format(quantity, "f")
    return (text.rstrip("0").rstrip(".") if "." in text else text) or "0"


def line_total_minor(quantity: Decimal, price_minor: int) -> int:
    """Rounded once per line, half up, to whole paise."""
    return int((quantity * price_minor).quantize(Decimal(1), rounding=ROUND_HALF_UP))
