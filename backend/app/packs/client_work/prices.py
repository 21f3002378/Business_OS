"""The price list: the only place a quote takes its prices from (decision D70)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.scope import scoped
from app.core.transaction import transaction
from app.extensions import db
from app.packs.client_work.history import note
from app.packs.client_work.models import PRICE_ITEM_STATUSES, PriceItem
from app.services.company.companies import get_company, origin_for

PRICE_ITEM = "cw_price_item"
# Kabir reads all of them for every enquiry
MOST_ITEMS = 100
# One crore rupees. More is a slip of the finger
MOST_MINOR = 10_000_000_00


def add_price_item(
    company_id: uuid.UUID, *, name: str, unit: str, price_minor: int, actor: Actor
) -> PriceItem:
    values = _clean(name=name, unit=unit, price_minor=price_minor)
    with transaction():
        company = get_company(company_id)
        if len(price_list(company_id)) >= MOST_ITEMS:
            raise ValidationFailedError(f"A price list has at most {MOST_ITEMS} lines.")
        item = PriceItem(
            id=uuid.uuid4(),
            company_id=company_id,
            status="active",
            data_origin=origin_for(company, actor),
            **values,
        )
        _save(company_id, item)
        note(company_id, "cw.price_item_added", PRICE_ITEM, item.id, actor, values)
    return item


def change_price_item(
    company_id: uuid.UUID,
    item_id: uuid.UUID,
    *,
    actor: Actor,
    name: str | None = None,
    unit: str | None = None,
    price_minor: int | None = None,
    status: str | None = None,
) -> PriceItem:
    """Change a line, put it away or bring it back. Quotes that exist keep their prices."""
    if status is not None and status not in PRICE_ITEM_STATUSES:
        raise ValidationFailedError(f"A line is one of: {', '.join(PRICE_ITEM_STATUSES)}.")
    with transaction():
        item = db.session.scalar(
            scoped(PriceItem, company_id).where(PriceItem.id == item_id).with_for_update()
        )
        if item is None:
            raise NotFoundError("We could not find that line.", code="price_item_not_found")
        before = _values(item)
        wanted = {
            "name": item.name if name is None else name,
            "unit": item.unit if unit is None else unit,
            "price_minor": item.price_minor if price_minor is None else price_minor,
        }
        for field, value in _clean(**wanted).items():
            setattr(item, field, value)
        if status:
            item.status = status
        after = _values(item)
        if after != before:
            _save(company_id, item)
            details = {"before": before, "after": after}
            note(company_id, "cw.price_item_changed", PRICE_ITEM, item.id, actor, details)
    return item


def price_list(company_id: uuid.UUID, *, also_archived: bool = False) -> list[PriceItem]:
    query = scoped(PriceItem, company_id)
    if not also_archived:
        query = query.where(PriceItem.status == "active")
    return list(db.session.scalars(query.order_by(func.lower(PriceItem.name), PriceItem.id)))


def _values(item: PriceItem) -> dict:
    return {key: getattr(item, key) for key in ("name", "unit", "price_minor", "status")}


def _clean(*, name: str, unit: str, price_minor: int) -> dict:
    name, unit = " ".join(name.split()), " ".join(unit.split())
    for field, value, most in (("name", name, 80), ("unit", unit, 20)):
        if not value or len(value) > most:
            raise ValidationFailedError(
                f"A line needs a {field} of at most {most} characters.",
                fields=[{"field": field, "message": f"At most {most} characters."}],
            )
    if isinstance(price_minor, bool) or not isinstance(price_minor, int):
        raise ValidationFailedError("A price must be a whole number of paise.")
    if not 0 < price_minor <= MOST_MINOR:
        raise ValidationFailedError(
            "A price must be more than zero, and at most one crore.",
            fields=[{"field": "price_minor", "message": "Check this price."}],
        )
    return {"name": name, "unit": unit, "price_minor": price_minor}


def _save(company_id: uuid.UUID, item: PriceItem) -> None:
    """The name must be free. The database has the last word when two come at once."""
    taken = select(PriceItem.id).where(
        PriceItem.company_id == company_id,
        PriceItem.status == "active",
        PriceItem.id != item.id,
        func.lower(PriceItem.name) == item.name.lower(),
    )
    problem = AppError(f"{item.name} is in your price list already.", code="name_taken", status=409)
    with db.session.no_autoflush:
        if item.status == "active" and db.session.scalar(taken):
            raise problem
    try:
        with db.session.begin_nested():
            db.session.add(item)
            db.session.flush()
    except IntegrityError as error:
        raise problem from error
