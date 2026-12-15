"""Inventory pack tables, all prefixed ``inv_`` (design-v3 section 9).

They point at core rows (a purchase order has a supplier contact), never the other way
round. Stock is the sum of the movements; no table stores a stock level.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import CompanyScoped, check_enum, sequence_column

ITEM_KINDS = ("product", "material")
ITEM_STATUSES = ("active", "archived")
MOVEMENT_REASONS = ("sale", "purchase", "production", "adjustment")
PURCHASE_ORDER_STATUSES = ("ordered", "part_received", "received", "cancelled")
SALES_ORDER_STATUSES = ("confirmed", "delivered", "cancelled")

# Six decimals: one milligram when the unit is kg
QUANTITY = Numeric(18, 6)


class Item(CompanyScoped, db.Model):
    """Something that is stocked: a product for sale or a material to make it from."""

    __tablename__ = "inv_items"
    __table_args__ = (
        Index("ix_inv_items_company_id_name", "company_id", "name"),
        CheckConstraint("sale_price_minor >= 0", name="sale_price_not_negative"),
        CheckConstraint("reorder_days >= 0", name="reorder_days_not_negative"),
    )

    kind: Mapped[str] = mapped_column(check_enum("inv_item_kind", *ITEM_KINDS))
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Fixed once created: every quantity of this item is stored in this unit
    unit: Mapped[str] = mapped_column(String(8), nullable=False)
    # Order more when the stock lasts this many days or fewer
    reorder_days: Mapped[int | None] = mapped_column()
    sale_price_minor: Mapped[int | None] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(
        check_enum("inv_item_status", *ITEM_STATUSES),
        nullable=False,
        default="active",
        server_default="active",
    )


class RecipeLine(CompanyScoped, db.Model):
    """How much of one material goes into one product."""

    __tablename__ = "inv_recipe_lines"
    __table_args__ = (
        UniqueConstraint("product_id", "material_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inv_items.id"), nullable=False)
    material_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inv_items.id"), nullable=False, index=True
    )
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)


class StockMovement(CompanyScoped, db.Model):
    """Stock going in (+) or out (-). Append-only."""

    __tablename__ = "inv_stock_movements"
    __table_args__ = (
        CheckConstraint("quantity <> 0", name="quantity_not_zero"),
        Index("ix_inv_stock_movements_item_id_moved_on", "item_id", "moved_on", "seq"),
        Index("ix_inv_stock_movements_source", "company_id", "source_type", "source_id"),
    )

    seq: Mapped[int] = sequence_column()
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inv_items.id"), nullable=False)
    moved_on: Mapped[date] = mapped_column(Date, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)
    reason: Mapped[str] = mapped_column(check_enum("inv_movement_reason", *MOVEMENT_REASONS))
    note: Mapped[str | None] = mapped_column(String(200))
    source_type: Mapped[str | None] = mapped_column(String(64))
    source_id: Mapped[uuid.UUID | None] = mapped_column()
    # The movement that this one takes back (an undo); each can be taken back once
    undoes_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("inv_stock_movements.id"), unique=True
    )


class SupplierPrice(CompanyScoped, db.Model):
    """What a supplier asked for one unit from a day on. A new price adds a row."""

    __tablename__ = "inv_supplier_prices"
    __table_args__ = (
        CheckConstraint("price_minor > 0", name="price_positive"),
        Index("ix_inv_supplier_prices_lookup", "supplier_id", "item_id", "valid_from", "seq"),
    )

    seq: Mapped[int] = sequence_column()
    supplier_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inv_items.id"), nullable=False, index=True
    )
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    lead_days: Mapped[int] = mapped_column(nullable=False)
    min_quantity: Mapped[Decimal | None] = mapped_column(QUANTITY)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)


class PurchaseOrder(CompanyScoped, db.Model):
    __tablename__ = "inv_purchase_orders"
    __table_args__ = (
        Index("ix_inv_purchase_orders_company_id_ordered_on", "company_id", "ordered_on", "seq"),
    )

    seq: Mapped[int] = sequence_column()
    supplier_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(
        check_enum("inv_purchase_order_status", *PURCHASE_ORDER_STATUSES),
        nullable=False,
        default="ordered",
    )
    ordered_on: Mapped[date] = mapped_column(Date, nullable=False)
    expected_at: Mapped[date | None] = mapped_column(Date)
    total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)


class PurchaseOrderLine(CompanyScoped, db.Model):
    __tablename__ = "inv_purchase_order_lines"
    __table_args__ = (
        UniqueConstraint("order_id", "item_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("price_minor >= 0", name="price_not_negative"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("inv_purchase_orders.id"), nullable=False
    )
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inv_items.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    # The exact sum, when it is not quantity times price ("7 pieces for 100")
    total_minor: Mapped[int | None] = mapped_column(BigInteger)


class SalesOrder(CompanyScoped, db.Model):
    __tablename__ = "inv_sales_orders"
    __table_args__ = (
        Index("ix_inv_sales_orders_company_id_ordered_on", "company_id", "ordered_on", "seq"),
    )

    seq: Mapped[int] = sequence_column()
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    # Who pays: the customer, or a marketplace that collects the money for us
    payer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contacts.id"), nullable=False, index=True
    )
    channel: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        check_enum("inv_sales_order_status", *SALES_ORDER_STATUSES),
        nullable=False,
        default="confirmed",
    )
    ordered_on: Mapped[date] = mapped_column(Date, nullable=False)
    total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)


class SalesOrderLine(CompanyScoped, db.Model):
    __tablename__ = "inv_sales_order_lines"
    __table_args__ = (
        UniqueConstraint("order_id", "item_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("price_minor >= 0", name="price_not_negative"),
    )

    order_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inv_sales_orders.id"), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("inv_items.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)
    price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_minor: Mapped[int | None] = mapped_column(BigInteger)
