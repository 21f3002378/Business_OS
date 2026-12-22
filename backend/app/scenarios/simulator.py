"""Scenario Kit stage 3: run a made-up business day by day (design-v3 section 12).

Every change goes through the same services the app uses, so each record gets its audit
row and event. Decisions (what to buy, what to make) use the simulator's own ``Book``
and never a total from the database. The same spec, seed and dates give the same result.
"""

from __future__ import annotations

import math
import random
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.core.history import Actor
from app.packs.inventory import items, purchasing, sales, stock
from app.packs.inventory.orders import Line
from app.scenarios.archetype import Archetype
from app.scenarios.book import Book, rounded
from app.scenarios.spec import (
    AdvanceOrder,
    Customer,
    HalfPayment,
    Marketplace,
    MissedRestock,
    PayoutHeld,
    PriceJump,
    ScenarioSpec,
    Supplier,
    SupplierPaused,
    recipe_quantity,
)
from app.services.records import ledger
from app.services.records.contacts import create_contact, set_contact_status

MONDAY = 0
USAGE_DAYS = 28
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


@dataclass
class OpenSale:
    """A sales order the simulator still has something to do with."""

    id: uuid.UUID
    customer: Customer
    wanted: dict[str, int]
    total: int
    placed_on: date
    advance: int = 0
    # Made-to-order work is not delivered before this day
    ready_on: date | None = None
    delivered_on: date | None = None
    # A customer who keeps the rest back, and the order that follows
    never_pays_rest: bool = False
    on_hold: bool = False


@dataclass
class OpenPurchase:
    id: uuid.UUID
    supplier: Supplier
    quantities: dict[str, Decimal]
    total: int
    due_on: date
    received_on: date | None = None


@dataclass
class Summary:
    orders: int = 0
    cancelled: int = 0
    delivered: int = 0
    purchases: int = 0
    pieces_made: int = 0
    orders_by_month: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    # What each incident left behind, so tests and demos can find it
    incidents: dict[str, dict] = field(default_factory=dict)


