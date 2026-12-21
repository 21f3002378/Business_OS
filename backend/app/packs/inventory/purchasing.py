"""Purchase orders: place, receive (in parts), pay (in parts), cancel.

Placing an order promises money (a ledger commitment); only paying moves cash.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.pagination import Page, paginate
from app.core.quantities import plain
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.ledger import LedgerEntry
from app.packs.inventory.items import (
    current_price,
    get_item,
    quantities_text,
    record,
    record_supplier_price,
)
from app.packs.inventory.models import PurchaseOrder, PurchaseOrderLine
from app.packs.inventory.orders import Line, check_lines
from app.packs.inventory.stock import ZERO, move_stock, moved_by_source, undo_movements
from app.packs.inventory.units import Quantity, to_item_unit
from app.services.company.companies import get_company, moment_on, origin_for
from app.services.records import ledger
from app.services.records.contacts import get_contact, get_contact_for_order
from app.services.records.ledger import Source

PURCHASE_ORDER = "inv_purchase_order"


def place_purchase_order(
    company_id: uuid.UUID,
    *,
    supplier_id: uuid.UUID,
    lines: list[Line],
    on: date,
    actor: Actor,
    expected_at: date | None = None,
    really_happened: bool = False,
) -> PurchaseOrder:
    """Order from a supplier at their current prices, or at the prices given.

    ``really_happened``: the owner bought it already, so the seller's smallest quantity is
    no reason to refuse."""
    with transaction():
        company = get_company(company_id)
        supplier = get_contact_for_order(company_id, supplier_id, ("supplier",))
        known = {
            line.item_id: current_price(company_id, supplier_id, line.item_id, on=on)
            for line in lines
        }
        checked = check_lines(
            company_id,
            lines,
            lambda item: known[item.id].price_minor if known[item.id] else None,
        )
        for line in checked:
            price = known[line.item.id]
            if (
                price
                and price.min_quantity
                and line.quantity < price.min_quantity
                and not really_happened
            ):
                raise AppError(
                    f"{supplier.name} sells at least {plain(price.min_quantity)} "
                    f"{line.item.unit} of {line.item.name}.",
                    code="below_minimum",
                    status=409,
                )
            # Every price we are charged joins the history
            if price and line.price_minor and price.price_minor != line.price_minor:
                record_supplier_price(
                    company_id,
                    supplier_id=supplier.id,
                    item_id=line.item.id,
                    price_minor=line.price_minor,
                    lead_days=price.lead_days,
                    min_quantity=price.min_quantity,
                    valid_from=on,
                    actor=actor,
                )
        if expected_at is None and any(known.values()):
            slowest = max(price.lead_days for price in known.values() if price)
            expected_at = on + timedelta(days=slowest)

        origin = origin_for(company, actor)
        order = PurchaseOrder(
            id=uuid.uuid4(),
            company_id=company.id,
            supplier_id=supplier.id,
            status="ordered",
            ordered_on=on,
            expected_at=expected_at,
            total_minor=sum(line.total_minor for line in checked),
            data_origin=origin,
        )
        db.session.add(order)
        db.session.flush()
        db.session.add_all(
            PurchaseOrderLine(
                id=uuid.uuid4(),
                company_id=company.id,
                order_id=order.id,
                item_id=line.item.id,
                quantity=line.quantity,
                price_minor=line.price_minor,
                total_minor=line.exact_minor,
                data_origin=origin,
            )
            for line in checked
        )
        ledger.record_commitment(
            company_id,
            order.total_minor,
            contact_id=supplier.id,
            category="supplies",
            on=on,
            description=f"Order to {supplier.name}",
            actor=actor,
            source=_source(order),
        )
        details = {"supplier_id": supplier.id, "total_minor": order.total_minor}
        _history(order, "inv.purchase_order_placed", on, actor, details)
    return order


def receive_purchase_order(
    company_id: uuid.UUID,
    order_id: uuid.UUID,
    *,
    on: date,
    actor: Actor,
    quantities: dict[uuid.UUID, Quantity] | None = None,
    extra: dict[str, Any] | None = None,
) -> PurchaseOrder:
    """Goods arrived: all that is outstanding, or the ``quantities`` given per item."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _refuse_cancelled(order)
        outstanding = outstanding_quantities(company_id, order.id)
        if quantities is None:
            arrived = {item_id: left for item_id, left in outstanding.items() if left > 0}
        else:
            arrived = {}
            for item_id, quantity in quantities.items():
                item = get_item(company_id, item_id)
                amount = to_item_unit(quantity, item.unit)
                left = outstanding.get(item_id, ZERO)
                if amount <= 0:
                    raise ValidationFailedError("A delivered quantity must be more than zero.")
                if amount > left:
                    raise AppError(
                        f"Only {plain(left)} {item.unit} of {item.name} is still to come.",
                        code="more_than_ordered",
                        status=409,
                    )
                arrived[item_id] = amount
        if not arrived:
            raise AppError("Everything on this order has arrived.", code="received", status=409)
        move_stock(
            company_id,
            arrived,
            reason="purchase",
            on=on,
            actor=actor,
            source=_source(order),
            extra=extra,
        )
        complete = all(left == arrived.get(item_id, ZERO) for item_id, left in outstanding.items())
        order.status = "received" if complete else "part_received"
        details = {"status": order.status, "quantities": quantities_text(arrived)}
        _history(order, "inv.purchase_order_received", on, actor, details)
    return order


