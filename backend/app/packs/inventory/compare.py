"""What sells, what stays on the shelf and what a product earns (S10-05)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.core.insights import Insight, InsightResult, Row, too_little
from app.core.money import format_money
from app.core.quantities import line_total_minor, total_of
from app.core.scope import scoped
from app.extensions import db
from app.models.company import Company
from app.packs.inventory.models import (
    Item,
    RecipeLine,
    SalesOrder,
    SalesOrderLine,
    StockMovement,
    SupplierPrice,
)
from app.packs.inventory.stock import ZERO, still_counts, stock_levels

WINDOW = 30
# Fewer sales than this in the window say nothing about what sells
ENOUGH_ORDERS = 5
MOST_ROWS = 5


def _orders(company_id: uuid.UUID, start: date, end: date) -> list:
    """Sales that are not cancelled, from ``start`` to ``end``."""
    return [
        SalesOrder.company_id == company_id,
        SalesOrder.status != "cancelled",
        SalesOrder.ordered_on.between(start, end),
    ]


def _windows(today: date) -> tuple[tuple[date, date], tuple[date, date]]:
    now = (today - timedelta(days=WINDOW - 1), today)
    before = (now[0] - timedelta(days=WINDOW), now[0] - timedelta(days=1))
    return now, before


def _first_sale(company_id: uuid.UUID) -> date | None:
    return db.session.scalar(
        select(func.min(SalesOrder.ordered_on)).where(SalesOrder.company_id == company_id)
    )


def _count(company_id: uuid.UUID, start: date, end: date) -> int:
    return db.session.scalar(select(func.count()).where(*_orders(company_id, start, end)))


def _sold(company_id: uuid.UUID, start: date, end: date) -> dict[uuid.UUID, tuple[int, Decimal]]:
    """Per product: what it brought and how many."""
    lines = db.session.execute(
        select(
            SalesOrderLine.item_id,
            SalesOrderLine.quantity,
            SalesOrderLine.price_minor,
            SalesOrderLine.total_minor,
        )
        .join(SalesOrder, SalesOrder.id == SalesOrderLine.order_id)
        .where(SalesOrderLine.company_id == company_id, *_orders(company_id, start, end))
    )
    found: dict[uuid.UUID, tuple[int, Decimal]] = {}
    for item_id, quantity, price_minor, exact_minor in lines:
        amount, pieces = found.get(item_id, (0, ZERO))
        found[item_id] = (amount + total_of(quantity, price_minor, exact_minor), pieces + quantity)
    return found


def _items(company_id: uuid.UUID, ids=None) -> dict[uuid.UUID, Item]:
    query = scoped(Item, company_id)
    if ids is not None:
        query = query.where(Item.id.in_(ids))
    return {item.id: item for item in db.session.scalars(query)}


def _pieces(quantity: Decimal, unit: str) -> str:
    return f"{quantity.normalize():f} {unit}"


def _too_few_sales(count: int, since: date) -> InsightResult:
    if count == 0:
        return too_little(f"No sales in the last {WINDOW} days yet. Too little to say.", since)
    sales = "1 sale" if count == 1 else f"{count} sales"
    return too_little(f"Only {sales} in {WINDOW} days. Too little to say.", since)


def best_sellers(company: Company, today: date) -> InsightResult:
    (start, end), earlier = _windows(today)
    count = _count(company.id, start, end)
    if count < ENOUGH_ORDERS:
        return _too_few_sales(count, start)
    first = _first_sale(company.id)
    sold = _sold(company.id, start, end)
    # Only compared when the records go back over the whole time before
    old = _sold(company.id, *earlier) if first and first <= earlier[0] else None
    items = _items(company.id, sold)
    best = sorted(sold, key=lambda each: (-sold[each][0], items[each].name))[:MOST_ROWS]
    return InsightResult(
        tuple(
            Row(
                items[each].name,
                sold[each][0],
                None if old is None else old.get(each, (0, ZERO))[0],
                f"{_pieces(sold[each][1], items[each].unit)} sold",
            )
            for each in best
        ),
        since=start,
    )


def sales_by_channel(company: Company, today: date) -> InsightResult:
    (start, end), earlier = _windows(today)
    count = _count(company.id, start, end)
    if count < ENOUGH_ORDERS:
        return _too_few_sales(count, start)

    def by_channel(first: date, last: date) -> dict[str, int]:
        rows = db.session.execute(
            select(SalesOrder.channel, func.sum(SalesOrder.total_minor))
            .where(*_orders(company.id, first, last))
            .group_by(SalesOrder.channel)
        )
        return {channel: int(total) for channel, total in rows}

    now = by_channel(start, end)
    first = _first_sale(company.id)
    old = by_channel(*earlier) if first and first <= earlier[0] else None
    return InsightResult(
        tuple(
            Row(channel, total, None if old is None else old.get(channel, 0))
            for channel, total in sorted(now.items(), key=lambda each: (-each[1], each[0]))
        ),
        since=start,
    )


def slow_goods(company: Company, today: date) -> InsightResult:
    """Products in stock, known for a month, of which none was sold in it."""
    start = today - timedelta(days=WINDOW - 1)
    first_moved = dict(
        db.session.execute(
            select(StockMovement.item_id, func.min(StockMovement.moved_on))
            .where(StockMovement.company_id == company.id)
            .group_by(StockMovement.item_id)
        ).all()
    )
    products = [
        item
        for item in _items(company.id).values()
        if item.kind == "product"
        and item.status == "active"
        and item.id in first_moved
        and first_moved[item.id] <= start
    ]
    if not products:
        return too_little(f"No product has been in stock for {WINDOW} days yet.")
    # Ordered counts as sold, delivered or not; so does a sale written down without an order
    sold = set(_sold(company.id, start, today)) | set(
        db.session.scalars(
            select(StockMovement.item_id).where(
                StockMovement.company_id == company.id,
                StockMovement.reason == "sale",
                *still_counts(),
                StockMovement.moved_on.between(start, today),
            )
        )
    )
    levels = stock_levels(company.id, until=today)
    slow = sorted(
        (item for item in products if item.id not in sold and levels.get(item.id, ZERO) > 0),
        key=lambda item: (-levels[item.id], item.name),
    )[:MOST_ROWS]
    return InsightResult(
        tuple(
            Row(item.name, int(levels[item.id]), note=f"{_pieces(levels[item.id], item.unit)} left")
            for item in slow
        ),
        since=start,
        why_not=None if slow else f"Everything in stock was sold in the last {WINDOW} days.",
    )


def product_earns(company: Company, today: date) -> InsightResult:
    """The list price of one piece less its materials at the newest prices."""
    items = _items(company.id)
    recipes: dict[uuid.UUID, list[RecipeLine]] = {}
    for line in db.session.scalars(scoped(RecipeLine, company.id)):
        recipes.setdefault(line.product_id, []).append(line)
    newest: dict[uuid.UUID, tuple[date, int]] = {}
    for price in db.session.scalars(
        scoped(SupplierPrice, company.id).where(SupplierPrice.valid_from <= today)
    ):
        found = newest.get(price.item_id)
        # The newest day wins; of two on the same day the cheaper one
        if found is None or (price.valid_from, -price.price_minor) > (found[0], -found[1]):
            newest[price.item_id] = (price.valid_from, price.price_minor)

    rows, unpriced = [], set()
    for product_id, lines in recipes.items():
        product = items[product_id]
        if product.status != "active" or product.sale_price_minor is None:
            continue
        missing = {items[line.material_id].name for line in lines if line.material_id not in newest}
        if missing:
            unpriced |= missing
            continue
        cost = sum(line_total_minor(line.quantity, newest[line.material_id][1]) for line in lines)
        price = format_money(product.sale_price_minor, company.currency)
        rows.append(Row(product.name, product.sale_price_minor - cost, note=f"sells for {price}"))
    rows.sort(key=lambda row: (-row.value, row.name))
    why_not = None
    if unpriced:
        why_not = f"No price is written down for {', '.join(sorted(unpriced))}."
    if not rows:
        return too_little(why_not or "No product has a recipe and a price yet.")
    return InsightResult(tuple(rows[:MOST_ROWS]), why_not=why_not)


def running_out(company: Company, today: date) -> InsightResult:
    """Goods that end first, with nothing on the way. The value is the days left (-1: unknown)."""
    from app.packs.inventory.position import stock_position

    low = [item for item in stock_position(company).low if item.on_order is None]
    rows = tuple(
        Row(
            item.name,
            item.days_left if item.days_left is not None else -1,
            note=f"{item.on_hand.normalize():f} {item.unit}",
        )
        for item in low[:MOST_ROWS]
    )
    return InsightResult(rows)


INSIGHTS = (
    Insight("running_out", "Running out", "count", running_out),
    Insight("best_sellers", "Best sellers, last 30 days", "money", best_sellers),
    Insight("slow_goods", "Not selling", "count", slow_goods),
    Insight("product_earns", "What a product earns", "money", product_earns),
    Insight(
        "sales_by_channel", "Where the sales come from, last 30 days", "money", sales_by_channel
    ),
)
