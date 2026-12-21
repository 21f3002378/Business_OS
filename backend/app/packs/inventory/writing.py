"""What the owner may write down about stock: bought, made, used, sold, counted (sprint 11).

Every kind reads what the owner said, says it back as a card, and only after the owner
pressed save writes the same records as the normal pages do (orders, stock movements,
ledger entries). Goods the books did not know about are added first, with the note
"Found while writing down", so a sale that really happened is never refused.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.core.day_words import day_in_words
from app.core.errors import AppError
from app.core.history import Actor
from app.core.money import format_money
from app.core.quantities import plain
from app.core.scope import scoped
from app.core.writing import (
    Field,
    Question,
    Understood,
    WriteKind,
    day_of,
    pick,
    text_of,
)
from app.core.writing_local import register as register_local
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.ledger import LedgerEntry
from app.models.written import WrittenDown
from app.packs.inventory.items import create_item, current_price, get_item, record_supplier_price
from app.packs.inventory.models import Item
from app.packs.inventory.orders import Line
from app.packs.inventory.purchasing import (
    PURCHASE_ORDER,
    pay_purchase_order,
    place_purchase_order,
    receive_purchase_order,
    undo_purchase_order,
)
from app.packs.inventory.sales import (
    SALES_ORDER,
    create_sales_order,
    deliver_sales_order,
    receive_order_payment,
    undo_sales_order,
)
from app.packs.inventory.stock import (
    PRODUCTION,
    ZERO,
    available_on,
    level_on,
    make_product,
    move_stock,
    undo_movements,
)
from app.packs.inventory.units import UNITS, to_item_unit
from app.services.company.companies import today_in
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.records.ledger import Source

NO_SELLER = "Seller without a name"
NO_CUSTOMER = "Walk-in customer"
WRITTEN_CHANNEL = "Written down"
FOUND = "Found while writing down"
USED_OR_COUNTED = "inv_written_adjustment"
MAX_LINES = 20


# --- Reading what the owner said -----------------------------------------------------------


class _Reading:
    """What one look found out; shared by the kinds so they stay short."""

    def __init__(self, company: Company, data: dict[str, Any], answers: dict[str, str]) -> None:
        self.company = company
        self.data = data
        self.answers = answers
        self.today = today_in(company)
        self.problems: list[str] = []
        self.notes: list[str] = []
        self.questions: list[Question] = []
        self.day: date = day_of(data, self.today, self.problems)
        self.items = {
            item.id: item
            for item in db.session.scalars(
                scoped(Item, company.id).where(Item.status == "active").order_by(Item.name)
            )
        }

    def money(self, amount_minor: int) -> str:
        return format_money(amount_minor, self.company.currency)

    def when(self) -> str:
        return day_in_words(self.day, self.today)

    def lines(self, *, kinds: tuple[str, ...], new_kind: str | None) -> list[dict[str, Any]]:
        """The items of the sentence, each one found among ours or marked as new."""
        raw = self.data.get("items")
        if not isinstance(raw, list) or not raw:
            self.problems.append("Say what it was.")
            return []
        if len(raw) > MAX_LINES:
            self.problems.append(f"Write down at most {MAX_LINES} things at a time.")
            return []
        found: list[dict[str, Any]] = []
        names = {item.id: item.name for item in self.items.values() if item.kind in kinds}
        for entry in raw:
            if not isinstance(entry, dict):
                self.problems.append("Say what it was.")
                continue
            line = self._line(entry, names, new_kind, kinds)
            if line is None:
                continue
            if any(
                (other["item_id"] and other["item_id"] == line["item_id"])
                or _same_name(other["name"], line["name"])
                for other in found
            ):
                self.problems.append(f"{line['name']} is there twice. Put them together.")
            found.append(line)
        return found

    def _line(
        self,
        entry: dict[str, Any],
        names: dict[uuid.UUID, str],
        new_kind: str | None,
        kinds: tuple[str, ...],
    ) -> dict[str, Any] | None:
        item: Item | None = None
        item_id = entry.get("item_id")
        if item_id:
            try:
                item = self.items.get(uuid.UUID(str(item_id)))
            except ValueError:
                item = None
            if item is not None and item.kind not in kinds:
                item = None
        name = text_of(entry, "name")
        if item is not None:
            name = item.name
        elif not name:
            self.problems.append("Say what it was.")
            return None
        else:
            known_id, _ = pick("item", name, names, self.answers, self.questions)
            item = self.items.get(known_id) if known_id else None
            if item is None and new_kind is None:
                if not any(question.key.startswith("item:") for question in self.questions):
                    self.problems.append(f"There is nothing called {name} yet.")
                return None
        unit = entry.get("unit") or None
        if unit is not None and (not isinstance(unit, str) or unit not in UNITS):
            self.problems.append(f"{unit} is not a unit I know: {', '.join(UNITS)}.")
            return None
        try:
            quantity = to_item_unit(
                entry.get("quantity"),
                item.unit if item else (unit or "pcs"),
                unit if item else None,
            )
        except AppError as error:
            self.problems.append(f"{name}: {error.message}")
            return None
        if quantity <= 0:
            self.problems.append(f"Say how many {name}.")
            return None
        total = entry.get("total_minor")
        if total is not None and (
            isinstance(total, bool) or not isinstance(total, int) or not 0 < total < 10**13
        ):
            self.problems.append(f"{name}: the sum must be more than zero.")
            return None
        return {
            "name": name,
            "item_id": str(item.id) if item else None,
            "quantity": plain(quantity),
            "unit": item.unit if item else (unit or "pcs"),
            "total_minor": total,
        }

    def contact(
        self, field: str, kinds: tuple[str, ...], kind: str, default: str
    ) -> tuple[dict[str, Any], str]:
        """The seller or the customer: ours (by name), new, or the nameless default."""
        name = text_of(self.data, field, limit=80) or default
        people = {
            person.id: person.name
            for person in db.session.scalars(
                scoped(Contact, self.company.id).where(
                    Contact.kind.in_(kinds), Contact.status == "active"
                )
            )
        }
        found, new = pick(kind, name, people, self.answers, self.questions)
        if new and name != default:
            self.notes.append(f"A new {kind}, {name}, will be added.")
        return {"contact_id": str(found) if found else None, "name": name, "kind": kind}, name

    def found_notes(self, wanted: dict[uuid.UUID, Decimal]) -> dict[str, str]:
        """What the books do not have yet, said in words; returned as the text per item."""
        short: dict[str, str] = {}
        for item_id, amount in wanted.items():
            item = self.items[item_id]
            have = max(available_on(item, self.day), ZERO)
            if amount > have:
                more = amount - have
                short[str(item_id)] = plain(more)
                self.notes.append(
                    f"Your stock showed {plain(have)} {item.unit} of {item.name}; "
                    f"{plain(more)} {item.unit} will be added as found."
                )
        return short

    def done(self, kind: str, cleaned: dict[str, Any], sentence: str) -> Understood:
        return Understood(
            kind,
            cleaned,
            sentence if not self.problems else "",
            notes=self.notes,
            questions=self.questions,
            problems=self.problems,
        )


def _same_name(first: str, second: str) -> bool:
    return " ".join(first.lower().split()) == " ".join(second.lower().split())


def _about(lines: list[dict[str, Any]]) -> str:
    parts = [f"{line['quantity']} {line['unit']} {line['name']}" for line in lines]
    return ", ".join(parts[:-1]) + (" and " if len(parts) > 1 else "") + parts[-1] if parts else ""


def _new_notes(reading: _Reading, lines: list[dict[str, Any]], what: str) -> None:
    for line in lines:
        if line["item_id"] is None:
            reading.notes.append(f"A new {what}, {line['name']}, will be added.")


def _day(data: dict[str, Any]) -> date:
    return date.fromisoformat(data["on"])


def _get_or_make_item(
    company: Company, line: dict[str, Any], kind: str, actor: Actor, price_minor: int | None = None
) -> Item:
    if line["item_id"]:
        return get_item(company.id, uuid.UUID(line["item_id"]))
    return create_item(
        company.id,
        kind=kind,
        name=line["name"],
        unit=line["unit"],
        actor=actor,
        sale_price_minor=price_minor,
    )


def _get_or_make_contact(
    company: Company, who: dict[str, Any], default: str, actor: Actor
) -> Contact:
    from app.services.records.contacts import get_contact

    if who["contact_id"]:
        return get_contact(company.id, uuid.UUID(who["contact_id"]))
    return create_contact(company.id, kind=who["kind"], name=who["name"], actor=actor)


def _add_found(company: Company, wanted: dict[uuid.UUID, Decimal], day: date, actor: Actor) -> None:
    """Put into the books what the owner used or sold but never entered."""
    for item_id, amount in wanted.items():
        item = get_item(company.id, item_id)
        have = max(available_on(item, day), ZERO)
        if amount > have:
            move_stock(
                company.id,
                {item.id: amount - have},
                reason="adjustment",
                on=day,
                actor=actor,
                source=Source(USED_OR_COUNTED, uuid.uuid4()),
                note=FOUND,
            )


# --- Bought ----------------------------------------------------------------------------------


def look_bought(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    reading = _Reading(company, data, answers)
    lines = reading.lines(kinds=("material", "product"), new_kind="material")
    who, name = reading.contact("seller", ("supplier",), "seller", NO_SELLER)
    total = 0
    for line in lines:
        if not line["total_minor"]:
            reading.problems.append(f"Say what the {line['name']} cost.")
        total += line["total_minor"] or 0
    paid = data.get("paid", True) is not False
    _new_notes(reading, lines, "item")
    words = f"You bought {_about(lines)} for {reading.money(total)}"
    words += f" from {name}" if name != NO_SELLER else ""
    words += f" {reading.when()}, and it {'is paid' if paid else 'is not paid yet'}."
    cleaned = {"items": lines, "seller": who["name"], "paid": paid, "on": reading.day.isoformat()}
    cleaned["seller_id"] = who["contact_id"]
    return reading.done("bought", cleaned, words)


def save_bought(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    data = found.data
    day = _day(data)
    seller = _get_or_make_contact(
        company,
        {"contact_id": data["seller_id"], "name": data["seller"], "kind": "supplier"},
        NO_SELLER,
        actor,
    )
    lines = []
    for line in data["items"]:
        item = _get_or_make_item(company, line, "material", actor)
        lines.append(
            Line(item.id, line["quantity"], unit=item.unit, total_minor=line["total_minor"])
        )
    order = place_purchase_order(
        company.id, supplier_id=seller.id, lines=lines, on=day, actor=actor, really_happened=True
    )
    receive_purchase_order(company.id, order.id, on=day, actor=actor)
    # What was paid is the next price to expect from this seller
    for line in lines:
        price = max(
            int(
                (Decimal(line.total_minor) / Decimal(str(line.quantity))).quantize(
                    Decimal(1), rounding=ROUND_HALF_UP
                )
            ),
            1,
        )
        known = current_price(company.id, seller.id, line.item_id, on=day)
        if known is None or known.price_minor != price:
            record_supplier_price(
                company.id,
                supplier_id=seller.id,
                item_id=line.item_id,
                price_minor=price,
                lead_days=known.lead_days if known else 0,
                min_quantity=known.min_quantity if known else None,
                valid_from=day,
                actor=actor,
            )
    if data["paid"]:
        pay_purchase_order(company.id, order.id, on=day, actor=actor)
    return [{"type": PURCHASE_ORDER, "id": str(order.id)}]


def _refuse_if_paid_elsewhere(company: Company, promise: LedgerEntry | None) -> None:
    """Money that was written down on its own (a "came in") and went against this bill
    stays until that one is taken back."""
    if promise is None:
        return
    mine = {str(payment.id) for payment in ledger.payments_of(company.id, promise.id)}
    if not mine:
        return
    for row in db.session.scalars(
        scoped(WrittenDown, company.id).where(
            WrittenDown.undone_at.is_(None), WrittenDown.kind.in_(("came_in", "spent"))
        )
    ):
        if any(ref["id"] in mine for ref in row.refs):
            raise AppError(
                "Money that you wrote down separately was paid on this. Take that back first.",
                code="paid_separately",
                status=409,
            )


def undo_bought(company: Company, refs: list[dict[str, str]], actor: Actor) -> None:
    for ref in refs:
        _refuse_if_paid_elsewhere(
            company,
            ledger.find_promise(
                company.id, "commitment", Source(PURCHASE_ORDER, uuid.UUID(ref["id"]))
            ),
        )
        undo_purchase_order(company.id, uuid.UUID(ref["id"]), on=today_in(company), actor=actor)


# --- Sold ------------------------------------------------------------------------------------


def look_sold(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    reading = _Reading(company, data, answers)
    lines = reading.lines(kinds=("product",), new_kind="product")
    who, name = reading.contact("customer", ("customer", "client"), "customer", NO_CUSTOMER)
    total = 0
    wanted: dict[uuid.UUID, Decimal] = {}
    for line in lines:
        item = reading.items.get(uuid.UUID(line["item_id"])) if line["item_id"] else None
        amount = line["total_minor"]
        if amount is None and item is not None and item.sale_price_minor is not None:
            amount = _price_total(item, line)
        if not amount:
            reading.problems.append(f"Say what the {line['name']} sold for.")
        total += amount or 0
        line["sum_minor"] = amount
        if item is not None:
            wanted[item.id] = wanted.get(item.id, ZERO) + Decimal(line["quantity"])
    if not reading.problems:
        reading.found_notes(wanted)
    _new_notes(reading, lines, "product")
    paid = data.get("paid", True) is not False
    words = f"You sold {_about(lines)} for {reading.money(total)}"
    words += f" to {name}" if name != NO_CUSTOMER else ""
    words += f" {reading.when()}, and it {'is paid' if paid else 'is not paid yet'}."
    cleaned = {"items": lines, "customer": who["name"], "paid": paid, "on": reading.day.isoformat()}
    cleaned["customer_id"] = who["contact_id"]
    return reading.done("sold", cleaned, words)


def _price_total(item: Item, line: dict[str, Any]) -> int:
    from app.core.quantities import line_total_minor

    return line_total_minor(Decimal(line["quantity"]), item.sale_price_minor)


def save_sold(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    data = found.data
    day = _day(data)
    customer = _get_or_make_contact(
        company,
        {"contact_id": data["customer_id"], "name": data["customer"], "kind": "customer"},
        NO_CUSTOMER,
        actor,
    )
    lines = []
    wanted: dict[uuid.UUID, Decimal] = {}
    for line in data["items"]:
        price = None
        if not line["item_id"]:
            price = max(round(line["sum_minor"] / Decimal(line["quantity"])), 0)
        item = _get_or_make_item(company, line, "product", actor, price)
        lines.append(
            Line(item.id, line["quantity"], unit=item.unit, total_minor=line["total_minor"])
        )
        wanted[item.id] = Decimal(line["quantity"])
    _add_found(company, wanted, day, actor)
    order = create_sales_order(
        company.id,
        customer_id=customer.id,
        lines=lines,
        channel=WRITTEN_CHANNEL,
        on=day,
        actor=actor,
    )
    deliver_sales_order(company.id, order.id, on=day, actor=actor)
    if data["paid"]:
        receive_order_payment(company.id, order.id, on=day, actor=actor)
    return [{"type": SALES_ORDER, "id": str(order.id)}]


def undo_sold(company: Company, refs: list[dict[str, str]], actor: Actor) -> None:
    for ref in refs:
        _refuse_if_paid_elsewhere(
            company,
            ledger.find_promise(
                company.id, "receivable", Source(SALES_ORDER, uuid.UUID(ref["id"]))
            ),
        )
        undo_sales_order(company.id, uuid.UUID(ref["id"]), on=today_in(company), actor=actor)


# --- Made ------------------------------------------------------------------------------------


def look_made(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    from app.packs.inventory.items import recipe_of

    reading = _Reading(company, data, answers)
    lines = reading.lines(kinds=("product",), new_kind=None)
    wanted: dict[uuid.UUID, Decimal] = {}
    for line in lines:
        item = reading.items[uuid.UUID(line["item_id"])]
        recipe = recipe_of(company.id, item.id)
        if not recipe:
            reading.problems.append(f"{item.name} has no recipe yet. Add it on the Products page.")
            continue
        for part in recipe:
            wanted[part.material_id] = wanted.get(part.material_id, ZERO) + part.quantity * Decimal(
                line["quantity"]
            )
    if len(lines) > 1:
        reading.problems.append("Write down one kind of thing made at a time.")
    if not reading.problems:
        reading.found_notes(wanted)
    words = f"You made {_about(lines)} {reading.when()}. The materials in its recipe are used up."
    cleaned = {"items": lines, "on": reading.day.isoformat()}
    return reading.done("made", cleaned, words)


def save_made(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    from app.packs.inventory.items import recipe_of

    data = found.data
    day = _day(data)
    line = data["items"][0]
    product_id = uuid.UUID(line["item_id"])
    wanted: dict[uuid.UUID, Decimal] = {}
    for part in recipe_of(company.id, product_id):
        wanted[part.material_id] = part.quantity * Decimal(line["quantity"])
    _add_found(company, wanted, day, actor)
    batch = make_product(company.id, product_id, line["quantity"], on=day, actor=actor)
    return [{"type": PRODUCTION, "id": str(batch)}]


def undo_stock(company: Company, refs: list[dict[str, str]], actor: Actor) -> None:
    for ref in refs:
        undo_movements(company.id, Source(ref["type"], uuid.UUID(ref["id"])), actor=actor)


# --- Used ------------------------------------------------------------------------------------


def look_used(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    reading = _Reading(company, data, answers)
    lines = reading.lines(kinds=("material", "product"), new_kind=None)
    wanted: dict[uuid.UUID, Decimal] = {}
    for line in lines:
        wanted[uuid.UUID(line["item_id"])] = Decimal(line["quantity"])
    if not reading.problems:
        reading.found_notes(wanted)
    why = text_of(data, "what", limit=80)
    words = f"You used {_about(lines)}{' for ' + why if why else ''} {reading.when()}."
    return reading.done("used", {"items": lines, "what": why, "on": reading.day.isoformat()}, words)


def save_used(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    data = found.data
    day = _day(data)
    wanted = {uuid.UUID(line["item_id"]): Decimal(line["quantity"]) for line in data["items"]}
    _add_found(company, wanted, day, actor)
    source = Source(USED_OR_COUNTED, uuid.uuid4())
    note = f"Used: {data['what']}" if data["what"] else "Used"
    move_stock(
        company.id,
        {item_id: -amount for item_id, amount in wanted.items()},
        reason="adjustment",
        on=day,
        actor=actor,
        source=source,
        note=note[:200],
    )
    return [{"type": source.type, "id": str(source.id)}]


# --- Counted ---------------------------------------------------------------------------------


def look_counted(company: Company, data: dict[str, Any], answers: dict[str, str]) -> Understood:
    reading = _Reading(company, data, answers)
    raw = data.get("items")
    lines = [entry for entry in raw if isinstance(entry, dict)] if isinstance(raw, list) else []
    counted = _count_lines(reading, lines)
    words = f"You counted {_about(counted)} {reading.when()}." if counted else ""
    changes = []
    for line in counted:
        if line["item_id"]:
            item = reading.items[uuid.UUID(line["item_id"])]
            have = level_on(item, reading.day)
            now = Decimal(line["quantity"])
            if now == have:
                reading.notes.append(f"{item.name}: that is what the books say already.")
            else:
                changes.append(f"{item.name}: {plain(have)} → {plain(now)} {item.unit}")
    reading.notes.extend(changes)
    _new_notes(reading, counted, "item")
    return reading.done("counted", {"items": counted, "on": reading.day.isoformat()}, words)


def _count_lines(reading: _Reading, raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    found = []
    names = {item.id: item.name for item in reading.items.values()}
    if not raw:
        reading.problems.append("Say what you counted.")
    for entry in raw:
        name = text_of(entry, "name")
        item = None
        if entry.get("item_id"):
            try:
                item = reading.items.get(uuid.UUID(str(entry["item_id"])))
            except ValueError:
                item = None
        if item is not None:
            name = item.name
        elif name:
            known_id, _ = pick("item", name, names, reading.answers, reading.questions)
            item = reading.items.get(known_id) if known_id else None
        else:
            reading.problems.append("Say what you counted.")
            continue
        unit = entry.get("unit") or None
        if unit is not None and (not isinstance(unit, str) or unit not in UNITS):
            reading.problems.append(f"{name}: that is not a unit I know.")
            continue
        if any(_same_name(other["name"], name) for other in found):
            reading.problems.append(f"{name} is there twice. Put them together.")
            continue
        try:
            quantity = to_item_unit(
                entry.get("quantity"),
                item.unit if item else (unit or "pcs"),
                unit if item else None,
            )
        except AppError:
            reading.problems.append(f"Say how many {name} there are.")
            continue
        if quantity < 0:
            reading.problems.append(f"{name}: a count cannot be below zero.")
            continue
        found.append(
            {
                "name": name,
                "item_id": str(item.id) if item else None,
                "quantity": plain(quantity),
                "unit": item.unit if item else (unit or "pcs"),
                "total_minor": None,
            }
        )
    return found


def save_counted(company: Company, found: Understood, actor: Actor) -> list[dict[str, str]]:
    data = found.data
    day = _day(data)
    changes: dict[uuid.UUID, Decimal] = {}
    for line in data["items"]:
        item = _get_or_make_item(company, line, "material", actor)
        change = Decimal(line["quantity"]) - level_on(item, day)
        if change:
            changes[item.id] = change
    if not changes:
        raise AppError("The books say that already.", code="nothing_to_change", status=409)
    source = Source(USED_OR_COUNTED, uuid.uuid4())
    # Counting more than the books say adds; counting fewer takes away
    move_stock(
        company.id,
        changes,
        reason="adjustment",
        on=day,
        actor=actor,
        source=source,
        note="Counted",
    )
    return [{"type": source.type, "id": str(source.id)}]


def _items_field() -> Field:
    return Field("items", "Things", "items")


STOCK_KINDS = (
    WriteKind(
        key="bought",
        label="Bought goods",
        fields=(
            _items_field(),
            Field("seller", "From whom", "text", required=False),
            Field("paid", "Paid already", "choice", required=False, choices=("yes", "no")),
            Field("on", "Which day", "date", required=False),
        ),
        look=look_bought,
        save=save_bought,
        undo=undo_bought,
        pack="inventory",
    ),
    WriteKind(
        key="sold",
        label="Sold goods",
        fields=(
            _items_field(),
            Field("customer", "To whom", "text", required=False),
            Field("paid", "Paid already", "choice", required=False, choices=("yes", "no")),
            Field("on", "Which day", "date", required=False),
        ),
        look=look_sold,
        save=save_sold,
        undo=undo_sold,
        pack="inventory",
    ),
    WriteKind(
        key="made",
        label="Made products",
        fields=(_items_field(), Field("on", "Which day", "date", required=False)),
        look=look_made,
        save=save_made,
        undo=undo_stock,
        pack="inventory",
    ),
    WriteKind(
        key="used",
        label="Used up",
        fields=(
            _items_field(),
            Field("what", "For what", "text", required=False),
            Field("on", "Which day", "date", required=False),
        ),
        look=look_used,
        save=save_used,
        undo=undo_stock,
        pack="inventory",
    ),
    WriteKind(
        key="counted",
        label="Counted stock",
        fields=(_items_field(), Field("on", "Which day", "date", required=False)),
        look=look_counted,
        save=save_counted,
        undo=undo_stock,
        pack="inventory",
    ),
)


# --- In the owner's language, and what changes (S20-03) ---------------------------------------


def _about_local(lines: list[dict[str, Any]], language: str) -> str:
    from app.core.sentences import say

    parts = [f"{plain(Decimal(line['quantity']))} {line['unit']} {line['name']}" for line in lines]
    return say("w_and", language).join(parts)


def _when_local(company: Company, data: dict[str, Any]) -> str:
    from app.core.day_words import day_in_hindi

    return day_in_hindi(date.fromisoformat(data["on"]), today_in(company))


def _words_trade(key: str, who: str, total_of: str):
    def words(company: Company, data: dict[str, Any], language: str) -> str | None:
        from app.core.sentences import say

        if language != "hi":
            return None
        total = sum(line.get(total_of) or 0 for line in data["items"])
        name = data.get(who)
        absent = name in (None, NO_SELLER, NO_CUSTOMER)
        paid_key = (
            ("w_paid_out" if key == "w_bought" else "w_paid_in") if data["paid"] else "w_unpaid"
        )
        return say(
            key,
            "hi",
            when=_when_local(company, data),
            about=_about_local(data["items"], language),
            money=format_money(total, company.currency),
            from_="" if absent else say("w_seller", "hi", name=name),
            to="" if absent else say("w_buyer", "hi", name=name),
            paid=say(paid_key, "hi"),
        )

    return words


def _words_made(company: Company, data: dict[str, Any], language: str) -> str | None:
    from app.core.sentences import say

    if language != "hi":
        return None
    return say(
        "w_made",
        "hi",
        when=_when_local(company, data),
        about=_about_local(data["items"], language),
    )


def _words_used(company: Company, data: dict[str, Any], language: str) -> str | None:
    from app.core.sentences import say

    if language != "hi":
        return None
    why = say("w_why", "hi", what=data["what"]) if data.get("what") else ""
    return say(
        "w_used",
        "hi",
        when=_when_local(company, data),
        about=_about_local(data["items"], language),
        why=why,
    )


def _stock_changes(sign: int, *, cash: str | None, total_of: str):
    """Stock of each item before and after, and the cash when it moves now."""
    from app.services.talk.writing_money import cash_change

    def changes(company: Company, data: dict[str, Any]) -> list[dict[str, str]]:
        day = date.fromisoformat(data["on"])
        out: list[dict[str, str]] = []
        for line in data["items"]:
            if not line.get("item_id"):
                continue
            item = get_item(company.id, uuid.UUID(line["item_id"]))
            before = available_on(item, day)
            after = before + sign * Decimal(line["quantity"])
            out.append(
                {
                    "what": "stock",
                    "name": item.name,
                    "before": f"{plain(before)} {item.unit}",
                    "after": f"{plain(after)} {item.unit}",
                }
            )
        if cash and data.get("paid", True):
            total = sum(line.get(total_of) or 0 for line in data["items"])
            out.append(
                cash_change(
                    company,
                    minus=total if cash == "out" else 0,
                    plus=total if cash == "in" else 0,
                )
            )
        return out

    return changes


register_local(
    "bought",
    words=_words_trade("w_bought", "seller", "total_minor"),
    changes=_stock_changes(+1, cash="out", total_of="total_minor"),
)
register_local(
    "sold",
    words=_words_trade("w_sold", "customer", "sum_minor"),
    changes=_stock_changes(-1, cash="in", total_of="sum_minor"),
)
register_local("made", words=_words_made, changes=_stock_changes(+1, cash=None, total_of=""))
register_local("used", words=_words_used, changes=_stock_changes(-1, cash=None, total_of=""))
