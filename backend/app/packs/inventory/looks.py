"""What the head of a company with goods may look at (S10-03)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.core.fact_check import FactBook, spoken_date
from app.core.insights import Row
from app.core.looks import Look, Nudge, Seen, Source, Urgent
from app.core.money import format_money
from app.core.names import Names
from app.core.periods import Period
from app.core.quantities import plain
from app.models.company import Company
from app.packs.inventory import compare
from app.packs.inventory.position import stock_position
from app.packs.inventory.units import UNITS
from app.services.company.companies import today_in

STOCK = Source("Stock", "/stock")
MOST_ITEMS = 25


def stock(company: Company, _: Period | None, names: Names) -> Seen:
    position = stock_position(company)
    items = []
    for item in position.items[:MOST_ITEMS]:
        row: dict[str, Any] = {
            "item": item.name,
            "in_stock": f"{plain(item.on_hand)} {item.unit}",
            "has_to_be_reordered": item.reorder,
        }
        if item.days_left is not None:
            row["days_it_lasts"] = item.days_left
        if item.reorder_days is not None:
            row["reorder_when_days_left_are"] = item.reorder_days
        if item.on_order:
            row["on_order"] = f"{plain(item.on_order.quantity)} {item.unit}"
            if item.on_order.expected_on:
                row["expected_on"] = spoken_date(item.on_order.expected_on)
        items.append(row)
    can_make = [
        {
            "product": product.name,
            "can_still_be_made": f"{plain(product.quantity)} {product.unit}",
            "then_this_is_used_up": list(product.limited_by),
        }
        for product in position.products[:MOST_ITEMS]
    ]
    facts = {
        "materials_and_goods": items,
        "products_that_can_still_be_made": can_make,
        "how_many_have_to_be_reordered": len(position.low),
    }

    def teach(book: FactBook) -> None:
        book.counts |= {len(position.low), len(position.items), len(position.products)}
        for item in position.items[:MOST_ITEMS]:
            about = book.about(item.name)
            about.amounts.add((Decimal(item.on_hand), item.unit))
            for days in (item.days_left, item.reorder_days):
                if days is not None:
                    about.days.add(Decimal(days))
            if item.on_order:
                about.amounts.add((Decimal(item.on_order.quantity), item.unit))
                if item.on_order.expected_on:
                    about.dates.add(item.on_order.expected_on)
        for product in position.products[:MOST_ITEMS]:
            book.about(product.name).amounts.add((Decimal(product.quantity), product.unit))

    enough = bool(position.items or position.products)
    return Seen(facts if enough else {}, teach, (STOCK,), enough=enough, units=tuple(UNITS))


def sales(company: Company, _: Period | None, names: Names) -> Seen:
    today = today_in(company)
    found = {
        "best_sellers_last_30_days": compare.best_sellers(company, today),
        "not_sold_in_30_days": compare.slow_goods(company, today),
        "what_one_piece_earns_after_materials": compare.product_earns(company, today),
        "sales_by_channel_last_30_days": compare.sales_by_channel(company, today),
    }
    money = {key for key in found if key != "not_sold_in_30_days"}

    def shown(key: str, row: Row) -> dict[str, Any]:
        value: Any = format_money(row.value, company.currency) if key in money else row.value
        out = {"name": row.name, "value": value}
        if row.before is not None:
            out["in_the_30_days_before"] = format_money(row.before, company.currency)
        if row.note:
            out["note"] = row.note
        return out

    facts = {
        key: [shown(key, row) for row in result.rows] or result.why_not
        for key, result in found.items()
    }
    # A channel is the owner's own word; translated, its total could not be checked
    facts["how_to_write_names"] = "exactly as written here, in every language"

    def teach(book: FactBook) -> None:
        book.general.days.add(Decimal(compare.WINDOW))
        # "The best of the four products"
        book.counts |= {len(result.rows) for result in found.values()}
        for key, result in found.items():
            if result.why_not:
                book.learn(result.why_not, year=today.year)
            for row in result.rows:
                about = book.about(row.name)
                if key in money:
                    about.money_minor |= {row.value, *([row.before] if row.before else [])}
                if row.note:
                    book.learn(f"{row.note}", year=today.year, about=row.name)
                    for unit in UNITS:
                        if row.note.split(" ")[1:2] == [unit]:
                            about.amounts.add((Decimal(row.note.split(" ")[0]), unit))
                            if key == "not_sold_in_30_days":
                                about.amounts.add((Decimal(row.value), unit))

    enough = any(result.rows for result in found.values())
    return Seen(facts, teach, (STOCK,), enough=enough, units=tuple(UNITS))


def running_out(company: Company) -> Nudge | None:
    """Stock that ends before new supplies can come, with nothing on the way."""
    position = stock_position(company)
    for item in position.low:
        if item.on_order is None:
            left = f"{plain(item.on_hand)} {item.unit}"
            return Nudge("goods", {"item": item.name, "left": left}, STOCK)
    return None


URGENT = (Urgent("goods", 30, running_out, pack="inventory"),)

LOOKS = (
    Look(
        "stock",
        "Looks at the stock",
        "what is in stock, what runs out, what to reorder, what can be made",
        stock,
        pack="inventory",
    ),
    Look(
        "sales",
        "Looks at what sells",
        "best or worst selling products, where sales come from, what a product earns",
        sales,
        pack="inventory",
    ),
)
