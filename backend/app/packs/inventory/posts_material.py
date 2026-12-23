"""Products the social media team may post (S46-04, D288): active products with at least one
photo and stock above zero, with the pieces sold lately and the owner's "About this product" line.
Counts only: no price, no customer, no amount (the price is a fact for a post only when the owner
ticks "Show the price", S46-08)."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.core.errors import NotFoundError
from app.core.scope import scoped
from app.extensions import db
from app.models.media import MediaFile
from app.packs.inventory.models import Item, SalesOrder, SalesOrderLine
from app.packs.inventory.stock import stock_levels
from app.packs.social.readers import ABOUT, ITEM, Material, shape_of_probe


def sold_since(company_id: uuid.UUID, since: date) -> dict[uuid.UUID, Decimal]:
    """Pieces of each item on sales orders since the day, as the sales dataset counts them."""
    return {
        item_id: quantity
        for item_id, quantity in db.session.execute(
            select(SalesOrderLine.item_id, func.sum(SalesOrderLine.quantity))
            .join(SalesOrder, SalesOrder.id == SalesOrderLine.order_id)
            .where(
                SalesOrder.company_id == company_id,
                SalesOrder.status != "cancelled",
                SalesOrder.ordered_on >= since,
            )
            .group_by(SalesOrderLine.item_id)
        )
    }


def photos_of(company_id: uuid.UUID, item_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[MediaFile]]:
    found: dict[uuid.UUID, list[MediaFile]] = {}
    for media in db.session.scalars(
        select(MediaFile)
        .where(
            MediaFile.company_id == company_id,
            MediaFile.owner_type == ITEM,
            MediaFile.owner_id.in_(item_ids or [uuid.uuid4()]),
            MediaFile.kind == "picture",
            MediaFile.state == "ready",
        )
        .order_by(MediaFile.created_at)
    ):
        found.setdefault(media.owner_id, []).append(media)
    return found


def products(company_id: uuid.UUID, today: date, days: Mapping[str, int]) -> list[Material]:
    """Every active product with its photos, stock and pieces sold; ``may_post`` only for those
    with a photo and stock above zero."""
    items = list(
        db.session.scalars(
            scoped(Item, company_id)
            .where(Item.kind == "product", Item.status == "active")
            .order_by(Item.name)
        )
    )
    photos = photos_of(company_id, [item.id for item in items])
    stock = stock_levels(company_id)
    sold = sold_since(company_id, today - timedelta(days=int(days.get("sold", 30)) - 1))
    found = []
    for item in items:
        pictures = photos.get(item.id, [])
        in_stock = stock.get(item.id, Decimal(0)) > 0
        found.append(
            Material(
                type="item",
                id=str(item.id),
                kind="photo",
                title=" ".join(item.name.split()),
                about=" ".join(str((item.attributes or {}).get(ABOUT) or "").split()),
                shape=shape_of_probe(pictures[0].probe) if pictures else None,
                file_ids=[str(each.id) for each in pictures],
                sold=int(sold.get(item.id, Decimal(0))),
                may_post=bool(pictures) and in_stock,
                finished_on=item.created_at.date() if item.created_at else None,
            )
        )
    return found


def product_of(company_id: uuid.UUID, item_id: uuid.UUID) -> Item | None:
    """An active product of this company, or None."""
    return db.session.scalar(
        scoped(Item, company_id).where(
            Item.id == item_id, Item.kind == "product", Item.status == "active"
        )
    )


def check_photo_owner(company_id: uuid.UUID, item_id: uuid.UUID, role: str) -> None:
    """Photos of a product: only the owner, only an active product of this company. Anything
    else answers as if the product did not exist (D292)."""
    if role != "owner" or product_of(company_id, item_id) is None:
        raise NotFoundError("We could not find that product.", code="product_not_found")


def photo_still_needed(media: MediaFile) -> bool:
    """A product's photo stays while the product is for sale: the daily clean-up leaves it."""
    return product_of(media.company_id, media.owner_id) is not None


def price_text(company_id: uuid.UUID, item_id: uuid.UUID) -> str | None:
    """The sale price of an active product as the owner reads it, for a post whose owner ticked
    "Show the price" (S46-08); None when it has none."""
    from app.core.money import format_money
    from app.services.company.companies import get_company

    item = product_of(company_id, item_id)
    if item is None or item.sale_price_minor is None:
        return None
    return format_money(int(item.sale_price_minor), get_company(company_id).currency)
