"""Items, recipes and supplier prices."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.pagination import Page, paginate
from app.core.quantities import plain
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.packs.inventory.models import ITEM_KINDS, Item, RecipeLine, SupplierPrice
from app.packs.inventory.units import Quantity, check_unit, to_item_unit
from app.services.company.companies import get_company, moment_on, origin_for
from app.services.records.contacts import get_contact_for_order


@dataclass(frozen=True)
class Ingredient:
    """One material in a recipe; ``unit`` may differ from the item's (180 g of a kg item)."""

    material_id: uuid.UUID
    quantity: Quantity
    unit: str | None = None


def create_item(
    company_id: uuid.UUID,
    *,
    kind: str,
    name: str,
    unit: str,
    actor: Actor,
    reorder_days: int | None = None,
    sale_price_minor: int | None = None,
) -> Item:
    name = name.strip()
    if kind not in ITEM_KINDS:
        raise ValidationFailedError(f"An item is one of: {', '.join(ITEM_KINDS)}.")
    if not name or len(name) > 120:
        raise ValidationFailedError("An item needs a name of at most 120 characters.")
    for value in (reorder_days, sale_price_minor):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            raise ValidationFailedError("Prices and days are whole numbers.")
        if value is not None and value < 0:
            raise ValidationFailedError("Prices and days cannot be below zero.")
    with transaction():
        company = get_company(company_id)
        item = Item(
            id=uuid.uuid4(),
            company_id=company.id,
            kind=kind,
            name=name,
            unit=check_unit(unit),
            reorder_days=reorder_days,
            sale_price_minor=sale_price_minor,
            status="active",
            data_origin=origin_for(company, actor),
        )
        db.session.add(item)
        db.session.flush()
        details = {"kind": kind, "name": name, "unit": unit}
        record(company_id, "inv.item_created", "inv_item", item.id, actor, details)
    return item


def set_recipe(
    company_id: uuid.UUID, product_id: uuid.UUID, ingredients: list[Ingredient], *, actor: Actor
) -> list[RecipeLine]:
    """Define what one unit of a product is made of. Changing a recipe comes later."""
    if not ingredients:
        raise ValidationFailedError("A recipe needs at least one material.")
    with transaction():
        product = get_item(company_id, product_id)
        if product.kind != "product":
            raise ValidationFailedError(f"{product.name} is a material, so it has no recipe.")
        if recipe_of(company_id, product_id):
            raise AppError(f"{product.name} already has a recipe.", code="has_recipe", status=409)
        origin = origin_for(get_company(company_id), actor)
        lines: list[RecipeLine] = []
        for ingredient in ingredients:
            material = get_item(company_id, ingredient.material_id)
            if material.kind != "material":
                raise ValidationFailedError(f"{material.name} is not a material.")
            quantity = to_item_unit(ingredient.quantity, material.unit, ingredient.unit)
            if quantity <= 0:
                raise ValidationFailedError("A recipe quantity must be more than zero.")
            if any(line.material_id == material.id for line in lines):
                raise ValidationFailedError(f"{material.name} is in the recipe twice.")
            lines.append(
                RecipeLine(
                    id=uuid.uuid4(),
                    company_id=company_id,
                    product_id=product.id,
                    material_id=material.id,
                    quantity=quantity,
                    data_origin=origin,
                )
            )
        db.session.add_all(lines)
        db.session.flush()
        details = {"materials": {str(line.material_id): plain(line.quantity) for line in lines}}
        record(company_id, "inv.recipe_set", "inv_item", product.id, actor, details)
    return lines


def recipe_of(company_id: uuid.UUID, product_id: uuid.UUID) -> list[RecipeLine]:
    query = scoped(RecipeLine, company_id).where(RecipeLine.product_id == product_id)
    return list(db.session.scalars(query))


def get_item(company_id: uuid.UUID, item_id: uuid.UUID) -> Item:
    item = db.session.scalar(scoped(Item, company_id).where(Item.id == item_id))
    if item is None:
        raise NotFoundError("We could not find that item.", code="item_not_found")
    return item


