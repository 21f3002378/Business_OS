"""Where the stock stands: what to reorder, what can still be made, and when it ran low.

All of it is arithmetic on the records (design-v3 section 7: code, no model).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_FLOOR, Decimal

from app.core.history import emit_event
from app.core.scope import scoped
from app.extensions import db
from app.models.company import Company
from app.models.history import Event
from app.packs.inventory.insights import stock_status
from app.packs.inventory.models import Item, PurchaseOrder, RecipeLine
from app.packs.inventory.purchasing import outstanding_quantities
from app.packs.inventory.stock import ZERO, stock_levels
from app.services.company.companies import get_company, today_in

STOCK_MOVED = "inv.stock_moved"
STOCK_BELOW_THRESHOLD = "inv.stock_below_threshold"
OPEN_ORDER = ("ordered", "part_received")


@dataclass(frozen=True)
class OnOrder:
    """What suppliers still have to deliver of one item."""

    quantity: Decimal
    # The earliest promised day of these orders, if any was promised
    expected_on: date | None


@dataclass(frozen=True)
class ItemPosition:
    item_id: uuid.UUID
    name: str
    unit: str
    on_hand: Decimal
    # None: not used lately, so nobody can tell
    days_left: int | None
    reorder_days: int
    reorder: bool
    on_order: OnOrder | None


@dataclass(frozen=True)
class Buildable:
    """How many of a product today's stock is enough for, looking at that product alone."""

    item_id: uuid.UUID
    name: str
    unit: str
    quantity: int
    # The material that stops it; more than one when they run out together
    limited_by: tuple[str, ...]


@dataclass(frozen=True)
class StockPosition:
    day: date
    # Everything with a reorder level, the most urgent first
    items: tuple[ItemPosition, ...]
    products: tuple[Buildable, ...]

    @property
    def low(self) -> tuple[ItemPosition, ...]:
        return tuple(item for item in self.items if item.reorder)

    @property
    def fine(self) -> tuple[ItemPosition, ...]:
        return tuple(item for item in self.items if not item.reorder)


def stock_position(company: Company) -> StockPosition:
    day = today_in(company)
    query = scoped(Item, company.id).where(Item.status == "active").order_by(Item.name, Item.id)
    items = list(db.session.scalars(query))
    names = _distinct_names(items)
    watched = [item for item in items if item.reorder_days is not None]
    status = stock_status(company.id, watched, on=day)
    coming = on_order(company.id)
    positions = [
        ItemPosition(
            item_id=item.id,
            name=names[item.id],
            unit=item.unit,
            on_hand=status[item.id].on_hand,
            days_left=status[item.id].days_left,
            reorder_days=item.reorder_days,
            reorder=status[item.id].reorder,
            on_order=coming.get(item.id),
        )
        for item in watched
    ]
    positions.sort(key=lambda item: (not item.reorder, _urgency(item), item.name))
    return StockPosition(day, tuple(positions), _buildable(company.id, items, names, day))


def _urgency(item: ItemPosition) -> int:
    if item.days_left is None:
        return 0 if item.on_hand == 0 else 10**6
    return item.days_left


def _distinct_names(items: list[Item]) -> dict[uuid.UUID, str]:
    """Two items may share a name; a number keeps them apart in a report."""
    names, seen = {}, {}
    for item in items:
        count = seen[item.name] = seen.get(item.name, 0) + 1
        names[item.id] = item.name if count == 1 else f"{item.name} ({count})"
    return names


def on_order(company_id: uuid.UUID) -> dict[uuid.UUID, OnOrder]:
    """Per item, what open purchase orders still have to bring."""
    query = scoped(PurchaseOrder, company_id).where(PurchaseOrder.status.in_(OPEN_ORDER))
    coming: dict[uuid.UUID, OnOrder] = {}
    for order in db.session.scalars(query):
        for item_id, left in outstanding_quantities(company_id, order.id).items():
            if left <= 0:
                continue
            before = coming.get(item_id, OnOrder(ZERO, None))
            days = [day for day in (before.expected_on, order.expected_at) if day]
            coming[item_id] = OnOrder(before.quantity + left, min(days, default=None))
    return coming


def _buildable(
    company_id: uuid.UUID, items: list[Item], names: dict[uuid.UUID, str], day: date
) -> tuple[Buildable, ...]:
    recipes: dict[uuid.UUID, list[RecipeLine]] = {}
    for line in db.session.scalars(scoped(RecipeLine, company_id)):
        recipes.setdefault(line.product_id, []).append(line)
    levels = stock_levels(company_id, until=day)
    result = []
    for item in items:
        if item.id not in recipes:
            continue
        enough_for = {
            line.material_id: int(
                (max(levels.get(line.material_id, ZERO), ZERO) / line.quantity).to_integral_value(
                    rounding=ROUND_FLOOR
                )
            )
            for line in recipes[item.id]
        }
        quantity = min(enough_for.values())
        stops = sorted(
            names.get(material_id, "an archived item")
            for material_id, enough in enough_for.items()
            if enough == quantity
        )
        result.append(Buildable(item.id, names[item.id], item.unit, quantity, tuple(stops)))
    return tuple(sorted(result, key=lambda product: (product.quantity, product.name)))


def notice_low_stock(event: Event) -> None:
    """React to ``inv.stock_moved``: tell when an item crossed its reorder level.

    It compares the stock just before and just after this movement, so an item that was
    already low tells nothing new, however many events are handled together.
    """
    taken = [uuid.UUID(key) for key, q in event.payload["quantities"].items() if Decimal(q) < 0]
    numbers = event.payload.get("movement_numbers")
    if not taken or not numbers:
        return
    first, last = numbers
    day = today_in(get_company(event.company_id))
    query = scoped(Item, event.company_id).where(
        Item.id.in_(taken), Item.reorder_days.is_not(None), Item.status == "active"
    )
    items = list(db.session.scalars(query.order_by(Item.id)))
    if not items:
        return
    before = stock_status(event.company_id, items, on=day, before_movement=first)
    after = stock_status(event.company_id, items, on=day, before_movement=last + 1)
    for item in items:
        if after[item.id].reorder and not before[item.id].reorder:
            emit_event(
                event.company_id,
                STOCK_BELOW_THRESHOLD,
                {"item_id": item.id, "days_left": after[item.id].days_left},
            )