def pay_purchase_order(
    company_id: uuid.UUID,
    order_id: uuid.UUID,
    *,
    on: date,
    actor: Actor,
    amount_minor: int | None = None,
    reference: str | None = None,
) -> LedgerEntry:
    """Pay all that is still owed on an order, or part of it."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _refuse_cancelled(order)
        promise = ledger.find_promise(company_id, "commitment", _source(order))
        if amount_minor is None:
            amount_minor = ledger.open_minor(company_id, promise.id)
            if amount_minor == 0:
                raise AppError("This order is already paid.", code="already_paid", status=409)
        supplier = get_contact(company_id, order.supplier_id)
        return ledger.pay_commitment(
            company_id,
            promise.id,
            amount_minor,
            on=on,
            description=f"Payment to {supplier.name}",
            actor=actor,
            reference=reference,
        )


def cancel_purchase_order(
    company_id: uuid.UUID, order_id: uuid.UUID, *, on: date, actor: Actor
) -> PurchaseOrder:
    """Cancel an order of which nothing has arrived and nothing is paid."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _refuse_cancelled(order)
        if order.status != "ordered":
            raise AppError(
                "Goods from this order have arrived, so it cannot be cancelled.",
                code="already_received",
                status=409,
            )
        promise = ledger.find_promise(company_id, "commitment", _source(order))
        ledger.cancel_promise(company_id, promise.id, actor=actor)
        order.status = "cancelled"
        _history(order, "inv.purchase_order_cancelled", on, actor, {})
    return order


def undo_purchase_order(
    company_id: uuid.UUID, order_id: uuid.UUID, *, on: date, actor: Actor
) -> PurchaseOrder:
    """Take back an order that was written down by mistake, with what arrived and what was
    paid. Nothing is deleted. Refused when the goods that arrived are already used."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _refuse_cancelled(order)
        promise = ledger.find_promise(company_id, "commitment", _source(order))
        # The goods first: if they are used up, nothing else is touched
        undo_movements(company_id, _source(order), actor=actor)
        for payment in ledger.payments_of(company_id, promise.id):
            ledger.undo_entry(company_id, payment.id, actor=actor)
        ledger.cancel_promise(company_id, promise.id, actor=actor)
        order.status = "cancelled"
        _history(order, "inv.purchase_order_undone", on, actor, {})
    return order


def purchase_order_lines(
    company_id: uuid.UUID, order_ids: list[uuid.UUID]
) -> list[PurchaseOrderLine]:
    query = scoped(PurchaseOrderLine, company_id).where(PurchaseOrderLine.order_id.in_(order_ids))
    return list(db.session.scalars(query))


def outstanding_quantities(company_id: uuid.UUID, order_id: uuid.UUID) -> dict[uuid.UUID, Decimal]:
    """Ordered minus arrived, per item."""
    arrived = moved_by_source(company_id, PURCHASE_ORDER, [order_id]).get(order_id, {})
    return {
        line.item_id: line.quantity - arrived.get(line.item_id, ZERO)
        for line in purchase_order_lines(company_id, [order_id])
    }


def list_purchase_orders(
    company_id: uuid.UUID,
    *,
    status: str | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    query = scoped(PurchaseOrder, company_id)
    if status:
        query = query.where(PurchaseOrder.status == status)
    columns = [PurchaseOrder.ordered_on, PurchaseOrder.seq]
    return paginate(query, columns, cursor=cursor, limit=limit, newest_first=True)


def _source(order: PurchaseOrder) -> Source:
    return Source(PURCHASE_ORDER, order.id)


def _lock_order(company_id: uuid.UUID, order_id: uuid.UUID) -> PurchaseOrder:
    order = db.session.scalar(
        scoped(PurchaseOrder, company_id)
        .where(PurchaseOrder.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFoundError("We could not find that order.", code="order_not_found")
    return order


def _refuse_cancelled(order: PurchaseOrder) -> None:
    if order.status == "cancelled":
        raise AppError("This order was cancelled.", code="order_cancelled", status=409)


def _history(
    order: PurchaseOrder, action: str, on: date, actor: Actor, details: dict[str, Any]
) -> None:
    company = get_company(order.company_id)
    record(
        company.id,
        action,
        PURCHASE_ORDER,
        order.id,
        actor,
        {"date": on, **details},
        occurred_at=moment_on(company, on),
    )
