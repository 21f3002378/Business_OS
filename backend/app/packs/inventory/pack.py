"""What the inventory pack adds to the product (the pack contract, app/core/packs.py)."""

from app.core.key_numbers import KeyNumber
from app.core.packs import Pack
from app.packs.inventory import insights
from app.packs.inventory.api import bp
from app.packs.inventory.position import STOCK_BELOW_THRESHOLD, STOCK_MOVED, notice_low_stock
from app.packs.inventory.report import STOCK_REPORT_KIND
from app.packs.inventory.stock import STOCK_RECEIPT
from app.packs.inventory.tools import TOOLS

PACK = Pack(
    key="inventory",
    version=1,
    blueprints=(bp,),
    key_numbers=(
        KeyNumber("stock_days_left", "Days of stock left", "days", insights.stock_days_left),
        KeyNumber("orders_this_week", "Orders this week", "count", insights.orders_this_week),
        KeyNumber(
            "open_purchase_orders",
            "Open purchase orders",
            "count",
            insights.open_purchase_orders,
        ),
    ),
    record_types=(STOCK_RECEIPT,),
    event_types=(STOCK_BELOW_THRESHOLD,),
    event_handlers={STOCK_MOVED: notice_low_stock},
    task_kinds=(STOCK_REPORT_KIND,),
    tools=TOOLS,
)
