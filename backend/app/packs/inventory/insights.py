"""What the stock means: how fast it is used and how long it lasts."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_FLOOR, Decimal

from sqlalchemy import func, select

from app.core.key_numbers import KeyNumberValue
from app.core.scope import scoped
from app.extensions import db
from app.models.company import Company
from app.packs.inventory.models import Item, PurchaseOrder, SalesOrder, StockMovement
from app.packs.inventory.stock import ZERO, still_counts, stock_levels
from app.services.company.companies import today_in

# Average use is taken over the last four weeks, so every weekday counts equally
USAGE_WINDOW_DAYS = 28


@dataclass(frozen=True)
class StockStatus:
    """``days_left`` is None when the item was not used lately, so nobody can tell."""

    on_hand: Decimal
    days_left: int | None
    reorder: bool


def usage_per_day(
    company_id: uuid.UUID, *, on: date, before_movement: int | None = None
) -> dict[uuid.UUID, Decimal]:
    """Average daily use (sold or put into products) of each item used lately."""
    start = on - timedelta(days=USAGE_WINDOW_DAYS - 1)
    known = [] if before_movement is None else [StockMovement.seq < before_movement]
    first_day = dict(
        db.session.execute(
            select(StockMovement.item_id, func.min(StockMovement.moved_on))
            .where(StockMovement.company_id == company_id, *known)
            .group_by(StockMovement.item_id)
        ).all()
    )
    used = db.session.execute(
        select(StockMovement.item_id, -func.sum(StockMovement.quantity))
        .where(
            StockMovement.company_id == company_id,
            StockMovement.reason.in_(("sale", "production")),
            StockMovement.quantity < 0,
            StockMovement.moved_on.between(start, on),
            # What was written down and then undone was never used
            *still_counts(),
            *known,
        )
        .group_by(StockMovement.item_id)
    )
    # A newly added item is averaged over the days it has existed
    return {
        item_id: quantity / ((on - max(start, first_day[item_id])).days + 1)
        for item_id, quantity in used
    }


def stock_status(
    company_id: uuid.UUID, items: list[Item], *, on: date, before_movement: int | None = None
) -> dict[uuid.UUID, StockStatus]:
    """``StockStatus`` per item id.

    ``before_movement`` (a movement's ``seq``) gives the status as it was before that one.
    """
    levels = stock_levels(company_id, until=on, before_movement=before_movement)
    usage = usage_per_day(company_id, on=on, before_movement=before_movement)
    result = {}
    for item in items:
        on_hand = levels.get(item.id, ZERO)
        per_day = usage.get(item.id)
        days_left = (
            int((on_hand / per_day).to_integral_value(rounding=ROUND_FLOOR)) if per_day else None
        )
        runs_low = on_hand == 0 if days_left is None else days_left <= (item.reorder_days or 0)
        result[item.id] = StockStatus(
            on_hand=on_hand,
            days_left=days_left,
            reorder=item.reorder_days is not None and runs_low,
        )
    return result


# --- Key numbers --------------------------------------------------------------------------


def first_to_run_out(company: Company) -> tuple[int, str] | None:
    """The material that lasts the shortest time, as (days, name). None: nothing is known."""
    query = scoped(Item, company.id).where(Item.status == "active", Item.kind == "material")
    items = list(db.session.scalars(query))
    status = stock_status(company.id, items, on=today_in(company))
    known = [
        (status[item.id].days_left, item.name)
        for item in items
        if status[item.id].days_left is not None
    ]
    return min(known) if known else None


def stock_days_left(company: Company) -> KeyNumberValue:
    """Days until the first material runs out."""
    found = first_to_run_out(company)
    if found is None:
        return KeyNumberValue(None)
    days, name = found
    return KeyNumberValue(days, f"{name} runs out first", subject=name)


def orders_this_week(company: Company) -> KeyNumberValue:
    """Sales orders since Monday, where the business is."""
    today = today_in(company)
    monday = today - timedelta(days=today.weekday())
    total, waiting = db.session.execute(
        select(
            func.count(),
            func.count().filter(SalesOrder.status == "confirmed"),
        ).where(
            SalesOrder.company_id == company.id,
            SalesOrder.status != "cancelled",
            SalesOrder.ordered_on.between(monday, today),
        )
    ).one()
    return KeyNumberValue(total, f"{waiting} not delivered yet" if waiting else None)


def open_purchase_orders(company: Company) -> KeyNumberValue:
    total, late = db.session.execute(
        select(
            func.count(),
            func.count().filter(PurchaseOrder.expected_at < today_in(company)),
        ).where(
            PurchaseOrder.company_id == company.id,
            PurchaseOrder.status.in_(("ordered", "part_received")),
        )
    ).one()
    return KeyNumberValue(total, f"{late} later than expected" if late else None)
