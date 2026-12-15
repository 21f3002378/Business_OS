"""Order lines, checked the same way for purchases and sales."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.core.errors import AppError, ValidationFailedError
from app.core.quantities import total_of
from app.packs.inventory.items import get_item
from app.packs.inventory.models import Item
from app.packs.inventory.units import Quantity, to_item_unit


@dataclass(frozen=True)
class Line:
    """What is ordered. Without a price, the current price is used."""

    item_id: uuid.UUID
    quantity: Quantity
    price_minor: int | None = None
    unit: str | None = None
    # The exact sum, when it is not quantity times price: "7 pieces for ₹100"
    total_minor: int | None = None


@dataclass(frozen=True)
class CheckedLine:
    item: Item
    quantity: Decimal
    price_minor: int
    exact_minor: int | None = None

    @property
    def total_minor(self) -> int:
        return total_of(self.quantity, self.price_minor, self.exact_minor)


def check_lines(
    company_id: uuid.UUID, lines: list[Line], default_price: Callable[[Item], int | None]
) -> list[CheckedLine]:
    """Each item once, a positive quantity, and a price (given or from ``default_price``)."""
    if not lines:
        raise ValidationFailedError("An order needs at least one line.")
    checked: list[CheckedLine] = []
    for line in lines:
        item = get_item(company_id, line.item_id)
        if item.status != "active":
            raise AppError(f"{item.name} is archived.", code="item_archived", status=409)
        if any(other.item.id == item.id for other in checked):
            raise ValidationFailedError(f"{item.name} is on the order twice.")
        quantity = to_item_unit(line.quantity, item.unit, line.unit)
        if quantity <= 0:
            raise ValidationFailedError("An order quantity must be more than zero.")
        exact = line.total_minor
        if exact is not None:
            if isinstance(exact, bool) or not isinstance(exact, int) or exact <= 0:
                raise ValidationFailedError("A sum must be a whole number of paise above zero.")
            # The price of one is only worked out, for the price history
            price = int((Decimal(exact) / quantity).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        else:
            price = line.price_minor if line.price_minor is not None else default_price(item)
        if price is None:
            raise ValidationFailedError(f"{item.name} has no price yet. Enter one.")
        if isinstance(price, bool) or not isinstance(price, int) or price < 0:
            raise ValidationFailedError("A price must be a whole number of paise.")
        checked.append(CheckedLine(item, quantity, price, exact))
    if sum(line.total_minor for line in checked) <= 0:
        raise ValidationFailedError("An order must be worth more than zero.")
    return checked
