"""Yes-or-no facts about the records of a company, for the first steps (sprint 12)."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select

from app.core.scope import scoped
from app.extensions import db
from app.packs.inventory.models import Item, SalesOrder


def priced(company_id: uuid.UUID) -> bool:
    count = select(func.count()).select_from(
        scoped(Item, company_id).where(Item.sale_price_minor > 0).subquery()
    )
    return (db.session.scalar(count) or 0) > 0


def sold(company_id: uuid.UUID) -> bool:
    count = select(func.count()).select_from(scoped(SalesOrder, company_id).subquery())
    return (db.session.scalar(count) or 0) > 0


FACTS = {"priced": priced, "sold": sold}
