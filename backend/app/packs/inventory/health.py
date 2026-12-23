"""The health of the stock, for the weekly look (S45-03): items at or under their reorder level,
and restock plans that wait for the owner; and the pieces of products sold in 90 days, a sign that
there is something to post about (S46-01). Counts only, how it stands now."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select

from app.extensions import db
from app.models.control import Approval
from app.models.work import Task
from app.packs.inventory.position import stock_position
from app.services.company.companies import get_company, today_in
from app.services.company.team_health import Signal, words

RESTOCK = "inv.restock"


def read(company_id: uuid.UUID, first: date, last: date) -> list[Signal]:
    company = get_company(company_id)
    if last < today_in(company):
        return []
    position = stock_position(company)
    found = []
    if position.items:
        found.append(Signal(None, "low_stock", len(position.low), len(position.items), days=0))
    waiting = db.session.scalar(
        select(func.count())
        .select_from(Approval)
        .join(Task, Task.id == Approval.task_id)
        .where(
            Approval.company_id == company_id,
            Approval.status == "pending",
            Task.type == RESTOCK,
        )
    )
    if waiting:
        found.append(Signal(None, "restock_waiting", int(waiting), days=0))
    found.append(_sold(company_id, last))
    return found


def _sold(company_id: uuid.UUID, last: date) -> Signal:
    """Pieces of products on sales orders of the last 90 days (as the sales dataset counts)."""
    from app.packs.inventory.posts_material import sold_since

    days = int(words()["records_days"])
    sold = sold_since(company_id, last - timedelta(days=days - 1))
    return Signal(None, "products_sold_90d", int(sum(sold.values())), days=0, value=days)


READERS = (read,)
