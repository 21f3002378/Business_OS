"""Read-only API of the inventory pack (decision D23)."""

import uuid

from flask import Blueprint, g, request
from flask_security import auth_required
from spectree import Response
from sqlalchemy import select

from app.api.schemas import ErrorOut, PageIn
from app.api.spec import spec
from app.core.packs import pack_required
from app.core.scope import company_access, scoped
from app.extensions import db
from app.models.contact import Contact
from app.packs.inventory import items as items_service
from app.packs.inventory import purchasing, sales, stock
from app.packs.inventory.insights import stock_status
from app.packs.inventory.models import Item
from app.packs.inventory.schemas import (
    ItemListIn,
    ItemListOut,
    ItemOut,
    MovementListOut,
    MovementOut,
    OrderLineOut,
    PurchaseOrderListIn,
    PurchaseOrderListOut,
    PurchaseOrderOut,
    SalesOrderListIn,
    SalesOrderListOut,
    SalesOrderOut,
)
from app.packs.inventory.units import plain
from app.services import ledger
from app.services.companies import get_company, today_in

bp = Blueprint("inventory", __name__)
BASE = "/companies/<uuid:company_id>/inventory"
TAGS = ["Inventory"]


@bp.get(f"{BASE}/items")
@auth_required()
@company_access(role="staff")
@pack_required("inventory")
@spec.validate(query=ItemListIn, resp=Response(HTTP_200=ItemListOut, HTTP_404=ErrorOut), tags=TAGS)
def list_items(company_id):
    """Products and materials with their stock and how many days it lasts."""
    query: ItemListIn = request.context.query
    page = items_service.list_items(
        g.company_id, kind=query.kind, cursor=query.cursor, limit=query.limit
    )
    status = stock_status(g.company_id, page.items, on=today_in(get_company(g.company_id)))
    return ItemListOut(
        items=[
            ItemOut(
                id=item.id,
                kind=item.kind,
                name=item.name,
                unit=item.unit,
                on_hand=plain(status[item.id].on_hand),
                days_left=status[item.id].days_left,
                reorder=status[item.id].reorder,
                reorder_days=item.reorder_days,
                sale_price_minor=item.sale_price_minor,
            )
            for item in page.items
        ],
        next_cursor=page.next_cursor,
    )


@bp.get(f"{BASE}/items/<uuid:item_id>/movements")
@auth_required()
@company_access(role="staff")
@pack_required("inventory")
@spec.validate(query=PageIn, resp=Response(HTTP_200=MovementListOut, HTTP_404=ErrorOut), tags=TAGS)
def list_movements(company_id, item_id):
    """Every change in one item's stock, newest first."""
    query: PageIn = request.context.query
    page = stock.list_movements(g.company_id, item_id, cursor=query.cursor, limit=query.limit)
    return MovementListOut(
        movements=[
            MovementOut(
                id=movement.id,
                moved_on=movement.moved_on,
                quantity=plain(movement.quantity),
                reason=movement.reason,
                note=movement.note,
            )
            for movement in page.items
        ],
        next_cursor=page.next_cursor,
    )


@bp.get(f"{BASE}/purchase-orders")
@auth_required()
@company_access(role="staff")
@pack_required("inventory")
@spec.validate(
    query=PurchaseOrderListIn,
    resp=Response(HTTP_200=PurchaseOrderListOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_purchase_orders(company_id):
    """Orders to suppliers, newest first."""
    query: PurchaseOrderListIn = request.context.query
    page = purchasing.list_purchase_orders(
        g.company_id, status=query.status, cursor=query.cursor, limit=query.limit
    )
    ids = [order.id for order in page.items]
    names = _names({order.supplier_id for order in page.items})
    unpaid = ledger.open_by_source(g.company_id, "commitment", purchasing.PURCHASE_ORDER, ids)
    lines = _lines(purchasing.purchase_order_lines(g.company_id, ids))
    return PurchaseOrderListOut(
        purchase_orders=[
            PurchaseOrderOut(
                id=order.id,
                supplier_id=order.supplier_id,
                supplier_name=names[order.supplier_id],
                status=order.status,
                ordered_on=order.ordered_on,
                expected_at=order.expected_at,
                total_minor=order.total_minor,
                unpaid_minor=unpaid.get(order.id, 0),
                lines=lines.get(order.id, []),
            )
            for order in page.items
        ],
        next_cursor=page.next_cursor,
    )


@bp.get(f"{BASE}/sales-orders")
@auth_required()
@company_access(role="staff")
@pack_required("inventory")
@spec.validate(
    query=SalesOrderListIn,
    resp=Response(HTTP_200=SalesOrderListOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_sales_orders(company_id):
    """Orders from customers, newest first."""
    query: SalesOrderListIn = request.context.query
    page = sales.list_sales_orders(
        g.company_id, status=query.status, cursor=query.cursor, limit=query.limit
    )
    ids = [order.id for order in page.items]
    names = _names({i for order in page.items for i in (order.customer_id, order.payer_id)})
    unpaid = ledger.open_by_source(g.company_id, "receivable", sales.SALES_ORDER, ids)
    lines = _lines(sales.sales_order_lines(g.company_id, ids))
    return SalesOrderListOut(
        sales_orders=[
            SalesOrderOut(
                id=order.id,
                customer_id=order.customer_id,
                customer_name=names[order.customer_id],
                payer_name=names[order.payer_id],
                channel=order.channel,
                status=order.status,
                ordered_on=order.ordered_on,
                total_minor=order.total_minor,
                unpaid_minor=unpaid.get(order.id, 0),
                lines=lines.get(order.id, []),
            )
            for order in page.items
        ],
        next_cursor=page.next_cursor,
    )


def _names(contact_ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    rows = db.session.execute(
        select(Contact.id, Contact.name).where(
            Contact.company_id == g.company_id, Contact.id.in_(contact_ids)
        )
    )
    return {contact_id: name for contact_id, name in rows}


def _lines(order_lines: list) -> dict[uuid.UUID, list[OrderLineOut]]:
    """Lines per order, by item name."""
    wanted = {line.item_id for line in order_lines}
    found = {i.id: i for i in db.session.scalars(scoped(Item).where(Item.id.in_(wanted)))}
    grouped: dict[uuid.UUID, list[OrderLineOut]] = {}
    for line in sorted(order_lines, key=lambda line: found[line.item_id].name):
        item = found[line.item_id]
        grouped.setdefault(line.order_id, []).append(
            OrderLineOut(
                item_id=item.id,
                item_name=item.name,
                quantity=plain(line.quantity),
                unit=item.unit,
                price_minor=line.price_minor,
            )
        )
    return grouped
