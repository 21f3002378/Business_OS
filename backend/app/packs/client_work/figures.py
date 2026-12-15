"""The arithmetic of a quote (decision D70). Only code adds up, never a model."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.core.errors import ValidationFailedError
from app.core.quantities import line_total_minor, plain
from app.packs.client_work.models import PAYMENT_WAYS, PriceItem

START, MIDDLE, END = "start", "middle", "end"
PART_LABELS = {
    START: "before the start",
    MIDDLE: "when half of the work is done",
    END: "when the work is finished",
}
MOST_OF_ONE = Decimal(10_000)
# Ten crore rupees in paise. A larger quote is a mistake in a number
MOST_TOTAL_MINOR = 100_000_000_00


@dataclass(frozen=True)
class Wanted:
    """A line of the price list and how much of it."""

    item_id: uuid.UUID
    quantity: Decimal


@dataclass(frozen=True)
class Priced:
    item_id: uuid.UUID
    name: str
    unit: str
    quantity: Decimal
    price_minor: int

    @property
    def total_minor(self) -> int:
        return line_total_minor(self.quantity, self.price_minor)


@dataclass(frozen=True)
class Figures:
    lines: tuple[Priced, ...]
    discount_percent: int
    # (what has to happen first, how much)
    parts: tuple[tuple[str, int], ...]
    valid_until: date
    payment_way: str = "parts"

    @property
    def subtotal_minor(self) -> int:
        return sum(line.total_minor for line in self.lines)

    @property
    def total_minor(self) -> int:
        return self.subtotal_minor - self.discount_minor

    @property
    def discount_minor(self) -> int:
        return discount(self.subtotal_minor, self.discount_percent)


def discount(subtotal_minor: int, percent: int) -> int:
    exact = Decimal(subtotal_minor) * percent / 100
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def work_out(
    items: dict[uuid.UUID, PriceItem],
    wanted: list[Wanted],
    *,
    discount_percent: int,
    half_and_half_up_to_minor: int,
    valid_until: date,
    payment_way: str = "parts",
) -> Figures:
    """``items`` are the lines of the price list that are in use."""
    if not wanted:
        raise ValidationFailedError("A quote needs at least one line of your price list.")
    if len({each.item_id for each in wanted}) < len(wanted):
        raise ValidationFailedError("A line of your price list is there twice.")
    if not 0 <= discount_percent < 100:
        raise ValidationFailedError("A discount is between 0 and 99 percent.")
    lines = []
    for each in wanted:
        item = items.get(each.item_id)
        if item is None:
            raise ValidationFailedError("One of the lines is not in your price list any more.")
        lines.append(
            Priced(item.id, item.name, item.unit, check_quantity(each.quantity), item.price_minor)
        )
    subtotal = sum(line.total_minor for line in lines)
    total = subtotal - discount(subtotal, discount_percent)
    if not 0 < total <= MOST_TOTAL_MINOR:
        raise ValidationFailedError("The total is not possible. Please check the quantities.")
    parts = split(total, half_and_half_up_to_minor, payment_way)
    return Figures(tuple(lines), discount_percent, parts, valid_until, payment_way)


def check_quantity(quantity: Decimal) -> Decimal:
    if not quantity.is_finite() or not 0 < quantity <= MOST_OF_ONE:
        raise ValidationFailedError(f"A quantity is more than 0, and at most {MOST_OF_ONE:,}.")
    if quantity != quantity.quantize(Decimal("0.01")):
        raise ValidationFailedError("A quantity has at most two decimals.")
    return quantity


def split(
    total_minor: int, half_and_half_up_to_minor: int, payment_way: str = "parts"
) -> tuple[tuple[str, int], ...]:
    """Everything before the start, everything after the work, or (the proposal) two halves
    or three thirds of a large job. In whole rupees; the last part takes what is left, so the
    parts always add up to the total."""
    if payment_way not in PAYMENT_WAYS:
        raise ValidationFailedError("Choose before the work, in parts, or after the work.")
    if payment_way == "before":
        return ((START, total_minor),)
    if payment_way == "after":
        return ((END, total_minor),)
    keys = [START, END] if total_minor <= half_and_half_up_to_minor else [START, MIDDLE, END]
    each = total_minor // len(keys) // 100 * 100
    if each == 0:
        return ((END, total_minor),)
    last = total_minor - each * (len(keys) - 1)
    return tuple((key, last if key == keys[-1] else each) for key in keys)


def count_of(quantity: Decimal, unit: str) -> str:
    """ "3 months", "7 pages", and only "2" for what is sold by the piece."""
    number = plain(quantity)
    if unit.casefold() in ("each", "piece", "pcs"):
        return number
    plural = unit.isalpha() and quantity != 1 and not unit.endswith("s") and len(unit) > 2
    return f"{number} {unit}{'s' if plural else ''}"
