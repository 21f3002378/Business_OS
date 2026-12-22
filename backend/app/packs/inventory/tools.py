"""What an employee may look up about the stock. Reading only; no tool changes a record.

Supplier and customer names stay out of the answers (decision D27).
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.core.errors import NotFoundError
from app.core.quantities import plain
from app.engine.tools.registry import Tool
from app.extensions import db
from app.packs.inventory.insights import USAGE_WINDOW_DAYS
from app.packs.inventory.models import StockMovement
from app.packs.inventory.position import ItemPosition, stock_position
from app.packs.inventory.stock import still_counts
from app.services.company.companies import get_company, today_in

PACK = "inventory"


class ItemName(BaseModel):
    model_config = ConfigDict(extra="forbid")

    item: str = Field(min_length=1, max_length=130, description="The item's exact name")


def describe_item(item: ItemPosition) -> dict[str, Any]:
    about = {
        "item": item.name,
        "left": f"{plain(item.on_hand)} {item.unit}",
        "lasts_days": item.days_left,
        "reorder_level_days": item.reorder_days,
    }
    if item.on_order:
        about["already_on_order"] = f"{plain(item.on_order.quantity)} {item.unit}"
        if item.on_order.expected_on:
            about["expected_on"] = item.on_order.expected_on.isoformat()
    else:
        about["already_on_order"] = "nothing"
    return about


def items_to_reorder(company_id: uuid.UUID, _: Any) -> dict[str, Any]:
    position = stock_position(get_company(company_id))
    return {
        "to_reorder": [describe_item(item) for item in position.low],
        "enough": [describe_item(item) for item in position.fine],
    }


def what_can_be_made(company_id: uuid.UUID, _: Any) -> dict[str, Any]:
    position = stock_position(get_company(company_id))
    return {
        "products": [
            {
                "product": product.name,
                "can_still_make": f"{product.quantity} {product.unit}",
                "stopped_by": list(product.limited_by),
            }
            for product in position.products
        ],
        "note": "Each number is for that product alone. They share materials, so never add them.",
    }


def recent_use(company_id: uuid.UUID, arguments: ItemName) -> dict[str, Any]:
    company = get_company(company_id)
    wanted = arguments.item.strip().casefold()
    position = stock_position(company)
    item = next((item for item in position.items if item.name.casefold() == wanted), None)
    if item is None:
        raise NotFoundError("There is no item with that name that has a reorder level.")
    today = today_in(company)
    weeks = []
    for back in range(USAGE_WINDOW_DAYS // 7):
        last = today - timedelta(days=7 * back)
        used = db.session.scalar(
            select(func.coalesce(-func.sum(StockMovement.quantity), 0)).where(
                StockMovement.company_id == company_id,
                StockMovement.item_id == item.item_id,
                StockMovement.reason.in_(("sale", "production")),
                StockMovement.quantity < 0,
                *still_counts(),
                StockMovement.moved_on.between(last - timedelta(days=6), last),
            )
        )
        weeks.append({"week_ending": last.isoformat(), "used": f"{plain(used)} {item.unit}"})
    return {**describe_item(item), "use_per_week": weeks}


TOOLS = (
    Tool(
        name="inv_items_to_reorder",
        description=(
            "Every stocked item with what is left, how many days it lasts and what is already "
            "on order, split into those that must be reordered and those that are enough."
        ),
        label="Looked up what has to be reordered",
        allows="See the stock of every item and what is on order",
        run=items_to_reorder,
        pack=PACK,
    ),
    Tool(
        name="inv_what_can_be_made",
        description=(
            "For every product with a recipe: how many can still be made from today's stock, "
            "and which material stops it."
        ),
        label="Looked up what can still be made",
        allows="See how many of each product can still be made",
        run=what_can_be_made,
        pack=PACK,
    ),
    Tool(
        name="inv_recent_use",
        description="How much of one item was used in each of the last four weeks.",
        label="Looked up how much of an item was used",
        allows="See how much of an item was used each week",
        run=recent_use,
        pack=PACK,
        arguments=ItemName,
    ),
)
