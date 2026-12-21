"""Stock: every change is a movement, and the stock level is their sum.

Stock can never go below zero on any day. The items are locked before the check, in a
fixed order, so two sales at once cannot both take the last piece or block each other.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.extra_fields import clean_extra_fields
from app.core.history import Actor
from app.core.pagination import Page, paginate
from app.core.quantities import plain
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.packs.inventory.items import get_item, quantities_text, recipe_of, record
from app.packs.inventory.models import Item, StockMovement
from app.packs.inventory.units import STEP, Quantity, to_item_unit
from app.services.company.companies import get_company, moment_on, origin_for
from app.services.records.ledger import Source

ZERO = Decimal(0)
PRODUCTION = "inv_production"
# Extra fields a template may ask for on every delivery from a supplier (decision D20)
STOCK_RECEIPT = "stock_receipt"


def adjust_stock(
    company_id: uuid.UUID,
    item_id: uuid.UUID,
    quantity: Quantity,
    *,
    note: str,
    on: date,
    actor: Actor,
    unit: str | None = None,
) -> None:
    """Opening stock, a correction after counting, or breakage. Always with a reason."""
    if not note.strip():
        raise ValidationFailedError("Say why the stock is being changed.")
    with transaction():
        item = get_item(company_id, item_id)
        change = to_item_unit(quantity, item.unit, unit)
        move_stock(
            company_id,
            {item.id: change},
            reason="adjustment",
            on=on,
            actor=actor,
            note=note.strip()[:200],
        )


def make_product(
    company_id: uuid.UUID, product_id: uuid.UUID, quantity: Quantity, *, on: date, actor: Actor
) -> uuid.UUID:
    """Use up the recipe's materials and add the product, in one step.

    Returns the id that the movements share as their source.
    """
    with transaction():
        product = get_item(company_id, product_id)
        made = to_item_unit(quantity, product.unit)
        if made <= 0:
            raise ValidationFailedError("Make at least one.")
        recipe = recipe_of(company_id, product.id)
        if not recipe:
            raise AppError(f"{product.name} has no recipe yet.", code="no_recipe", status=409)
        changes = {product.id: made}
        for line in recipe:
            used = line.quantity * made
            if used != used.quantize(STEP):
                raise ValidationFailedError("That amount cannot be measured exactly.")
            changes[line.material_id] = -used.quantize(STEP)
        batch = Source(PRODUCTION, uuid.uuid4())
        move_stock(company_id, changes, reason="production", on=on, actor=actor, source=batch)
    return batch.id


def move_stock(
    company_id: uuid.UUID,
    changes: dict[uuid.UUID, Decimal],
    *,
    reason: str,
    on: date,
    actor: Actor,
    source: Source | None = None,
    note: str | None = None,
    extra: dict[str, Any] | None = None,
) -> list[StockMovement]:
    """Write movements (item unit, + in, - out) after checking there is enough of each."""
    if not changes or any(change == 0 for change in changes.values()):
        raise ValidationFailedError("A stock change cannot be zero.")
    with transaction():
        company = get_company(company_id)
        items = _lock_items(company_id, list(changes))
        for item_id, change in changes.items():
            if change < 0:
                _check_enough(items[item_id], -change, on)
        attributes = clean_extra_fields(company, STOCK_RECEIPT, extra)
        movements = [
            StockMovement(
                id=uuid.uuid4(),
                company_id=company_id,
                item_id=item_id,
                moved_on=on,
                quantity=change,
                reason=reason,
                note=note,
                source_type=source.type if source else None,
                source_id=source.id if source else None,
                attributes=attributes,
                data_origin=origin_for(company, actor),
            )
            for item_id, change in changes.items()
        ]
        db.session.add_all(movements)
        db.session.flush()
        numbers = [movement.seq for movement in movements]
        record(
            company_id,
            "inv.stock_moved",
            source.type if source else "inv_item",
            source.id if source else movements[0].item_id,
            actor,
            {
                "reason": reason,
                "date": on,
                "quantities": quantities_text(changes),
                # So that the dispatcher can tell the stock before and after this event
                "movement_numbers": [min(numbers), max(numbers)],
            },
            occurred_at=moment_on(company, on),
        )
    return movements


def level_on(item: Item, on: date) -> Decimal:
    """What the books say is in stock at the end of a day."""
    total = db.session.scalar(
        select(func.coalesce(func.sum(StockMovement.quantity), 0)).where(
            StockMovement.item_id == item.id, StockMovement.moved_on <= on
        )
    )
    return Decimal(total)


def still_counts() -> tuple:
    """Conditions for movements that were not undone and are not an undo themselves:
    for use per day, what sold, what was made."""
    return (
        StockMovement.undoes_id.is_(None),
        StockMovement.id.not_in(
            select(StockMovement.undoes_id).where(StockMovement.undoes_id.is_not(None))
        ),
    )


def undo_movements(company_id: uuid.UUID, source: Source, *, actor: Actor) -> list[StockMovement]:
    """Take back what a sale, a batch or a delivery moved: one opposite movement for each
    original, on the same day. Refused when the goods are already used up."""
    with transaction():
        company = get_company(company_id)
        originals = list(
            db.session.scalars(
                scoped(StockMovement, company_id)
                .where(
                    StockMovement.source_type == source.type,
                    StockMovement.source_id == source.id,
                    *still_counts(),
                )
                .order_by(StockMovement.moved_on.desc(), StockMovement.seq)
            )
        )
        if not originals:
            return []
        items = _lock_items(company_id, sorted({movement.item_id for movement in originals}))
        made: list[StockMovement] = []
        days = sorted({movement.moved_on for movement in originals}, reverse=True)
        for day in days:
            of_day = [movement for movement in originals if movement.moved_on == day]
            gone: dict[uuid.UUID, Decimal] = {}
            for movement in of_day:
                gone[movement.item_id] = gone.get(movement.item_id, ZERO) - movement.quantity
            # What the original added must still be there, today and on every later day
            for item_id, change in gone.items():
                if change < 0:
                    try:
                        _check_enough(items[item_id], -change, day)
                    except AppError as error:
                        raise AppError(
                            f"{error.message} It cannot be undone.",
                            code="already_used",
                            status=409,
                        ) from error
            opposite = [
                StockMovement(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    item_id=movement.item_id,
                    moved_on=day,
                    quantity=-movement.quantity,
                    reason=movement.reason,
                    note="Undone",
                    source_type=movement.source_type,
                    source_id=movement.source_id,
                    undoes_id=movement.id,
                    attributes={},
                    data_origin=origin_for(company, actor),
                )
                for movement in of_day
            ]
            db.session.add_all(opposite)
            db.session.flush()
            numbers = [movement.seq for movement in opposite]
            record(
                company_id,
                "inv.stock_moved",
                source.type,
                source.id,
                actor,
                {
                    "reason": of_day[0].reason,
                    "date": day,
                    "quantities": quantities_text(gone),
                    "movement_numbers": [min(numbers), max(numbers)],
                    "undone": True,
                },
                occurred_at=moment_on(company, day),
            )
            made.extend(opposite)
    return made


def _lock_items(company_id: uuid.UUID, item_ids: list[uuid.UUID]) -> dict[uuid.UUID, Item]:
    rows = db.session.scalars(
        scoped(Item, company_id).where(Item.id.in_(item_ids)).order_by(Item.id).with_for_update()
    ).all()
    items = {item.id: item for item in rows}
    if len(items) != len(set(item_ids)):
        raise NotFoundError("We could not find one of those items.", code="item_not_found")
    return items


def _check_enough(item: Item, needed: Decimal, on: date) -> None:
    """Enough on that day, and still enough on every later day already recorded."""
    available = available_on(item, on)
    if needed > available:
        raise AppError(
            f"Only {plain(max(available, ZERO))} {item.unit} of {item.name} left; "
            f"{plain(needed)} {item.unit} needed.",
            code="not_enough_stock",
            status=409,
        )


def available_on(item: Item, on: date) -> Decimal:
    """What can be taken on a day without any later day going below zero."""
    change = func.sum(StockMovement.quantity)
    mine = StockMovement.item_id == item.id
    level = db.session.scalar(
        select(func.coalesce(change, 0)).where(mine, StockMovement.moved_on <= on)
    )
    lowest = level = Decimal(level)
    later_days = db.session.execute(
        select(StockMovement.moved_on, change)
        .where(mine, StockMovement.moved_on > on)
        .group_by(StockMovement.moved_on)
        .order_by(StockMovement.moved_on)
    )
    for _, quantity in later_days:
        level += quantity
        lowest = min(lowest, level)
    return lowest


def stock_levels(
    company_id: uuid.UUID, *, until: date | None = None, before_movement: int | None = None
) -> dict[uuid.UUID, Decimal]:
    """Stock of every item that ever moved, optionally at the end of a day."""
    query = (
        select(StockMovement.item_id, func.sum(StockMovement.quantity))
        .where(StockMovement.company_id == company_id)
        .group_by(StockMovement.item_id)
    )
    if until is not None:
        query = query.where(StockMovement.moved_on <= until)
    if before_movement is not None:
        query = query.where(StockMovement.seq < before_movement)
    return {item_id: quantity for item_id, quantity in db.session.execute(query)}


def moved_by_source(
    company_id: uuid.UUID, source_type: str, source_ids: list[uuid.UUID]
) -> dict[uuid.UUID, dict[uuid.UUID, Decimal]]:
    """What each order or batch moved, per item."""
    rows = db.session.execute(
        select(StockMovement.source_id, StockMovement.item_id, func.sum(StockMovement.quantity))
        .where(
            StockMovement.company_id == company_id,
            StockMovement.source_type == source_type,
            StockMovement.source_id.in_(source_ids),
        )
        .group_by(StockMovement.source_id, StockMovement.item_id)
    )
    moved: dict[uuid.UUID, dict[uuid.UUID, Decimal]] = {}
    for source_id, item_id, quantity in rows:
        moved.setdefault(source_id, {})[item_id] = quantity
    return moved


def list_movements(
    company_id: uuid.UUID,
    item_id: uuid.UUID,
    *,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    get_item(company_id, item_id)
    query = scoped(StockMovement, company_id).where(StockMovement.item_id == item_id)
    columns = [StockMovement.moved_on, StockMovement.seq]
    return paginate(query, columns, cursor=cursor, limit=limit, newest_first=True)