class Simulator:
    def __init__(
        self,
        company_id: uuid.UUID,
        spec: ScenarioSpec,
        archetype: Archetype,
        *,
        start: date,
        end: date,
        seed: int,
        actor: Actor,
    ) -> None:
        self.company_id = company_id
        self.spec = spec
        self.archetype = archetype
        self.start = start
        self.end = end
        self.actor = actor
        self.random = random.Random(seed)
        self.book = Book()
        self.summary = Summary()

        self.materials = {material.key: material for material in spec.materials}
        self.products = {product.key: product for product in spec.products}
        self.customers = {customer.key: customer for customer in spec.customers}
        self.suppliers = {supplier.key: supplier for supplier in spec.suppliers}
        self.recipes = {
            product.key: {
                part.material: recipe_quantity(part, self.materials[part.material])
                for part in product.recipe
            }
            for product in spec.products
        }
        self.prices = {
            (supplier.key, offer.material): offer.price_minor
            for supplier in spec.suppliers
            for offer in supplier.offers
        }
        self.contact_ids: dict[str, uuid.UUID] = {}
        self.item_ids: dict[str, uuid.UUID] = {}

        self.sales: list[OpenSale] = []
        self.purchases: list[OpenPurchase] = []
        self.used: dict[str, deque[tuple[date, Decimal]]] = defaultdict(deque)
        self.paused: set[str] = set()
        self.forgotten: set[str] = set()
        self.held_payouts: dict[str, tuple[int, date]] = {}
        self.planned: dict[date, list] = defaultdict(list)

    # --- The run ---------------------------------------------------------------------------

    def run(self) -> None:
        self._open_the_business()
        for incident in self.spec.incidents:
            day = self.end - timedelta(days=incident.days_before_end)
            # Not on the first day: an incident needs a running business
            if day > self.start:
                self.planned[day].append(incident)
        for offset in range((self.end - self.start).days + 1):
            self._live_through(self.start + timedelta(days=offset))

    def _live_through(self, day: date) -> None:
        self._receive_goods(day)
        for planned in self.planned.pop(day, []):
            if callable(planned):
                planned(day)
            else:
                self._start_incident(planned, day)
        self._take_orders(day)
        self._cancel_late_orders(day)
        self._make_products(day)
        self._deliver(day)
        self._collect_money(day)
        self._pay_suppliers(day)
        self._pay_monthly_costs(day)
        if day.weekday() == MONDAY:
            self._restock(day)

    def _open_the_business(self) -> None:
        day, who = self.start, {"actor": self.actor}
        for customer in self.spec.customers:
            extra = {"is_regular": customer.is_regular}
            extra["credit_limit_minor"] = customer.credit_limit_minor
            extra["pay_within_days"] = customer.pay_later_days
            self.contact_ids[customer.key] = create_contact(
                self.company_id,
                kind="customer",
                name=customer.name,
                email=customer.email,
                extra=extra,
                **who,
            ).id
        for market in self.spec.marketplaces:
            self.contact_ids[market.key] = create_contact(
                self.company_id, kind="partner", name=market.name, email=market.email, **who
            ).id
        for supplier in self.spec.suppliers:
            self.contact_ids[supplier.key] = create_contact(
                self.company_id,
                kind="supplier",
                name=supplier.name,
                email=supplier.email,
                extra={"is_backup_supplier": supplier.is_backup},
                **who,
            ).id
        for material in self.spec.materials:
            self.item_ids[material.key] = items.create_item(
                self.company_id,
                kind="material",
                name=material.name,
                unit=material.unit,
                reorder_days=material.reorder_days,
                **who,
            ).id
        for product in self.spec.products:
            self.item_ids[product.key] = items.create_item(
                self.company_id,
                kind="product",
                name=product.name,
                unit="pcs",
                sale_price_minor=product.sale_price_minor,
                **who,
            ).id
            ingredients = [
                items.Ingredient(self.item_ids[part.material], part.quantity, part.unit)
                for part in product.recipe
            ]
            items.set_recipe(
                self.company_id, self.item_ids[product.key], ingredients, actor=self.actor
            )
        for supplier in self.spec.suppliers:
            for offer in supplier.offers:
                self._record_price(supplier, offer.material, offer.price_minor, day)
        opening = {m.key: Decimal(m.opening_stock) for m in self.spec.materials}
        opening |= {p.key: Decimal(p.opening_stock) for p in self.spec.products}
        for key, quantity in opening.items():
            if quantity:
                stock.adjust_stock(
                    self.company_id,
                    self.item_ids[key],
                    quantity,
                    note="Opening stock",
                    on=day,
                    **who,
                )
            self.book.change_stock(key, quantity)
        ledger.record_income(
            self.company_id,
            self.spec.opening_cash_minor,
            category="owner_funds",
            on=day,
            description="Opening balance from the owner",
            **who,
        )
        self.book.cash += self.spec.opening_cash_minor

    # --- Customers ------------------------------------------------------------------------

    def _take_orders(self, day: date) -> None:
        demand = self.archetype.demand
        expected = (
            self.spec.orders_per_day
            * demand.season[str(day.month)].value
            * demand.weekday[WEEKDAYS[day.weekday()]].value
        )
        for _ in range(self._how_many(expected)):
            customer = self._pick(self.spec.customers, "frequency")
            pieces = self.random.randint(*customer.pieces)
            wanted: dict[str, int] = defaultdict(int)
            while pieces:
                some = self.random.randint(1, pieces)
                wanted[self._pick(self.spec.products, "popularity").key] += some
                pieces -= some
            advance = {"before": 100, "half_before": 50}.get(customer.pays, 0)
            self._place_order(customer, dict(wanted), day, advance_percent=advance)

    def _how_many(self, expected: float) -> int:
        """A Poisson draw: independent customers arriving at an average rate."""
        limit, product, count = math.exp(-expected), self.random.random(), 0
        while product > limit:
            count += 1
            product *= self.random.random()
        return count

    def _pick(self, choices: list, weight: str):
        weights = [getattr(choice, weight) for choice in choices]
        return self.random.choices(choices, weights=weights)[0]

    def _place_order(
        self,
        customer: Customer,
        wanted: dict[str, int],
        day: date,
        *,
        advance_percent: int,
        ready_on: date | None = None,
    ) -> OpenSale:
        market = customer.channel if customer.pays == "marketplace" else None
        order = sales.create_sales_order(
            self.company_id,
            customer_id=self.contact_ids[customer.key],
            payer_id=self.contact_ids[market] if market else None,
            lines=[Line(self.item_ids[key], pieces) for key, pieces in wanted.items()],
            channel=customer.channel,
            on=day,
            actor=self.actor,
        )
        total = sum(self.products[key].sale_price_minor * n for key, n in wanted.items())
        sale = OpenSale(order.id, customer, wanted, total, day, ready_on=ready_on)
        self.sales.append(sale)
        self.summary.orders += 1
        self.summary.orders_by_month[f"{day:%Y-%m}"] += 1
        if advance_percent:
            sale.advance = total * advance_percent // 100
            sales.take_advance(self.company_id, order.id, sale.advance, on=day, actor=self.actor)
            self.book.advance(sale.advance)
        return sale

    def _cancel_late_orders(self, day: date) -> None:
        patience = timedelta(days=int(self.archetype.patience_days.value))
        for sale in self._waiting():
            if sale.ready_on is None and not sale.on_hold and day - sale.placed_on > patience:
                sales.cancel_sales_order(self.company_id, sale.id, on=day, actor=self.actor)
                self.book.refund(sale.advance)
                self.sales.remove(sale)
                self.summary.cancelled += 1

    def _waiting(self) -> list[OpenSale]:
        return [sale for sale in self.sales if sale.delivered_on is None]

    def _deliver(self, day: date) -> None:
        """First come, first served; an order goes out only when all of it is ready."""
        for sale in self._waiting():
            if sale.on_hold or (sale.ready_on and sale.ready_on > day):
                continue
            if any(self.book.stock[key] < pieces for key, pieces in sale.wanted.items()):
                continue
            sales.deliver_sales_order(self.company_id, sale.id, on=day, actor=self.actor)
            for key, pieces in sale.wanted.items():
                self.book.change_stock(key, Decimal(-pieces))
            self.book.deliver(sale.total, sale.advance)
            sale.delivered_on = day
            self.summary.delivered += 1

    def _collect_money(self, day: date) -> None:
        for sale in [s for s in self.sales if s.delivered_on]:
            rest = sale.total - sale.advance
            if rest == 0:
                self.sales.remove(sale)
            elif sale.customer.pays != "marketplace" and not sale.never_pays_rest:
                wait = sale.customer.pay_later_days or 0
                if day >= sale.delivered_on + timedelta(days=wait):
                    sales.receive_order_payment(self.company_id, sale.id, on=day, actor=self.actor)
                    self.book.customer_pays(rest)
                    self.sales.remove(sale)
        for market in self.spec.marketplaces:
            if (day - self.start).days % market.payout_every_days == 0:
                self._pay_out(market, day)

    def _pay_out(self, market: Marketplace, day: date) -> None:
        due = [
            sale
            for sale in self.sales
            if sale.customer.channel == market.key
            and sale.delivered_on
            and sale.delivered_on <= day - timedelta(days=market.payout_after_days)
        ]
        percent_held, until = self.held_payouts.get(market.key, (0, day))
        if day < until:
            allowed = sum(sale.total for sale in due) * (100 - percent_held) // 100
            released, running = [], 0
            for sale in due:
                if running + sale.total <= allowed:
                    released.append(sale)
                    running += sale.total
            due = released
        if not due:
            return
        total = sum(sale.total for sale in due)
        fee = total * market.fee_percent // 100
        sales.record_payout(
            self.company_id,
            [sale.id for sale in due],
            fee_minor=fee,
            on=day,
            actor=self.actor,
            reference=f"PAYOUT-{day:%Y%m%d}",
        )
        self.book.customer_pays(total)
        self.book.spend(fee)
        for sale in due:
            self.sales.remove(sale)

    # --- Making ---------------------------------------------------------------------------

    def _make_products(self, day: date) -> None:
        capacity = self.spec.pieces_made_per_day
        ordered: dict[str, int] = defaultdict(int)
        for sale in self._waiting():
            for key, pieces in sale.wanted.items():
                ordered[key] += pieces
        short = {
            key: ordered[key] + product.keep_ready - int(self.book.stock[key])
            for key, product in self.products.items()
        }
        # The products with the most waiting orders first; ties keep the file's order
        for key in sorted(self.products, key=lambda k: -short[k]):
            product = self.products[key]
            # Half-full shelves wait for a full batch; waiting orders do not
            if short[key] <= product.keep_ready // 2:
                continue
            batches = math.ceil(short[key] / product.batch_size)
            possible = min(
                int(self.book.stock[material] // quantity)
                for material, quantity in self.recipes[key].items()
            )
            pieces = min(batches * product.batch_size, capacity, possible)
            if pieces <= 0:
                continue
            stock.make_product(
                self.company_id, self.item_ids[key], pieces, on=day, actor=self.actor
            )
            for material, quantity in self.recipes[key].items():
                self.book.change_stock(material, -quantity * pieces)
                self.used[material].append((day, quantity * pieces))
            self.book.change_stock(key, Decimal(pieces))
            self.summary.pieces_made += pieces
            capacity -= pieces

    # --- Buying ---------------------------------------------------------------------------

    def _restock(self, day: date) -> None:
        """The Monday stock check (H2): reorder what will not last."""
        baskets: dict[str, dict[str, Decimal]] = defaultdict(dict)
        for key, material in self.materials.items():
            if key in self.forgotten:
                continue
            on_order = sum(
                (p.quantities.get(key, Decimal(0)) for p in self.purchases if not p.received_on),
                Decimal(0),
            )
            covered = self.book.stock[key] + on_order
            per_day = self._used_per_day(key, day)
            if covered > max(Decimal(material.reorder_at), per_day * material.reorder_days):
                continue
            supplier = self._supplier_for(key)
            if supplier is None:
                continue
            offer = next(o for o in supplier.offers if o.material == key)
            step = Decimal(offer.min_quantity)
            wanted = per_day * int(self.archetype.supply.cover_days.value) - covered
            # Suppliers sell in multiples of their smallest quantity
            quantity = max(step, (wanted / step).to_integral_value(rounding="ROUND_CEILING") * step)
            if material.is_packaging:
                cap = Decimal(int(self.archetype.supply.max_packaging_order.value))
                quantity = min(quantity, cap // step * step)
            baskets[supplier.key][key] = quantity
        for supplier_key, quantities in baskets.items():
            self._buy(self.suppliers[supplier_key], quantities, day)

    def _used_per_day(self, key: str, day: date) -> Decimal:
        recent = self.used[key]
        while recent and recent[0][0] <= day - timedelta(days=USAGE_DAYS):
            recent.popleft()
        days = min(USAGE_DAYS, (day - self.start).days + 1)
        return sum((quantity for _, quantity in recent), Decimal(0)) / days

    def _supplier_for(self, material: str) -> Supplier | None:
        """The usual supplier, or an approved backup while the usual one is paused."""
        selling = [
            supplier
            for supplier in self.spec.suppliers
            if supplier.key not in self.paused
            and any(offer.material == material for offer in supplier.offers)
        ]
        return min(selling, key=lambda supplier: supplier.is_backup, default=None)

    def _buy(
        self, supplier: Supplier, quantities: dict[str, Decimal], day: date
    ) -> OpenPurchase | None:
        def cost(key: str) -> int:
            return rounded(quantities[key] * self.prices[supplier.key, key])

        # Never promise more than the owner's own money can pay; drop the dearest first
        quantities = dict(quantities)
        while quantities and sum(map(cost, quantities)) > self.book.free_cash():
            del quantities[max(quantities, key=cost)]
        if not quantities:
            return None
        order = purchasing.place_purchase_order(
            self.company_id,
            supplier_id=self.contact_ids[supplier.key],
            lines=[Line(self.item_ids[key], quantity) for key, quantity in quantities.items()],
            on=day,
            actor=self.actor,
        )
        total = sum(map(cost, quantities))
        due_on = day + timedelta(days=supplier.lead_days)
        purchase = OpenPurchase(order.id, supplier, quantities, total, due_on)
        self.purchases.append(purchase)
        self.book.promise(total)
        self.summary.purchases += 1
        return purchase

    def _receive_goods(self, day: date) -> None:
        for purchase in self.purchases:
            waiting = purchase.received_on is None and purchase.due_on <= day
            if waiting and purchase.supplier.key not in self.paused:
                purchasing.receive_purchase_order(
                    self.company_id, purchase.id, on=day, actor=self.actor
                )
                for key, quantity in purchase.quantities.items():
                    self.book.change_stock(key, quantity)
                purchase.received_on = day

    def _pay_suppliers(self, day: date) -> None:
        for purchase in list(self.purchases):
            if purchase.received_on is None:
                continue
            due = purchase.received_on + timedelta(days=purchase.supplier.pay_after_days)
            # Money held for customers is not used to pay suppliers
            if day >= due and purchase.total <= self.book.cash - self.book.held:
                purchasing.pay_purchase_order(
                    self.company_id, purchase.id, on=day, actor=self.actor
                )
                self.book.pay_supplier(purchase.total)
                self.purchases.remove(purchase)

    def _pay_monthly_costs(self, day: date) -> None:
        for cost in self.spec.monthly_costs:
            if cost.day == day.day:
                ledger.record_expense(
                    self.company_id,
                    cost.amount_minor,
                    category=cost.category,
                    on=day,
                    description=cost.description,
                    actor=self.actor,
                )
                self.book.spend(cost.amount_minor)

    def _record_price(self, supplier: Supplier, material: str, price_minor: int, day: date):
        offer = next(o for o in supplier.offers if o.material == material)
        items.record_supplier_price(
            self.company_id,
            supplier_id=self.contact_ids[supplier.key],
            item_id=self.item_ids[material],
            price_minor=price_minor,
            lead_days=supplier.lead_days,
            min_quantity=offer.min_quantity,
            valid_from=day,
            actor=self.actor,
        )
        self.prices[supplier.key, material] = price_minor

    # --- Incidents ------------------------------------------------------------------------

    def _start_incident(self, incident, day: date) -> None:
        found: dict = {"day": day}
        match incident:
            case PriceJump():
                supplier = self.suppliers[incident.supplier]
                before = self.prices[supplier.key, incident.material]
                after = rounded(Decimal(before * (100 + incident.percent)) / 100)
                self._record_price(supplier, incident.material, after, day)
                found |= {"material": incident.material, "before": before, "after": after}
            case SupplierPaused():
                self._pause_supplier(incident, day, found)
            case PayoutHeld():
                until = day + timedelta(days=incident.for_days)
                self.held_payouts[incident.marketplace] = (incident.percent, until)
                found["until"] = until
            case HalfPayment():
                self._half_payment(incident, day, found)
            case AdvanceOrder():
                sale = self._place_order(
                    self.customers[incident.customer],
                    {incident.product: incident.pieces},
                    day,
                    advance_percent=incident.advance_percent,
                    ready_on=day + timedelta(days=incident.deliver_after_days),
                )
                found |= {"order_id": sale.id, "advance": sale.advance}
            case MissedRestock():
                self.forgotten.add(incident.material)
                found["material"] = incident.material
        self.summary.incidents[incident.kind] = found

    def _pause_supplier(self, incident: SupplierPaused, day: date, found: dict) -> None:
        """The supplier stops while an order is still open with them."""
        supplier = self.suppliers[incident.supplier]
        waiting = [
            purchase
            for purchase in self.purchases
            if purchase.supplier.key == supplier.key and not purchase.received_on
        ]
        offer = supplier.offers[0]
        smallest = {offer.material: Decimal(offer.min_quantity)}
        purchase = waiting[0] if waiting else self._buy(supplier, smallest, day)
        contact_id = self.contact_ids[supplier.key]
        set_contact_status(self.company_id, contact_id, "paused", actor=self.actor)
        self.paused.add(supplier.key)

        def resume(_: date) -> None:
            set_contact_status(self.company_id, contact_id, "active", actor=self.actor)
            self.paused.discard(supplier.key)

        until = day + timedelta(days=incident.for_days)
        self.planned[until].append(resume)
        found |= {"until": until, "order_id": purchase.id if purchase else None}

    def _half_payment(self, incident: HalfPayment, day: date, found: dict) -> None:
        customer, wanted = self.customers[incident.customer], {incident.product: incident.pieces}
        first = self._place_order(customer, wanted, day, advance_percent=50, ready_on=day)
        first.never_pays_rest = True

        def order_again(later: date) -> None:
            # Waits for the owner's decision: the last order is still half unpaid
            second = self._place_order(customer, wanted, later, advance_percent=0)
            second.on_hold = True
            found["second_order_id"] = second.id

        self.planned[day + timedelta(days=incident.again_after_days)].append(order_again)
        found |= {"order_id": first.id, "unpaid": first.total - first.advance}
