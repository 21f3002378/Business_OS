"""What the inventory pack lets a question ask about: sales and stock (sprint 44).

Plain reads of this company's rows. Nothing is written here.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pandas as pd
from sqlalchemy import select

from app.core.scope import scoped
from app.engine.tools.analysis.datasets import MOST_ROWS, Dataset
from app.extensions import db
from app.packs.inventory.models import Item, SalesOrder, SalesOrderLine, StockMovement
from app.services.records.contacts import contact_names

PACK = "inventory"
# What the owner reads for why stock moved
REASONS = {
    "sale": "Sold",
    "purchase": "Bought",
    "production": "Made",
    "adjustment": "Counted again",
}


def _number(value: Decimal) -> float:
    return float(value)


def read_sales(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """One row a line of a sales order that was not cancelled."""
    query = (
        select(SalesOrder, SalesOrderLine, Item.name)
        .join(SalesOrderLine, SalesOrderLine.order_id == SalesOrder.id)
        .join(Item, Item.id == SalesOrderLine.item_id)
        .where(SalesOrder.company_id == company_id, SalesOrder.status != "cancelled")
    )
    if first:
        query = query.where(SalesOrder.ordered_on >= first)
    if last:
        query = query.where(SalesOrder.ordered_on <= last)
    rows = db.session.execute(
        query.order_by(SalesOrder.ordered_on, SalesOrder.seq).limit(MOST_ROWS + 1)
    ).all()
    names = contact_names(company_id, {order.customer_id for order, _, _ in rows})
    return pd.DataFrame(
        {
            "day": [order.ordered_on for order, _, _ in rows],
            "customer": [names.get(order.customer_id) for order, _, _ in rows],
            "channel": [order.channel for order, _, _ in rows],
            "product": [name for _, _, name in rows],
            "quantity": [_number(line.quantity) for _, line, _ in rows],
            # The exact sum of the line when it has one, else quantity times price
            "amount": [
                line.total_minor
                if line.total_minor is not None
                else int((line.quantity * line.price_minor).to_integral_value())
                for _, line, _ in rows
            ],
        }
    )


def read_stock(company_id: uuid.UUID, first: date | None, last: date | None) -> pd.DataFrame:
    """One row a move of stock. A move that was taken back and its undo both stay: they add up
    to zero, as the stock does."""
    query = scoped(StockMovement, company_id)
    if first:
        query = query.where(StockMovement.moved_on >= first)
    if last:
        query = query.where(StockMovement.moved_on <= last)
    moves = db.session.scalars(
        query.order_by(StockMovement.moved_on, StockMovement.seq).limit(MOST_ROWS + 1)
    ).all()
    items = {each.id: each.name for each in db.session.scalars(scoped(Item, company_id))}
    return pd.DataFrame(
        {
            "day": [each.moved_on for each in moves],
            "item": [items.get(each.item_id) for each in moves],
            "reason": [REASONS.get(each.reason, each.reason) for each in moves],
            "quantity": [_number(each.quantity) for each in moves],
        }
    )


DATASETS = (Dataset("sales", PACK, read_sales), Dataset("stock", PACK, read_stock))
