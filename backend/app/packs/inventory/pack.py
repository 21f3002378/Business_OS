"""What the inventory pack adds to the product (the pack contract, app/engine/packs.py)."""

from app.core.key_numbers import KeyNumber
from app.engine.packs import Pack
from app.engine.tools.media import store
from app.packs.inventory import compare, insights, looks
from app.packs.inventory.api import bp
from app.packs.inventory.datasets import DATASETS
from app.packs.inventory.facts import FACTS
from app.packs.inventory.health import READERS as HEALTH_READERS
from app.packs.inventory.import_api import bp as import_bp
from app.packs.inventory.position import STOCK_BELOW_THRESHOLD, STOCK_MOVED, notice_low_stock
from app.packs.inventory.posts_material import (
    check_photo_owner,
    photo_still_needed,
    price_text,
    products,
)
from app.packs.inventory.procurement import RESTOCK_OPTIONS_TOOL, RESTOCK_PLAN_KIND
from app.packs.inventory.recommendation import RESTOCK_KIND
from app.packs.inventory.report import STOCK_REPORT_KIND
from app.packs.inventory.restock import ORDER_SUPPLIES_ACTION
from app.packs.inventory.stock import STOCK_RECEIPT
from app.packs.inventory.tools import TOOLS
from app.packs.inventory.writing import STOCK_KINDS
from app.packs.social.readers import ITEM, register_material_reader, register_price_reader

PACK = Pack(
    key="inventory",
    version=1,
    blueprints=(bp, import_bp),
    key_numbers=(
        KeyNumber(
            "stock_days_left", "Days of stock left", "days", insights.stock_days_left, "inventory"
        ),
        KeyNumber(
            "orders_this_week", "Orders this week", "count", insights.orders_this_week, "sales"
        ),
        KeyNumber(
            "open_purchase_orders",
            "Open purchase orders",
            "count",
            insights.open_purchase_orders,
            "procurement",
        ),
    ),
    record_types=(STOCK_RECEIPT,),
    event_types=(STOCK_BELOW_THRESHOLD,),
    event_handlers={STOCK_MOVED: notice_low_stock},
    task_kinds=(STOCK_REPORT_KIND, RESTOCK_PLAN_KIND, RESTOCK_KIND),
    tools=(*TOOLS, RESTOCK_OPTIONS_TOOL),
    actions=(ORDER_SUPPLIES_ACTION,),
    insights=compare.INSIGHTS,
    looks=looks.LOOKS,
    urgent=looks.URGENT,
    write_kinds=STOCK_KINDS,
    facts=FACTS,
    datasets=DATASETS,
    health=HEALTH_READERS,
)

# Products with photos for the social media team's plan, and the photos' own kind of owner in the
# media store: only the owner adds them, only to a product of this company (S46-04)
register_material_reader("inventory", products)
register_price_reader("inventory", price_text)
store.register_owner_type(ITEM, check_photo_owner)
store.register_keeper(ITEM, photo_still_needed)
