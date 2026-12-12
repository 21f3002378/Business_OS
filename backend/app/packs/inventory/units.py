"""Quantities: exact decimals with a unit, and exact conversion between units.

Never a float: 0.1 + 0.2 must be 0.3 for stock as well as for money.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.core.errors import ValidationFailedError

# unit: (what it measures, how many of the smallest unit it holds)
UNITS: dict[str, tuple[str, int]] = {
    "g": ("weight", 1),
    "kg": ("weight", 1000),
    "ml": ("volume", 1),
    "l": ("volume", 1000),
    "pcs": ("count", 1),
}
STEP = Decimal("0.000001")
_LIMIT = Decimal(10) ** 11

Quantity = Decimal | int | str


def check_unit(unit: str) -> str:
    if unit not in UNITS:
        raise ValidationFailedError(f"A unit is one of: {', '.join(UNITS)}.")
    return unit


def to_item_unit(quantity: Quantity, item_unit: str, given_unit: str | None = None) -> Decimal:
    """``quantity`` as an exact decimal in the item's unit (500 g of a kg item is 0.5)."""
    given_unit = check_unit(given_unit or item_unit)
    if isinstance(quantity, bool) or not isinstance(quantity, Decimal | int | str):
        raise ValidationFailedError("A quantity must be an exact number, never a float.")
    try:
        value = Decimal(quantity)
    except InvalidOperation as error:
        raise ValidationFailedError("A quantity must be a number.") from error
    if not value.is_finite() or abs(value) >= _LIMIT:
        raise ValidationFailedError("That quantity is too large.")

    measures, factor = UNITS[given_unit]
    item_measures, item_factor = UNITS[item_unit]
    if measures != item_measures:
        raise ValidationFailedError(f"{given_unit} cannot be converted to {item_unit}.")
    value = value * factor / item_factor
    rounded = value.quantize(STEP)
    if rounded != value:
        raise ValidationFailedError(f"That cannot be measured exactly in {item_unit}.")
    if measures == "count" and value != value.to_integral_value():
        raise ValidationFailedError("Pieces are counted in whole numbers.")
    return rounded


def plain(quantity: Decimal) -> str:
    """``Decimal("5.000000")`` as ``"5"``: no trailing zeros, no exponent."""
    text = format(quantity, "f")
    return (text.rstrip("0").rstrip(".") if "." in text else text) or "0"


def line_total_minor(quantity: Decimal, price_minor: int) -> int:
    """Rounded once per order line, half up, to whole paise."""
    return int((quantity * price_minor).quantize(Decimal(1), rounding=ROUND_HALF_UP))
