"""Do the records agree with each other? Works for any company, sample or real.

Stock is calculated from movements and cash from entries, so comparing a total with its
own rows could never fail. These checks compare different kinds of record instead:
orders with movements, recipes with production, payments with promises, and every
entry and movement with what the audit log says was recorded at the time.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select

from app.core.scope import scoped
from app.extensions import db
from app.models.contact import Contact
from app.models.history import AuditEntry
from app.models.ledger import CUSTOMER_ADVANCE, LedgerEntry
from app.packs.inventory.models import (
    Item,
    PurchaseOrder,
    PurchaseOrderLine,
    RecipeLine,
    SalesOrder,
    SalesOrderLine,
    StockMovement,
)
from app.packs.inventory.purchasing import PURCHASE_ORDER
from app.packs.inventory.sales import SALES_ORDER
from app.packs.inventory.stock import PRODUCTION, ZERO
from app.packs.inventory.units import line_total_minor, plain

Quantities = dict[uuid.UUID, Decimal]


@dataclass
class Check:
    """One question, how many records it looked at, and what is wrong."""

    name: str
    compared: int = 0
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    def expect(self, condition: bool, problem: str) -> None:
        self.compared += 1
        if not condition:
            self.problems.append(problem)


class _Records:
    """Everything the checks need, read once."""

    def __init__(self, company_id: uuid.UUID) -> None:
        def every(model, *order):
            return list(db.session.scalars(scoped(model, company_id).order_by(*order)))

        self.company_id = company_id
        self.items = {item.id: item for item in every(Item)}
        self.contacts = {contact.id: contact.name for contact in every(Contact)}
        self.entries = every(LedgerEntry, LedgerEntry.entry_date, LedgerEntry.seq)
        self.movements = every(StockMovement, StockMovement.moved_on, StockMovement.seq)
        self.sales = every(SalesOrder, SalesOrder.seq)
        self.purchases = every(PurchaseOrder, PurchaseOrder.seq)
        self.sale_lines = _by_order(every(SalesOrderLine))
        self.purchase_lines = _by_order(every(PurchaseOrderLine))
        self.recipes: dict[uuid.UUID, Quantities] = defaultdict(dict)
        for line in every(RecipeLine):
            self.recipes[line.product_id][line.material_id] = line.quantity

        self.moved: dict[tuple, Quantities] = defaultdict(lambda: defaultdict(lambda: ZERO))
        for movement in self.movements:
            source = (movement.source_type, movement.source_id)
            self.moved[source][movement.item_id] += movement.quantity
        self.by_source: dict[tuple, list[LedgerEntry]] = defaultdict(list)
        self.settled: dict[uuid.UUID, list[LedgerEntry]] = defaultdict(list)
        for entry in self.entries:
            self.by_source[entry.source_type, entry.source_id].append(entry)
            if entry.settles_id:
                self.settled[entry.settles_id].append(entry)

    def quantities(self, changes: Quantities) -> str:
        parts = [
            f"{plain(change)} {self.items[item_id].unit} {self.items[item_id].name}"
            for item_id, change in changes.items()
            if change
        ]
        return ", ".join(sorted(parts)) or "nothing"


def _by_order(lines: list) -> dict[uuid.UUID, list]:
    grouped = defaultdict(list)
    for line in lines:
        grouped[line.order_id].append(line)
    return grouped


def check_records(company_id: uuid.UUID) -> list[Check]:
    """Run every check. The records agree when all of them are ``ok``."""
    records = _Records(company_id)
    return [
        _sales_moved_stock(records),
        _sales_are_owed(records),
        _advances_are_held(records),
        _purchases_arrived(records),
        _purchases_are_promised(records),
        _payments_fit(records),
        _recipes_were_followed(records),
        _never_below_zero(records),
        _entries_match_the_audit_log(records),
        _movements_match_the_audit_log(records),
    ]


def _sale_name(records: _Records, order: SalesOrder) -> str:
    return f"sale {order.id} to {records.contacts[order.customer_id]} on {order.ordered_on}"


def _purchase_name(records: _Records, order: PurchaseOrder) -> str:
    return f"purchase {order.id} from {records.contacts[order.supplier_id]} on {order.ordered_on}"


def _entry_name(entry: LedgerEntry) -> str:
    return f"ledger entry {entry.id} ({entry.description}, {entry.entry_date})"


def _sales_moved_stock(records: _Records) -> Check:
    check = Check("Delivered sales match the stock that left")
    known = set()
    for order in records.sales:
        known.add(order.id)
        moved = dict(records.moved.get((SALES_ORDER, order.id), {}))
        lines = records.sale_lines[order.id]
        expected = (
            {line.item_id: -line.quantity for line in lines} if order.status == "delivered" else {}
        )
        check.expect(
            moved == expected,
            f"{_sale_name(records, order)} is {order.status}: stock moved "
            f"{records.quantities(moved)}, expected {records.quantities(expected)}",
        )
    for movement in records.movements:
        if movement.reason == "sale":
            check.expect(movement.source_id in known, f"movement {movement.id} has no sale")
    return check


def _sales_are_owed(records: _Records) -> Check:
    check = Check("Delivered sales match what customers owe")
    for order in records.sales:
        name = _sale_name(records, order)
        lines = sum(
            line_total_minor(line.quantity, line.price_minor)
            for line in records.sale_lines[order.id]
        )
        check.expect(lines == order.total_minor, f"{name}: lines add up to {lines} paise")
        owed = [
            entry.amount_minor
            for entry in records.by_source[SALES_ORDER, order.id]
            if entry.kind == "receivable" and entry.status == "posted"
        ]
        expected = [order.total_minor] if order.status == "delivered" else []
        check.expect(
            owed == expected,
            f"{name} is {order.status} for {order.total_minor} paise, but {owed} is owed",
        )
    return check


def _advances_are_held(records: _Records) -> Check:
    check = Check("Money held belongs to undelivered sales")
    for order in records.sales:
        held = 0
        for entry in records.by_source[SALES_ORDER, order.id]:
            if entry.kind == "advance_earned":
                held -= entry.amount_minor
            elif entry.category == CUSTOMER_ADVANCE:
                held += entry.amount_minor if entry.kind == "income" else -entry.amount_minor
        most = order.total_minor if order.status == "confirmed" else 0
        check.expect(
            0 <= held <= most,
            f"{_sale_name(records, order)} is {order.status}, but {held} paise is held for it",
        )
    return check


def _purchases_arrived(records: _Records) -> Check:
    check = Check("Purchases match the stock that arrived")
    known = set()
    for order in records.purchases:
        known.add(order.id)
        moved = dict(records.moved.get((PURCHASE_ORDER, order.id), {}))
        ordered = {line.item_id: line.quantity for line in records.purchase_lines[order.id]}
        if order.status == "received":
            fine = moved == ordered
        elif order.status == "part_received":
            fine = moved != ordered and bool(moved)
            fine = fine and all(0 < n <= ordered.get(item_id, ZERO) for item_id, n in moved.items())
        else:
            fine = not moved
        check.expect(
            fine,
            f"{_purchase_name(records, order)} is {order.status}: "
            f"{records.quantities(moved)} arrived of {records.quantities(ordered)}",
        )
    for movement in records.movements:
        if movement.reason == "purchase":
            check.expect(movement.source_id in known, f"movement {movement.id} has no purchase")
    return check


def _purchases_are_promised(records: _Records) -> Check:
    check = Check("Purchases match what was promised to suppliers")
    for order in records.purchases:
        name = _purchase_name(records, order)
        lines = sum(
            line_total_minor(line.quantity, line.price_minor)
            for line in records.purchase_lines[order.id]
        )
        check.expect(lines == order.total_minor, f"{name}: lines add up to {lines} paise")
        promised = [
            (entry.amount_minor, entry.status)
            for entry in records.by_source[PURCHASE_ORDER, order.id]
            if entry.kind == "commitment"
        ]
        status = "cancelled" if order.status == "cancelled" else "posted"
        check.expect(
            promised == [(order.total_minor, status)],
            f"{name} is {order.status} for {order.total_minor} paise, but {promised} is promised",
        )
    return check


def _payments_fit(records: _Records) -> Check:
    check = Check("Payments fit what they pay for")
    allowed = {"receivable": ("income", "advance_earned"), "commitment": ("expense",)}
    for entry in records.entries:
        if entry.kind not in allowed:
            continue
        payments = records.settled[entry.id]
        paid = sum(payment.amount_minor for payment in payments)
        most = entry.amount_minor if entry.status == "posted" else 0
        check.expect(
            paid <= most, f"{_entry_name(entry)}: {paid} paise paid of {entry.amount_minor}"
        )
        for payment in payments:
            check.expect(
                payment.kind in allowed[entry.kind] and payment.contact_id == entry.contact_id,
                f"{_entry_name(payment)} does not fit {_entry_name(entry)}",
            )
    return check


def _recipes_were_followed(records: _Records) -> Check:
    check = Check("Materials used match the products made")
    for (source_type, source_id), moved in records.moved.items():
        if source_type != PRODUCTION:
            continue
        made = {i: n for i, n in moved.items() if records.items[i].kind == "product"}
        expected: Quantities = dict(made)
        for product_id, pieces in made.items():
            for material_id, quantity in records.recipes[product_id].items():
                expected[material_id] = expected.get(material_id, ZERO) - quantity * pieces
        check.expect(
            len(made) == 1 and dict(moved) == expected,
            f"batch {source_id}: moved {records.quantities(moved)}, "
            f"expected {records.quantities(expected)}",
        )
    return check


def _never_below_zero(records: _Records) -> Check:
    check = Check("No item was ever below zero")
    levels: Quantities = defaultdict(lambda: ZERO)
    # Movements are in date order; a day counts when all of it is added up
    days: dict = defaultdict(lambda: defaultdict(lambda: ZERO))
    for movement in records.movements:
        days[movement.moved_on][movement.item_id] += movement.quantity
    for day in sorted(days):
        for item_id, change in days[day].items():
            levels[item_id] += change
            item = records.items[item_id]
            check.expect(
                levels[item_id] >= 0, f"{item.name} was at {plain(levels[item_id])} on {day}"
            )
    return check


def _audit_details(company_id: uuid.UUID, action: str) -> list[tuple[str, dict]]:
    """What the audit log says was recorded: (record id, details)."""
    rows = db.session.execute(
        select(AuditEntry.target_id, AuditEntry.details).where(
            AuditEntry.company_id == company_id, AuditEntry.action == action
        )
    )
    return [(target_id, details) for target_id, details in rows]


def _entries_match_the_audit_log(records: _Records) -> Check:
    check = Check("Ledger entries match the audit log")
    logged = dict(_audit_details(records.company_id, "ledger.entry_recorded"))
    for entry in records.entries:
        then = logged.pop(str(entry.id), None)
        now = {
            "kind": entry.kind,
            "category": entry.category,
            "amount_minor": entry.amount_minor,
            "date": entry.entry_date.isoformat(),
        }
        check.expect(then == now, f"{_entry_name(entry)} is {now}, but was recorded as {then}")
    for entry_id, then in logged.items():
        check.expect(False, f"ledger entry {entry_id} is missing; it was recorded as {then}")
    return check


def _movements_match_the_audit_log(records: _Records) -> Check:
    check = Check("Stock movements match the audit log")
    logged: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    for target_id, details in _audit_details(records.company_id, "inv.stock_moved"):
        for item_id, quantity in details["quantities"].items():
            logged[target_id, item_id, details["date"]] += Decimal(quantity)
    found: dict[tuple, Decimal] = defaultdict(lambda: ZERO)
    for movement in records.movements:
        target = str(movement.source_id or movement.item_id)
        found[target, str(movement.item_id), movement.moved_on.isoformat()] += movement.quantity
    for key in sorted(logged.keys() | found.keys()):
        source, item_id, day = key
        item = records.items[uuid.UUID(item_id)]
        check.expect(
            logged[key] == found[key],
            f"{item.name} on {day} (from {source}): movements say {plain(found[key])} "
            f"{item.unit}, the audit log says {plain(logged[key])}",
        )
    return check
