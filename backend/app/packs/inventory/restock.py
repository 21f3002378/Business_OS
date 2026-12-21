"""What to buy, from whom, at what price and arriving when (decision D38). Only arithmetic.

Also the one action that buys it. It holds exact quantities and prices, and is checked
against today's records before anything is ordered.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.errors import AppError
from app.core.fact_check import spoken_date
from app.core.history import Actor
from app.core.money import format_money
from app.core.quantities import line_total_minor, plain
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.tools.registry import Action, Impact, ItemQuantity
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.packs.inventory.insights import usage_per_day
from app.packs.inventory.items import current_price, get_item
from app.packs.inventory.models import SupplierPrice
from app.packs.inventory.orders import Line
from app.packs.inventory.position import ItemPosition, stock_position
from app.packs.inventory.purchasing import place_purchase_order
from app.services.company.companies import get_company, today_in
from app.services.records.contacts import get_contact_for_order

ORDER_SUPPLIES = "inv_order_supplies"
# An older change of price is no news any more
PRICE_NEWS_DAYS = 90

Choice = Literal["only", "cheapest", "cheapest_in_time", "fastest"]


@dataclass(frozen=True)
class Offer:
    """What one supplier would take for the quantity that is needed."""

    supplier_id: uuid.UUID
    quantity: Decimal
    price_minor: int
    total_minor: int
    lead_days: int
    # Days between running out and the delivery
    late_days: int


@dataclass(frozen=True)
class PriceChange:
    before_minor: int
    percent: int
    changed_on: date


@dataclass(frozen=True)
class Buy:
    item: ItemPosition
    offer: Offer
    chosen: Choice
    others: tuple[Offer, ...]
    price_change: PriceChange | None
    arrives_on: date


@dataclass(frozen=True)
class SupplierOrder:
    supplier_id: uuid.UUID
    supplier_name: str
    buys: tuple[Buy, ...]

    @property
    def total_minor(self) -> int:
        return sum(buy.offer.total_minor for buy in self.buys)

    @property
    def arrives_on(self) -> date:
        """When the last of it is there."""
        return max(buy.arrives_on for buy in self.buys)


@dataclass(frozen=True)
class Skipped:
    """An item that is low and is not bought now."""

    item: ItemPosition
    reason: str


@dataclass(frozen=True)
class RestockPlan:
    day: date
    currency: str
    # None when the owner said how much to buy
    cover_days: int | None
    # The largest first
    orders: tuple[SupplierOrder, ...]
    skipped: tuple[Skipped, ...]
    supplier_names: dict[uuid.UUID, str]

    @property
    def total_minor(self) -> int:
        return sum(order.total_minor for order in self.orders)

    @property
    def buys(self) -> list[Buy]:
        return [buy for order in self.orders for buy in order.buys]

    def money(self, amount_minor: int) -> str:
        return format_money(amount_minor, self.currency)


def restock_plan(
    company: Company, *, cover_days: int, wanted: dict[uuid.UUID, Decimal] | None = None
) -> RestockPlan:
    """Enough of everything that is low to last ``cover_days`` from today.

    ``wanted`` are exact quantities the owner asked for instead, 0 for an item to leave out.
    """
    position = stock_position(company)
    usage = usage_per_day(company.id, on=position.day)
    suppliers = {
        supplier.id: supplier.name
        for supplier in db.session.scalars(
            scoped(Contact, company.id).where(
                Contact.kind == "supplier", Contact.status == "active"
            )
        )
    }
    buys: list[Buy] = []
    skipped: list[Skipped] = []
    for item in position.low:
        exactly = None
        if wanted is not None:
            if item.item_id not in wanted:
                reason = "It was not part of the request that you changed."
                skipped.append(Skipped(item, reason))
                continue
            exactly = wanted[item.item_id]
            if exactly == 0:
                continue
        per_day = usage.get(item.item_id)
        if per_day is None:
            reason = "It was not used in the last four weeks, so nobody can tell how much to buy."
            skipped.append(Skipped(item, reason))
            continue
        coming = item.on_order.quantity if item.on_order else 0
        needed = per_day * cover_days - item.on_hand - coming
        if needed <= 0:
            skipped.append(Skipped(item, _already_coming(item)))
            continue
        offers = _offers(company.id, item, needed, suppliers, position.day, exactly=exactly)
        if not offers:
            reason = (
                f"No active supplier sells only {plain(exactly)} {item.unit} of it."
                if exactly
                else "No active supplier has a price for it."
            )
            skipped.append(Skipped(item, reason))
            continue
        offer, chosen = _choose(offers, suppliers)
        buys.append(
            Buy(
                item=item,
                offer=offer,
                chosen=chosen,
                others=tuple(other for other in offers if other is not offer),
                price_change=_price_change(company.id, offer, item.item_id, position.day),
                arrives_on=position.day + timedelta(days=offer.lead_days),
            )
        )
    orders = [
        SupplierOrder(
            supplier_id, name, tuple(buy for buy in buys if buy.offer.supplier_id == supplier_id)
        )
        for supplier_id, name in suppliers.items()
        if any(buy.offer.supplier_id == supplier_id for buy in buys)
    ]
    orders.sort(key=lambda order: (-order.total_minor, order.supplier_name))
    return RestockPlan(
        position.day,
        company.currency,
        cover_days if wanted is None else None,
        tuple(orders),
        tuple(skipped),
        suppliers,
    )


def _already_coming(item: ItemPosition) -> str:
    if item.on_order is None:
        return "What is left is enough."
    quantity = f"{plain(item.on_order.quantity)} {item.unit}"
    when = item.on_order.expected_on
    expected = f", expected on {spoken_date(when)}" if when else ""
    return f"Enough is already on order: {quantity}{expected}."


def _offers(
    company_id: uuid.UUID,
    item: ItemPosition,
    needed: Decimal,
    suppliers: Iterable[uuid.UUID],
    day: date,
    *,
    exactly: Decimal | None,
) -> list[Offer]:
    found = []
    for supplier_id in suppliers:
        price = current_price(company_id, supplier_id, item.item_id, on=day)
        if price is None:
            continue
        least = price.min_quantity or 0
        if exactly and least > exactly:
            continue
        # Whole units, because nobody orders 12.37 kg
        quantity = exactly or max(needed, least).to_integral_value(rounding=ROUND_CEILING)
        found.append(
            Offer(
                supplier_id=supplier_id,
                quantity=quantity,
                price_minor=price.price_minor,
                total_minor=line_total_minor(quantity, price.price_minor),
                lead_days=price.lead_days,
                late_days=max(price.lead_days - (item.days_left or 0), 0),
            )
        )
    return found


def _choose(offers: list[Offer], names: dict[uuid.UUID, str]) -> tuple[Offer, Choice]:
    """The cheapest that delivers before the stock runs out; if nobody can, the fastest."""

    def cheapest(offer: Offer) -> tuple:
        return offer.total_minor, offer.lead_days, names[offer.supplier_id]

    def fastest(offer: Offer) -> tuple:
        return offer.lead_days, offer.total_minor, names[offer.supplier_id]

    if len(offers) == 1:
        return offers[0], "only"
    in_time = [offer for offer in offers if offer.late_days == 0]
    if not in_time:
        return min(offers, key=fastest), "fastest"
    best = min(in_time, key=cheapest)
    return best, "cheapest" if best is min(offers, key=cheapest) else "cheapest_in_time"


def _price_change(
    company_id: uuid.UUID, offer: Offer, item_id: uuid.UUID, day: date
) -> PriceChange | None:
    """What this supplier asked before the price of today, if that changed lately."""
    prices = list(
        db.session.scalars(
            scoped(SupplierPrice, company_id)
            .where(
                SupplierPrice.supplier_id == offer.supplier_id,
                SupplierPrice.item_id == item_id,
                SupplierPrice.valid_from <= day,
            )
            .order_by(SupplierPrice.valid_from.desc(), SupplierPrice.seq.desc())
        )
    )
    since = prices[0].valid_from
    for price in prices:
        if price.price_minor == offer.price_minor:
            since = price.valid_from
            continue
        change = Decimal(offer.price_minor - price.price_minor) / price.price_minor * 100
        percent = int(change.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        if percent == 0 or (day - since).days > PRICE_NEWS_DAYS:
            return None
        return PriceChange(price.price_minor, percent, since)
    return None


# --- The action ---------------------------------------------------------------------------


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BuyIn(_Strict):
    item_id: uuid.UUID
    quantity: Decimal = Field(gt=0)
    price_minor: int = Field(gt=0)


class SupplierOrderIn(_Strict):
    supplier_id: uuid.UUID
    lines: list[BuyIn] = Field(min_length=1)


class OrderSuppliesIn(_Strict):
    """Everything that is bought, exactly. Nothing is looked up later."""

    orders: list[SupplierOrderIn] = Field(min_length=1)

    @model_validator(mode="after")
    def once_each(self) -> OrderSuppliesIn:
        suppliers = [order.supplier_id for order in self.orders]
        if len(set(suppliers)) < len(suppliers):
            raise ValueError("a supplier is named twice")
        return self


def what_it_costs(company_id: uuid.UUID, wanted: OrderSuppliesIn) -> Impact:
    """The amount and quantities, when supplier, items and prices are still as written."""
    company = get_company(company_id)
    today = today_in(company)
    amount = 0
    quantities: dict[uuid.UUID, ItemQuantity] = {}
    for order in wanted.orders:
        supplier = get_contact_for_order(company_id, order.supplier_id, ("supplier",))
        for line in order.lines:
            item = get_item(company_id, line.item_id)
            if item.status != "active":
                raise AppError(f"{item.name} is not used any more.", code="changed", status=409)
            price = current_price(company_id, supplier.id, item.id, on=today)
            if price is None or price.price_minor != line.price_minor:
                now = format_money(price.price_minor, company.currency) if price else "unknown"
                before = format_money(line.price_minor, company.currency)
                raise AppError(
                    f"{supplier.name} changed the price of {item.name}: it was {before} and "
                    f"is {now} now.",
                    code="price_changed",
                    status=409,
                )
            amount += line_total_minor(line.quantity, line.price_minor)
            so_far = quantities.get(
                item.id, ItemQuantity(str(item.id), item.name, Decimal(0), item.unit)
            )
            quantities[item.id] = replace(so_far, quantity=so_far.quantity + line.quantity)
    return Impact(amount, tuple(quantities.values()))


def order_supplies(company_id: uuid.UUID, wanted: OrderSuppliesIn, actor: Actor) -> dict[str, Any]:
    """Write one purchase order per supplier, or none when one of them fails."""
    company = get_company(company_id)
    today = today_in(company)
    with transaction():
        placed = [
            place_purchase_order(
                company_id,
                supplier_id=order.supplier_id,
                lines=[
                    Line(line.item_id, line.quantity, price_minor=line.price_minor)
                    for line in order.lines
                ],
                on=today,
                actor=actor,
            )
            for order in wanted.orders
        ]
        total = sum(order.total_minor for order in placed)
    items = len({line.item_id for order in wanted.orders for line in order.lines})
    return {
        "headline": (
            f"Ordered {_count(items, 'item')} from {_count(len(placed), 'supplier')} "
            f"for {format_money(total, company.currency)}."
        ),
        "order_ids": [str(order.id) for order in placed],
        "total_minor": total,
    }


def _count(number: int, what: str) -> str:
    return f"{number} {what}" if number == 1 else f"{number} {what}s"


ORDER_SUPPLIES_ACTION = Action(
    name=ORDER_SUPPLIES,
    label="Order supplies",
    allows="Order supplies, after you say yes",
    arguments=OrderSuppliesIn,
    impact=what_it_costs,
    carry_out=order_supplies,
    pack="inventory",
    costs_money=True,
)
