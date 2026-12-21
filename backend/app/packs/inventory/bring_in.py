"""Goods, opening stock, sellers and prices from a table, and taking an import back (S15-06).

Same flow as the customers (``importing``): ``look_at`` says line by line what was understood and
saves nothing, ``save`` saves all or nothing, the same text again adds nothing. Every save is one
batch, so that "Undo this import" can take it back as long as nothing was changed since. Nothing
is removed: goods and sellers are archived, a price goes back, stock gets the opposite movement.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import exists, func, select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.imports import IMPORT_KINDS, ImportBatch
from app.models.ledger import LedgerEntry
from app.packs.inventory.items import create_item
from app.packs.inventory.models import (
    Item,
    PurchaseOrder,
    PurchaseOrderLine,
    RecipeLine,
    SalesOrderLine,
    StockMovement,
    SupplierPrice,
)
from app.packs.inventory.stock import move_stock, undo_movements
from app.packs.inventory.units import UNITS
from app.services.company.companies import today_in
from app.services.records import importing
from app.services.records.contacts import create_contact, set_contact_status
from app.services.records.ledger import Source

SOURCE = "import_batch"
STOCK_NOTE = "Opening stock (imported)"
WORDS = {
    "goods": "good",
    "stock": "good",
    "sellers": "seller",
    "prices": "good",
}
# What the first line may call a column, the best word first
_NAME = ("item name", "product name", "goods", "good", "item", "product", "name", "particulars")
COLUMNS: dict[str, dict[str, tuple[str, ...]]] = {
    "goods": {
        "name": _NAME,
        "unit": ("unit", "units", "uom", "per", "measure"),
        "price": ("selling price", "sale price", "price", "rate", "mrp", "amount"),
        "type": ("type", "kind", "product or material"),
    },
    "stock": {
        "name": _NAME,
        "count": ("count", "quantity", "qty", "stock", "on hand", "in stock", "closing stock"),
        "unit": ("unit", "units", "uom"),
        "day": ("as of", "day", "date", "on"),
    },
    "sellers": {
        "name": ("seller name", "supplier name", "vendor name", "seller", "supplier", "vendor")
        + ("name", "party name", "particulars"),
        "phone": ("phone", "phone number", "mobile", "mobile number", "mobile no", "whatsapp")
        + ("contact number", "contact"),
        "what": ("what they sell", "sells", "supplies", "goods", "items", "products", "notes")
        + ("note", "remarks", "details"),
    },
    "prices": {
        "name": _NAME,
        "unit": ("unit", "units", "uom", "per"),
        "price": ("selling price", "sale price", "new price", "price", "rate", "mrp", "amount"),
    },
}
LABELS = {
    "name": "Name",
    "unit": "Unit",
    "price": "Price",
    "type": "Type",
    "count": "How many",
    "day": "Day",
    "phone": "Phone",
    "what": "What they sell",
}
_UNIT_WORDS = {
    "g": "g", "gm": "g", "gram": "g", "grams": "g", "gms": "g",
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg", "kilogram": "kg", "kilograms": "kg",
    "ml": "ml", "millilitre": "ml", "milliliter": "ml",
    "l": "l", "ltr": "l", "lt": "l", "litre": "l", "litres": "l", "liter": "l", "liters": "l",
    "pcs": "pcs", "pc": "pcs", "piece": "pcs", "pieces": "pcs", "nos": "pcs", "no": "pcs",
    "each": "pcs", "unit": "pcs", "units": "pcs", "number": "pcs", "numbers": "pcs",
}  # fmt: skip


@dataclass
class GoodsLine:
    line: int
    name: str
    unit: str | None = None
    price_minor: int | None = None
    kind: str | None = None
    count: str | None = None
    on: date | None = None
    phone: str | None = None
    what: str | None = None
    # "new": will be made; "same": is there as it is; "changes": a price will change
    action: str = "new"
    old_price_minor: int | None = None


@dataclass
class GoodsLook:
    kind: str
    columns: list[importing.Column]
    lines: list[GoodsLine]
    problems: list[importing.Problem]

    @property
    def new(self) -> list[GoodsLine]:
        return [line for line in self.lines if line.action != "same"]


@dataclass
class _Context:
    company: Company
    items: dict[str, Item] = field(default_factory=dict)
    sellers: list[Contact] = field(default_factory=list)


# --- Looking and saving -------------------------------------------------------------------


def look_at(company_id: uuid.UUID, kind: str, text: str) -> GoodsLook:
    """What the table says, and what is wrong with it. Nothing is saved."""
    return _read(importing._real_company(company_id), _check_kind(kind), text)


def save(
    company_id: uuid.UUID, kind: str, text: str, *, actor: Actor
) -> tuple[GoodsLook, ImportBatch | None]:
    """All lines or none. The second time there is nothing new to save, and no batch."""
    _check_kind(kind)
    with transaction():
        db.session.execute(select(Company.id).where(Company.id == company_id).with_for_update())
        look = _read(importing._real_company(company_id), kind, text)
        if look.problems:
            first = look.problems[0]
            raise ValidationFailedError(
                f"Nothing is saved yet. Line {first.line}: {first.text}", code="import_has_problems"
            )
        if not look.new:
            return look, None
        batch = ImportBatch(
            id=uuid.uuid4(),
            company_id=company_id,
            kind=kind,
            status="saved",
            made={},
            summary="",
            data_origin="imported",
        )
        db.session.add(batch)
        db.session.flush()
        made: dict[str, Any] = {"items": [], "contacts": [], "prices": {}, "after": {}, "stock": 0}
        _write[kind](company_id, look, batch, made, actor)
        batch.made = made
        batch.summary = _summary(kind, look)
        details = {"kind": kind, "lines": len(look.new)}
        audit(
            company_id,
            "records.imported",
            actor=actor,
            target_type="import_batch",
            target_id=batch.id,
            details=details,
        )
        emit_event(company_id, "records.imported", details)
    return look, batch


def batches(company_id: uuid.UUID, limit: int = 10) -> list[ImportBatch]:
    query = scoped(ImportBatch, company_id).order_by(ImportBatch.created_at.desc()).limit(limit)
    return list(db.session.scalars(query))


def undo(company_id: uuid.UUID, batch_id: uuid.UUID, *, actor: Actor) -> ImportBatch:
    """Take an import back, if nothing was changed since. Twice is fine."""
    with transaction():
        batch = db.session.scalar(
            scoped(ImportBatch, company_id).where(ImportBatch.id == batch_id).with_for_update()
        )
        if batch is None:
            raise NotFoundError("We could not find that import.", code="import_not_found")
        if batch.status == "undone":
            return batch
        changed = _changed_since(company_id, batch)
        if changed:
            raise AppError(
                "This import cannot be undone, because these were used or changed after it: "
                + ", ".join(changed[:8])
                + (" and more" if len(changed) > 8 else "")
                + ". Nothing was removed.",
                code="import_changed",
                status=409,
            )
        made = batch.made
        for text in made.get("items", []):
            _item(company_id, uuid.UUID(text)).status = "archived"
        for text, before in made.get("prices", {}).items():
            _item(company_id, uuid.UUID(text)).sale_price_minor = before
        for text in made.get("contacts", []):
            set_contact_status(company_id, uuid.UUID(text), "archived", actor=actor)
        if made.get("stock"):
            undo_movements(company_id, Source(SOURCE, batch.id), actor=actor)
        batch.status = "undone"
        audit(
            company_id,
            "records.import_undone",
            actor=actor,
            target_type="import_batch",
            target_id=batch.id,
            details={"kind": batch.kind},
        )
    return batch


# --- Reading ------------------------------------------------------------------------------


def _check_kind(kind: str) -> str:
    if kind not in IMPORT_KINDS:
        raise ValidationFailedError(f"An import is one of: {', '.join(IMPORT_KINDS)}.")
    return kind


def _read(company: Company, kind: str, text: str) -> GoodsLook:
    columns, rows = importing._table(text, COLUMNS[kind], WORDS[kind])
    needed = {"stock": "count", "prices": "price"}.get(kind)
    if needed and needed not in {column.meaning for column in columns}:
        raise ValidationFailedError(
            f'The first line needs a column for "{LABELS[needed]}".',
            code="no_column_names",
            fields=[{"field": "text", "message": "A column is missing."}],
        )
    known = _Context(company)
    for item in db.session.scalars(
        scoped(Item, company.id).where(Item.status == "active").order_by(Item.created_at, Item.id)
    ):
        known.items.setdefault(item.name.casefold(), item)
    if kind == "sellers":
        known.sellers = list(
            db.session.scalars(
                scoped(Contact, company.id)
                .where(Contact.kind == "supplier", Contact.status != "archived")
                .order_by(Contact.created_at, Contact.id)
            )
        )
    lines: list[GoodsLine] = []
    problems: list[importing.Problem] = []
    seen: dict[str, int] = {}
    for number, row in rows:
        try:
            line = _line[kind](number, row, known)
        except importing._Unclear as unclear:
            problems += [importing.Problem(number, text) for text in unclear.args]
            continue
        key = line.name.casefold()
        if key in seen:
            problems.append(
                importing.Problem(number, f"{line.name} stands in line {seen[key]} already.")
            )
            continue
        seen[key] = number
        lines.append(line)
    problems.sort(key=lambda problem: problem.line)
    return GoodsLook(kind, columns, lines, problems)


def _name(row: dict[str, str]) -> str:
    if "too_many" in row:
        raise importing._Unclear(
            "This line has more columns than the first one. A cell with a comma in it needs "
            "quotes in a CSV file."
        )
    name = row.get("name", "")
    if not name:
        raise importing._Unclear("The name is missing.")
    if name.casefold().rstrip(" :") in importing._SUM:
        raise importing._Unclear("This looks like the sum of the table. Take it out.")
    if len(name) > 120:
        raise importing._Unclear("This name is too long.")
    return name


def _unit(text: str) -> str | None:
    if not text:
        return None
    unit = _UNIT_WORDS.get(" ".join(text.casefold().replace(".", "").split()))
    if unit is None:
        raise importing._Unclear(
            f'The unit "{text}" is not clear. Write one of: {", ".join(UNITS)}.'
        )
    return unit


def _price(text: str) -> int | None:
    amount = importing.read_amount(text)
    return amount or None


def _goods_line(number: int, row: dict[str, str], known: _Context) -> GoodsLine:
    name = _name(row)
    unit, price = importing._read_cells(
        (_unit, row.get("unit", "")), (_price, row.get("price", ""))
    )
    kind = (row.get("type") or "product").casefold()
    if kind not in ("product", "material"):
        raise importing._Unclear(f'The type "{row["type"]}" is "product" or "material".')
    if unit is None:
        raise importing._Unclear(f"The unit of {name} is missing, for example pcs, kg or l.")
    if kind == "material" and price:
        raise importing._Unclear(f"{name} is a material, which has no selling price.")
    line = GoodsLine(number, name, unit=unit, price_minor=price, kind=kind)
    there = known.items.get(name.casefold())
    if there is not None:
        if there.unit != unit:
            raise importing._Unclear(
                f"{name} is there already, counted in {there.unit}, not {unit}."
            )
        line.action = "same"
    return line


def _stock_line(number: int, row: dict[str, str], known: _Context) -> GoodsLine:
    name = _name(row)
    count_text = row.get("count", "")
    unit, on = importing._read_cells(
        (_unit, row.get("unit", "")),
        (lambda text: importing.read_date(text) if text else None, row.get("day", "")),
    )
    try:
        count = Decimal(count_text.replace(",", "")) if count_text else Decimal(0)
    except InvalidOperation:
        raise importing._Unclear(f'The number "{count_text}" is not clear.') from None
    if count < 0:
        raise importing._Unclear("Stock cannot be below zero.")
    item = known.items.get(name.casefold())
    if item is None:
        raise importing._Unclear(f"{name} is not among your goods yet. Bring in the goods first.")
    on = on or today_in(known.company)
    if on > today_in(known.company):
        raise importing._Unclear(f"The day {row['day']} is in the future.")
    if unit and unit != item.unit:
        raise importing._Unclear(f"{name} is counted in {item.unit}, not {unit}.")
    plain = format(count.normalize(), "f")
    line = GoodsLine(number, name, unit=item.unit, count=plain, on=on)
    if count == 0 or _already_counted(known.company.id, item, on, count):
        line.action = "same"
    return line


def _already_counted(company_id: uuid.UUID, item: Item, on: date, count: Decimal) -> bool:
    """The same table twice must not count the same stock twice."""
    return bool(
        db.session.scalar(
            select(
                exists().where(
                    StockMovement.company_id == company_id,
                    StockMovement.item_id == item.id,
                    StockMovement.moved_on == on,
                    StockMovement.quantity == count,
                    StockMovement.note == STOCK_NOTE,
                    StockMovement.undoes_id.is_(None),
                    StockMovement.id.not_in(
                        select(StockMovement.undoes_id).where(StockMovement.undoes_id.is_not(None))
                    ),
                )
            )
        )
    )


def _seller_line(number: int, row: dict[str, str], known: _Context) -> GoodsLine:
    name = _name(row)
    (phone,) = importing._read_cells((importing._phone, row.get("phone", "")))
    what = row.get("what") or None
    if what and len(what) > 300:
        raise importing._Unclear("What they sell is too long.")
    line = GoodsLine(number, name, phone=phone, what=what)
    same = [each for each in known.sellers if each.name.casefold() == name.casefold()]
    if phone:
        same = [
            each
            for each in same
            if not each.phone or importing._digits(each.phone) == importing._digits(phone)
        ]
    if same:
        line.action = "same"
    return line


def _price_line(number: int, row: dict[str, str], known: _Context) -> GoodsLine:
    name = _name(row)
    unit, price = importing._read_cells(
        (_unit, row.get("unit", "")), (_price, row.get("price", ""))
    )
    if price is None:
        raise importing._Unclear(f"The price of {name} is missing.")
    item = known.items.get(name.casefold())
    line = GoodsLine(number, name, unit=unit, price_minor=price, kind="product")
    if item is None:
        if unit is None:
            raise importing._Unclear(
                f"{name} is not among your goods yet. Write its unit too, for example pcs."
            )
        return line
    if item.kind != "product":
        raise importing._Unclear(f"{name} is a material, which has no selling price.")
    if unit and unit != item.unit:
        raise importing._Unclear(f"{name} is counted in {item.unit}, not {unit}.")
    line.unit = item.unit
    line.old_price_minor = item.sale_price_minor
    line.action = "same" if item.sale_price_minor == price else "changes"
    return line


_line = {
    "goods": _goods_line,
    "stock": _stock_line,
    "sellers": _seller_line,
    "prices": _price_line,
}


# --- Writing ------------------------------------------------------------------------------


def _write_goods(company_id, look, batch, made, actor):
    for line in look.new:
        item = create_item(
            company_id,
            kind=line.kind,
            name=line.name,
            unit=line.unit,
            sale_price_minor=line.price_minor,
            actor=actor,
        )
        item.data_origin = "imported"
        made["items"].append(str(item.id))
        made["after"][str(item.id)] = line.price_minor


def _write_stock(company_id, look, batch, made, actor):
    for line in look.new:
        item = db.session.scalar(
            scoped(Item, company_id).where(
                Item.status == "active", func.lower(Item.name) == line.name.casefold()
            )
        )
        moved = move_stock(
            company_id,
            {item.id: Decimal(line.count)},
            reason="adjustment",
            on=line.on,
            actor=actor,
            source=Source(SOURCE, batch.id),
            note=STOCK_NOTE,
        )
        made["stock"] += len(moved)


def _write_sellers(company_id, look, batch, made, actor):
    for line in look.new:
        contact = create_contact(
            company_id,
            kind="supplier",
            name=line.name,
            phone=line.phone,
            notes=line.what,
            actor=actor,
        )
        contact.data_origin = "imported"
        made["contacts"].append(str(contact.id))


def _write_prices(company_id, look, batch, made, actor):
    for line in look.new:
        item = db.session.scalar(
            scoped(Item, company_id).where(
                Item.status == "active", func.lower(Item.name) == line.name.casefold()
            )
        )
        if item is None:
            item = create_item(
                company_id,
                kind="product",
                name=line.name,
                unit=line.unit,
                sale_price_minor=line.price_minor,
                actor=actor,
            )
            item.data_origin = "imported"
            made["items"].append(str(item.id))
        else:
            made["prices"][str(item.id)] = item.sale_price_minor
            item.sale_price_minor = line.price_minor
        made["after"][str(item.id)] = line.price_minor


_write = {
    "goods": _write_goods,
    "stock": _write_stock,
    "sellers": _write_sellers,
    "prices": _write_prices,
}


def _summary(kind: str, look: GoodsLook) -> str:
    count = len(look.new)
    word = {"goods": "goods", "stock": "stock counts", "sellers": "sellers", "prices": "prices"}
    return f"{count} {word[kind]}"


# --- Undo ---------------------------------------------------------------------------------


def _item(company_id: uuid.UUID, item_id: uuid.UUID) -> Item:
    item = db.session.scalar(scoped(Item, company_id).where(Item.id == item_id))
    if item is None:
        raise NotFoundError("We could not find that item.", code="item_not_found")
    return item


def _changed_since(company_id: uuid.UUID, batch: ImportBatch) -> list[str]:
    """Names of what was used or changed after the import. Empty: it can be taken back."""
    made = batch.made
    names: list[str] = []
    for text in made.get("items", []):
        item = _item(company_id, uuid.UUID(text))
        used = any(
            db.session.scalar(
                select(exists().where(column == item.id, model.company_id == company_id))
            )
            for model, column in (
                (StockMovement, StockMovement.item_id),
                (RecipeLine, RecipeLine.product_id),
                (RecipeLine, RecipeLine.material_id),
                (SalesOrderLine, SalesOrderLine.item_id),
                (PurchaseOrderLine, PurchaseOrderLine.item_id),
                (SupplierPrice, SupplierPrice.item_id),
            )
        )
        if used or _price_moved(item, batch, created=True):
            names.append(item.name)
    for text in made.get("prices", {}):
        item = _item(company_id, uuid.UUID(text))
        if _price_moved(item, batch, created=False):
            names.append(item.name)
    for text in made.get("contacts", []):
        contact = db.session.scalar(
            scoped(Contact, company_id).where(Contact.id == uuid.UUID(text))
        )
        if contact is None:
            continue
        used = db.session.scalar(
            select(
                exists().where(
                    LedgerEntry.company_id == company_id, LedgerEntry.contact_id == contact.id
                )
                | exists().where(
                    PurchaseOrder.company_id == company_id, PurchaseOrder.supplier_id == contact.id
                )
                | exists().where(
                    SupplierPrice.company_id == company_id, SupplierPrice.supplier_id == contact.id
                )
            )
        )
        if used or contact.status != "active":
            names.append(contact.name)
    # The stock itself is checked by the undo of the movements (what is used up cannot go)
    return names


def _price_moved(item: Item, batch: ImportBatch, *, created: bool) -> bool:
    """Is the price another one than the import made it?"""
    after = batch.made.get("after", {}).get(str(item.id))
    return after is not None and item.sale_price_minor != after
