"""A tiny candle business for tests: two materials, two products, a supplier, a customer."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from app.core.history import Actor
from app.packs.inventory.items import Ingredient, create_item, record_supplier_price, set_recipe
from app.packs.inventory.stock import adjust_stock
from app.services.records.contacts import create_contact

USER = Actor(kind="user", id="1")
DAY = date(2026, 11, 2)


@dataclass(frozen=True)
class Shop:
    """Ids only, so a test can end the session and still use them."""

    company_id: uuid.UUID
    wax: uuid.UUID
    jar: uuid.UUID
    candle: uuid.UUID
    gift_box: uuid.UUID
    supplier: uuid.UUID
    customer: uuid.UUID
    market: uuid.UUID

    def stock(self, item_id: uuid.UUID, quantity: str, on: date = DAY) -> None:
        adjust_stock(self.company_id, item_id, quantity, note="Opening", on=on, actor=USER)


def build_shop(company_id: uuid.UUID) -> Shop:
    def contact(kind, name):
        return create_contact(company_id, kind=kind, name=name, actor=USER).id

    def item(kind, name, unit, **more):
        return create_item(company_id, kind=kind, name=name, unit=unit, actor=USER, **more).id

    wax = item("material", "Soy wax", "kg", reorder_days=14)
    jar = item("material", "Glass jar", "pcs", reorder_days=14)
    candle = item("product", "Rose candle", "pcs", sale_price_minor=45_000)
    gift_box = item("product", "Gift box", "pcs", sale_price_minor=120_000)
    # 180 g of wax per candle, while wax is stocked in kg
    recipe = [Ingredient(wax, 180, "g"), Ingredient(jar, 1)]
    set_recipe(company_id, candle, recipe, actor=USER)
    supplier = contact("supplier", "Deccan Wax")
    for item_id, price, minimum in ((wax, 18_000, "5"), (jar, 2_200, "24")):
        record_supplier_price(
            company_id,
            supplier_id=supplier,
            item_id=item_id,
            price_minor=price,
            lead_days=5,
            min_quantity=minimum,
            valid_from=date(2026, 6, 1),
            actor=USER,
        )
    return Shop(
        company_id,
        wax,
        jar,
        candle,
        gift_box,
        supplier,
        contact("customer", "Meera"),
        contact("partner", "Craft Bazaar Online"),
    )
