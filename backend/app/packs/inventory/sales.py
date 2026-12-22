"""Sales orders: confirm, take an advance, deliver, collect the money, cancel.

Until delivery nothing is owed, and money already received is held for the customer.
Delivery moves the stock out, records what is owed, and turns the advance into the
owner's money, all in one transaction.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.pagination import Page, paginate
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.ledger import LedgerEntry
from app.packs.inventory.items import record
from app.packs.inventory.models import SalesOrder, SalesOrderLine
from app.packs.inventory.orders import Line, check_lines
from app.packs.inventory.stock import move_stock, undo_movements
from app.services.company.companies import get_company, moment_on, origin_for
from app.services.records import ledger
from app.services.records.contacts import get_contact, get_contact_for_order
from app.services.records.ledger import Source

SALES_ORDER = "inv_sales_order"
PAYOUT = "inv_payout"


def create_sales_order(
    company_id: uuid.UUID,
    *,
    customer_id: uuid.UUID,
    lines: list[Line],
    channel: str,
    on: date,
    actor: Actor,
    payer_id: uuid.UUID | None = None,
) -> SalesOrder:
    """A customer orders at list prices, or at the prices given. No stock moves yet."""
    channel = channel.strip()
    if not channel or len(channel) > 64:
        raise ValidationFailedError("Say where the order came from, in at most 64 characters.")
    with transaction():
        company = get_company(company_id)
        customer = get_contact_for_order(company_id, customer_id, ("customer", "client"))
        payer = customer
        if payer_id is not None and payer_id != customer.id:
            payer = get_contact_for_order(company_id, payer_id, ("customer", "client", "partner"))
        checked = check_lines(company_id, lines, lambda item: item.sale_price_minor)
        for line in checked:
            if line.item.kind != "product":
                raise ValidationFailedError(f"{line.item.name} is a material, not for sale.")
        origin = origin_for(company, actor)
        order = SalesOrder(
            id=uuid.uuid4(),
            company_id=company.id,
            customer_id=customer.id,
            payer_id=payer.id,
            channel=channel,
            status="confirmed",
            ordered_on=on,
            total_minor=sum(line.total_minor for line in checked),
            data_origin=origin,
        )
        db.session.add(order)
        db.session.flush()
        db.session.add_all(
            SalesOrderLine(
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
        db.session.flush()
        details = {
            "customer_id": customer.id,
            "channel": channel,
            "total_minor": order.total_minor,
        }
        _history(order, "inv.sales_order_created", on, actor, details)
    return order


def take_advance(
    company_id: uuid.UUID,
    order_id: uuid.UUID,
    amount_minor: int,
    *,
    on: date,
    actor: Actor,
    reference: str | None = None,
) -> LedgerEntry:
    """Money before delivery: in the bank, but held for the customer."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _require(order, "confirmed")
        payer = get_contact(company_id, order.payer_id)
        entry = ledger.record_advance(
            company_id,
            amount_minor,
            contact_id=payer.id,
            on=on,
            description=f"Advance from {payer.name}",
            actor=actor,
            source=_source(order),
            reference=reference,
        )
        if ledger.held_for(company_id, source=_source(order)) > order.total_minor:
            raise AppError(
                "That is more than the order is worth.", code="more_than_owed", status=409
            )
    return entry


def deliver_sales_order(
    company_id: uuid.UUID, order_id: uuid.UUID, *, on: date, actor: Actor
) -> SalesOrder:
    with transaction():
        order = _lock_order(company_id, order_id)
        _require(order, "confirmed")
        customer = get_contact(company_id, order.customer_id)
        move_stock(
            company_id,
            {line.item_id: -line.quantity for line in sales_order_lines(company_id, [order.id])},
            reason="sale",
            on=on,
            actor=actor,
            source=_source(order),
        )
        owed = ledger.record_receivable(
            company_id,
            order.total_minor,
            contact_id=order.payer_id,
            category="sales",
            on=on,
            description=f"Sale to {customer.name}",
            actor=actor,
            source=_source(order),
        )
        held = ledger.held_for(company_id, contact_id=order.payer_id, source=_source(order))
        if held:
            ledger.earn_advance(
                company_id,
                held,
                contact_id=order.payer_id,
                on=on,
                description=f"Advance earned: order delivered to {customer.name}",
                actor=actor,
                source=_source(order),
                receivable_id=owed.id,
            )
        order.status = "delivered"
        details = {"total_minor": order.total_minor, "advance_minor": held}
        _history(order, "inv.sales_order_delivered", on, actor, details)
    return order