def list_items(
    company_id: uuid.UUID,
    *,
    kind: str | None = None,
    cursor: str | None = None,
    limit: int | None = None,
) -> Page:
    query = scoped(Item, company_id).where(Item.status == "active")
    if kind:
        query = query.where(Item.kind == kind)
    return paginate(query, [Item.name, Item.id], cursor=cursor, limit=limit)


def record_supplier_price(
    company_id: uuid.UUID,
    *,
    supplier_id: uuid.UUID,
    item_id: uuid.UUID,
    price_minor: int,
    lead_days: int,
    valid_from: date,
    actor: Actor,
    min_quantity: Quantity | None = None,
) -> SupplierPrice:
    """A supplier's price for one unit. Earlier prices stay, so a jump can be seen."""
    if isinstance(price_minor, bool) or not isinstance(price_minor, int) or price_minor <= 0:
        raise ValidationFailedError("A price must be a whole number of paise above zero.")
    if lead_days < 0:
        raise ValidationFailedError("A delivery time cannot be below zero days.")
    with transaction():
        company = get_company(company_id)
        supplier = get_contact_for_order(company_id, supplier_id, ("supplier",))
        item = get_item(company_id, item_id)
        minimum = None if min_quantity is None else to_item_unit(min_quantity, item.unit)
        if minimum is not None and minimum < 0:
            raise ValidationFailedError("A minimum quantity cannot be below zero.")
        previous = current_price(company_id, supplier_id, item_id, on=valid_from)
        price = SupplierPrice(
            id=uuid.uuid4(),
            company_id=company_id,
            supplier_id=supplier.id,
            item_id=item.id,
            price_minor=price_minor,
            lead_days=lead_days,
            min_quantity=minimum,
            valid_from=valid_from,
            data_origin=origin_for(company, actor),
        )
        db.session.add(price)
        db.session.flush()
        record(
            company_id,
            "inv.supplier_price_recorded",
            "inv_supplier_price",
            price.id,
            actor,
            {
                "supplier_id": supplier.id,
                "item_id": item.id,
                "price_minor": price_minor,
                "previous_price_minor": previous.price_minor if previous else None,
            },
            occurred_at=moment_on(company, valid_from),
        )
    return price


def current_price(
    company_id: uuid.UUID, supplier_id: uuid.UUID, item_id: uuid.UUID, *, on: date
) -> SupplierPrice | None:
    """The latest price valid on a day."""
    return db.session.scalar(
        scoped(SupplierPrice, company_id)
        .where(
            SupplierPrice.supplier_id == supplier_id,
            SupplierPrice.item_id == item_id,
            SupplierPrice.valid_from <= on,
        )
        .order_by(SupplierPrice.valid_from.desc(), SupplierPrice.seq.desc())
        .limit(1)
    )


def price_history(company_id: uuid.UUID, item_id: uuid.UUID) -> list[SupplierPrice]:
    """Every price for an item, oldest first."""
    query = (
        scoped(SupplierPrice, company_id)
        .where(SupplierPrice.item_id == item_id)
        .order_by(SupplierPrice.valid_from, SupplierPrice.seq)
    )
    return list(db.session.scalars(query))


def record(
    company_id: uuid.UUID,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    actor: Actor,
    details: dict[str, Any],
    **event: Any,
) -> None:
    """The audit row and the event of one pack change, under the same name."""
    audit(
        company_id,
        action,
        actor=actor,
        target_type=target_type,
        target_id=target_id,
        details=details,
    )
    emit_event(company_id, action, {"id": target_id, **details}, **event)


def quantities_text(quantities: dict[uuid.UUID, Decimal]) -> dict[str, str]:
    """Quantities for an audit row or event: text, so no precision is lost in JSON."""
    return {str(item_id): plain(quantity) for item_id, quantity in quantities.items()}
