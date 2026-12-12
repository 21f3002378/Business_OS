"""API shapes of the inventory pack. Quantities are text, so no precision is lost."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.api.schemas import PageIn
from app.packs.inventory.models import ITEM_KINDS, PURCHASE_ORDER_STATUSES, SALES_ORDER_STATUSES


class ItemListIn(PageIn):
    kind: Literal[ITEM_KINDS] | None = None


class PurchaseOrderListIn(PageIn):
    status: Literal[PURCHASE_ORDER_STATUSES] | None = None


class SalesOrderListIn(PageIn):
    status: Literal[SALES_ORDER_STATUSES] | None = None


class ItemOut(BaseModel):
    id: uuid.UUID
    kind: Literal[ITEM_KINDS]
    name: str
    unit: str
    on_hand: str = Field(description="Stock now, in the item's unit")
    days_left: int | None = Field(description="Null when the item was not used in four weeks")
    reorder: bool = Field(description="The stock lasts no longer than its reorder days")
    reorder_days: int | None
    sale_price_minor: int | None


class ItemListOut(BaseModel):
    items: list[ItemOut]
    next_cursor: str | None


class MovementOut(BaseModel):
    id: uuid.UUID
    moved_on: date
    quantity: str = Field(description="Signed: in is positive, out is negative")
    reason: Literal["sale", "purchase", "production", "adjustment"]
    note: str | None


class MovementListOut(BaseModel):
    movements: list[MovementOut]
    next_cursor: str | None


class OrderLineOut(BaseModel):
    item_id: uuid.UUID
    item_name: str
    quantity: str
    unit: str
    price_minor: int


class PurchaseOrderOut(BaseModel):
    id: uuid.UUID
    supplier_id: uuid.UUID
    supplier_name: str
    status: Literal[PURCHASE_ORDER_STATUSES]
    ordered_on: date
    expected_at: date | None
    total_minor: int
    unpaid_minor: int
    lines: list[OrderLineOut]


class PurchaseOrderListOut(BaseModel):
    purchase_orders: list[PurchaseOrderOut]
    next_cursor: str | None


class SalesOrderOut(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    customer_name: str
    payer_name: str
    channel: str
    status: Literal[SALES_ORDER_STATUSES]
    ordered_on: date
    total_minor: int
    unpaid_minor: int = Field(description="Owed after delivery; zero before it")
    lines: list[OrderLineOut]


class SalesOrderListOut(BaseModel):
    sales_orders: list[SalesOrderOut]
    next_cursor: str | None