def receive_order_payment(
    company_id: uuid.UUID,
    order_id: uuid.UUID,
    *,
    on: date,
    actor: Actor,
    amount_minor: int | None = None,
    reference: str | None = None,
) -> LedgerEntry:
    """Money after delivery: all that is still owed on the order, or part of it."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _require(order, "delivered")
        owed = ledger.find_promise(company_id, "receivable", _source(order))
        if amount_minor is None:
            amount_minor = ledger.open_minor(company_id, owed.id)
            if amount_minor == 0:
                raise AppError("This order is already paid.", code="already_paid", status=409)
        payer = get_contact(company_id, order.payer_id)
        return ledger.receive_payment(
            company_id,
            owed.id,
            amount_minor,
            on=on,
            description=f"Payment from {payer.name}",
            actor=actor,
            reference=reference,
        )


def record_payout(
    company_id: uuid.UUID,
    order_ids: list[uuid.UUID],
    *,
    fee_minor: int,
    on: date,
    actor: Actor,
    reference: str | None = None,
) -> uuid.UUID:
    """A marketplace pays for several orders at once and keeps a fee.

    Each order is recorded as paid in full and the fee as one expense, so the payout can
    be checked against the orders. Returns the id the fee entry carries as its source.
    """
    if not order_ids:
        raise ValidationFailedError("A payout covers at least one order.")
    if isinstance(fee_minor, bool) or not isinstance(fee_minor, int) or fee_minor < 0:
        raise ValidationFailedError("A fee must be a whole number of paise, zero or more.")
    payout = Source(PAYOUT, uuid.uuid4())
    with transaction():
        # A fixed order, so two payouts at once cannot block each other
        payments = [
            receive_order_payment(company_id, order_id, on=on, actor=actor, reference=reference)
            for order_id in sorted(set(order_ids))
        ]
        paid = sum(payment.amount_minor for payment in payments)
        payers = {payment.contact_id for payment in payments}
        if len(payers) != 1:
            raise ValidationFailedError("A payout comes from one payer.")
        if fee_minor > paid:
            raise ValidationFailedError("The fee cannot be more than the payout.")
        payer = get_contact(company_id, payers.pop())
        if fee_minor:
            ledger.record_expense(
                company_id,
                fee_minor,
                category="platform_fees",
                contact_id=payer.id,
                on=on,
                description=f"Fees kept by {payer.name}",
                actor=actor,
                source=payout,
                reference=reference,
            )
        record(
            company_id,
            "inv.payout_received",
            PAYOUT,
            payout.id,
            actor,
            {
                "date": on,
                "payer_id": payer.id,
                "orders": len(payments),
                "paid_minor": paid,
                "fee_minor": fee_minor,
            },
            occurred_at=moment_on(get_company(company_id), on),
        )
    return payout.id


def cancel_sales_order(
    company_id: uuid.UUID, order_id: uuid.UUID, *, on: date, actor: Actor
) -> SalesOrder:
    """Cancel before delivery. An advance is given back in full."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _require(order, "confirmed")
        held = ledger.held_for(company_id, contact_id=order.payer_id, source=_source(order))
        if held:
            payer = get_contact(company_id, order.payer_id)
            ledger.refund_advance(
                company_id,
                held,
                contact_id=payer.id,
                on=on,
                description=f"Advance returned to {payer.name}",
                actor=actor,
                source=_source(order),
            )
        order.status = "cancelled"
        _history(order, "inv.sales_order_cancelled", on, actor, {"refunded_minor": held})
    return order


def undo_sales_order(
    company_id: uuid.UUID, order_id: uuid.UUID, *, on: date, actor: Actor
) -> SalesOrder:
    """Take back a delivered sale that was written down by mistake: the goods come back, what
    was paid and what was owed are cancelled. Nothing is deleted."""
    with transaction():
        order = _lock_order(company_id, order_id)
        _require(order, "delivered")
        owed = ledger.find_promise(company_id, "receivable", _source(order))
        undo_movements(company_id, _source(order), actor=actor)
        for payment in ledger.payments_of(company_id, owed.id):
            ledger.undo_entry(company_id, payment.id, actor=actor)
        ledger.cancel_promise(company_id, owed.id, actor=actor)
        order.status = "cancelled"
        _history(order, "inv.sales_order_undone", on, actor, {})
    return order


def sales_order_lines(company_id: uuid.UUID, order_ids: list[uuid.UUID]) -> list[SalesOrderLine]:
    query = scoped(SalesOrderLine, company_id).where(SalesOrderLine.order_id.in_(order_ids))
    return list(db.session.scalars(query))


def list_sales_orders(
    company_id: uuid.UUID,
    *,
    status: str | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    query = scoped(SalesOrder, company_id)
    if status:
        query = query.where(SalesOrder.status == status)
    columns = [SalesOrder.ordered_on, SalesOrder.seq]
    return paginate(query, columns, cursor=cursor, limit=limit, newest_first=True)


def _source(order: SalesOrder) -> Source:
    return Source(SALES_ORDER, order.id)


def _lock_order(company_id: uuid.UUID, order_id: uuid.UUID) -> SalesOrder:
    order = db.session.scalar(
        scoped(SalesOrder, company_id)
        .where(SalesOrder.id == order_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if order is None:
        raise NotFoundError("We could not find that order.", code="order_not_found")
    return order


def _require(order: SalesOrder, status: str) -> None:
    if order.status != status:
        raise AppError(
            f"This order is {order.status}, not {status}.", code="wrong_order_status", status=409
        )


def _history(
    order: SalesOrder, action: str, on: date, actor: Actor, details: dict[str, Any]
) -> None:
    company = get_company(order.company_id)
    record(
        company.id,
        action,
        SALES_ORDER,
        order.id,
        actor,
        {"date": on, **details},
        occurred_at=moment_on(company, on),
    )
