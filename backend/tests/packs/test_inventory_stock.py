"""S2-06: units, items, recipes, prices and stock."""

import threading
from datetime import date
from decimal import Decimal

import pytest

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.quantities import line_total_minor, plain
from app.extensions import db
from app.models import AuditEntry
from app.packs.inventory.insights import stock_status
from app.packs.inventory.items import (
    Ingredient,
    create_item,
    current_price,
    get_item,
    price_history,
    record_supplier_price,
    set_recipe,
)
from app.packs.inventory.models import StockMovement
from app.packs.inventory.stock import adjust_stock, list_movements, make_product, stock_levels
from app.packs.inventory.units import to_item_unit
from app.services.records.contacts import set_contact_status
from conftest import make_company
from shop import DAY, USER

# --- Units ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("quantity", "given", "item_unit", "expected"),
    [
        (500, "g", "kg", "0.5"),
        ("0.1", "g", "kg", "0.0001"),
        ("2.5", "kg", "g", "2500"),
        (15, "ml", "l", "0.015"),
        (Decimal("3"), None, "pcs", "3"),
    ],
)
def test_units_convert_exactly(quantity, given, item_unit, expected):
    assert to_item_unit(quantity, item_unit, given) == Decimal(expected)


@pytest.mark.parametrize(
    ("quantity", "given", "item_unit", "message"),
    [
        (0.1, None, "kg", "never a float"),
        ("1.5", None, "pcs", "whole numbers"),
        (1, "ml", "kg", "cannot be converted"),
        (1, "lb", "kg", "unit is one of"),
        ("0.0001", "g", "kg", "measured exactly"),
        ("wax", None, "kg", "must be a number"),
        ("NaN", None, "kg", "too large"),
        (True, None, "pcs", "exact number"),
        (10**12, None, "kg", "too large"),
    ],
)
def test_quantities_that_cannot_be_stored_exactly_are_refused(quantity, given, item_unit, message):
    with pytest.raises(ValidationFailedError, match=message):
        to_item_unit(quantity, item_unit, given)


def test_quantities_read_plainly():
    quantities = ("5.000000", "0.180000", "1200", "0", "-3.50")

    assert [plain(Decimal(q)) for q in quantities] == ["5", "0.18", "1200", "0", "-3.5"]


def test_money_is_rounded_once_per_line_half_up():
    assert line_total_minor(Decimal("0.5"), 101) == 51
    assert line_total_minor(Decimal("0.333"), 100) == 33


# --- Movements --------------------------------------------------------------------------


def test_a_thousand_small_weights_add_up_exactly(shop):
    for _ in range(1000):
        db.session.add(
            StockMovement(
                company_id=shop.company_id,
                item_id=shop.wax,
                moved_on=DAY,
                quantity=to_item_unit("0.1", "kg", "g"),
                reason="adjustment",
            )
        )
    db.session.commit()

    assert stock_levels(shop.company_id)[shop.wax] == Decimal("0.1")


def test_making_candles_uses_exactly_their_recipe(shop):
    shop.stock(shop.wax, "5")
    shop.stock(shop.jar, "24")

    make_product(shop.company_id, shop.candle, 10, on=DAY, actor=USER)

    assert stock_levels(shop.company_id) == {
        shop.wax: Decimal("3.2"),
        shop.jar: Decimal("14"),
        shop.candle: Decimal("10"),
    }


def test_one_missing_material_stops_the_whole_batch(shop):
    shop.stock(shop.wax, "5")
    shop.stock(shop.jar, "9")

    with pytest.raises(AppError, match="Only 9 pcs of Glass jar left; 10 pcs needed"):
        make_product(shop.company_id, shop.candle, 10, on=DAY, actor=USER)

    assert stock_levels(shop.company_id) == {shop.wax: Decimal("5"), shop.jar: Decimal("9")}


def test_a_product_without_a_recipe_cannot_be_made(shop):
    with pytest.raises(AppError, match="no recipe yet"):
        make_product(shop.company_id, shop.gift_box, 1, on=DAY, actor=USER)


def test_stock_never_goes_below_zero(shop):
    shop.stock(shop.wax, "2")

    with pytest.raises(AppError, match="Only 2 kg of Soy wax left; 2.001 kg needed"):
        shop.stock(shop.wax, "-2.001")
    shop.stock(shop.wax, "-2")
    assert stock_levels(shop.company_id)[shop.wax] == 0


def test_a_backdated_change_may_not_break_a_later_day(shop):
    shop.stock(shop.wax, "5", on=date(2026, 11, 1))
    shop.stock(shop.wax, "-4", on=date(2026, 11, 10))
    shop.stock(shop.wax, "10", on=date(2026, 11, 20))

    # 5 kg were there on the 5th, but 4 of them are used on the 10th
    with pytest.raises(AppError, match="Only 1 kg"):
        shop.stock(shop.wax, "-2", on=date(2026, 11, 5))
    with pytest.raises(AppError, match="Only 0 kg"):
        shop.stock(shop.wax, "-1", on=date(2026, 10, 31))
    shop.stock(shop.wax, "-1", on=date(2026, 11, 5))


def test_a_change_needs_a_reason_and_an_amount(shop):
    with pytest.raises(ValidationFailedError, match="Say why"):
        adjust_stock(shop.company_id, shop.wax, "1", note=" ", on=DAY, actor=USER)
    with pytest.raises(ValidationFailedError, match="cannot be zero"):
        shop.stock(shop.wax, "0")


def test_two_people_taking_the_last_piece_at_once(app, shop):
    shop.stock(shop.candle, "1")
    db.session.remove()
    start, results = threading.Barrier(2), []

    def take():
        with app.app_context():
            start.wait()
            try:
                adjust_stock(shop.company_id, shop.candle, -1, note="Taken", on=DAY, actor=USER)
                results.append("taken")
            except AppError as error:
                results.append(error.code)
            finally:
                db.session.remove()

    threads = [threading.Thread(target=take) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["not_enough_stock", "taken"]
    assert stock_levels(shop.company_id)[shop.candle] == 0


def test_movements_are_listed_newest_first_and_belong_to_one_company(app, shop, owner_id):
    for day in (1, 2, 3):
        shop.stock(shop.wax, str(day), on=date(2026, 11, day))

    first = list_movements(shop.company_id, shop.wax, limit=2)
    rest = list_movements(shop.company_id, shop.wax, limit=2, cursor=first.next_cursor)

    assert [m.quantity for m in [*first.items, *rest.items]] == [3, 2, 1]
    assert rest.next_cursor is None
    other = make_company(app, owner_id, name="Other")
    with pytest.raises(NotFoundError):
        list_movements(other, shop.wax)
    with pytest.raises(NotFoundError):
        adjust_stock(other, shop.wax, 1, note="Not mine", on=DAY, actor=USER)


# --- Items, recipes and prices ------------------------------------------------------------


@pytest.mark.parametrize(
    "wrong",
    [
        {"kind": "service"},
        {"name": " "},
        {"unit": "lb"},
        {"sale_price_minor": -1},
        {"sale_price_minor": 10.5},
        {"reorder_days": -1},
    ],
)
def test_items_that_make_no_sense_are_refused(company_id, wrong):
    details = {"kind": "product", "name": "Candle", "unit": "pcs"} | wrong

    with pytest.raises(ValidationFailedError):
        create_item(company_id, actor=USER, **details)


def test_recipes_are_made_of_materials_once_each(shop):
    def recipe(product, *ingredients):
        set_recipe(shop.company_id, product, list(ingredients), actor=USER)

    with pytest.raises(ValidationFailedError, match="not a material"):
        recipe(shop.gift_box, Ingredient(shop.candle, 3))
    with pytest.raises(ValidationFailedError, match="twice"):
        recipe(shop.gift_box, Ingredient(shop.wax, 1), Ingredient(shop.wax, 2))
    with pytest.raises(ValidationFailedError, match="more than zero"):
        recipe(shop.gift_box, Ingredient(shop.wax, 0))
    with pytest.raises(ValidationFailedError, match="so it has no recipe"):
        recipe(shop.wax, Ingredient(shop.jar, 1))
    with pytest.raises(AppError, match="already has a recipe"):
        recipe(shop.candle, Ingredient(shop.wax, 1))


def test_a_new_price_keeps_the_old_one(shop):
    def price(amount, day):
        record_supplier_price(
            shop.company_id,
            supplier_id=shop.supplier,
            item_id=shop.wax,
            price_minor=amount,
            lead_days=5,
            valid_from=day,
            actor=USER,
        )

    price(21_000, date(2026, 10, 1))
    price(25_000, date(2026, 11, 1))

    def on(day):
        return current_price(shop.company_id, shop.supplier, shop.wax, on=day).price_minor

    history = [price.price_minor for price in price_history(shop.company_id, shop.wax)]
    assert history == [18_000, 21_000, 25_000]
    assert on(date(2026, 9, 30)) == 18_000
    assert on(date(2026, 10, 31)) == 21_000
    assert on(date(2026, 11, 1)) == 25_000
    assert current_price(shop.company_id, shop.supplier, shop.wax, on=date(2026, 5, 1)) is None
    last = (
        db.session.query(AuditEntry)
        .filter_by(action="inv.supplier_price_recorded")
        .order_by(AuditEntry.created_at.desc())
        .first()
    )
    assert last.details["previous_price_minor"] == 21_000


def test_a_paused_supplier_gives_no_new_prices(shop):
    set_contact_status(shop.company_id, shop.supplier, "paused", actor=USER)

    with pytest.raises(AppError, match="is paused"):
        record_supplier_price(
            shop.company_id,
            supplier_id=shop.supplier,
            item_id=shop.wax,
            price_minor=1,
            lead_days=1,
            valid_from=DAY,
            actor=USER,
        )


# --- How long stock lasts -------------------------------------------------------------------


def status_of(shop, item_id, on=DAY):
    return stock_status(shop.company_id, [get_item(shop.company_id, item_id)], on=on)[item_id]


def test_days_left_come_from_the_last_four_weeks(shop):
    shop.stock(shop.wax, "100", on=date(2026, 9, 1))
    shop.stock(shop.jar, "1000", on=date(2026, 9, 1))
    # 400 candles (72 kg) before the window and 50 (9 kg) inside it
    make_product(shop.company_id, shop.candle, 400, on=date(2026, 9, 2), actor=USER)
    make_product(shop.company_id, shop.candle, 50, on=date(2026, 11, 1), actor=USER)

    status = status_of(shop, shop.wax)

    # 100 - 72 - 9 = 19 kg left, 9 kg used in 28 days: 59.1 days
    assert (status.on_hand, status.days_left, status.reorder) == (19, 59, False)


def test_a_new_item_is_averaged_over_the_days_it_has_existed(shop):
    shop.stock(shop.wax, "20", on=date(2026, 11, 1))
    shop.stock(shop.wax, "0.2", on=DAY)
    shop.stock(shop.jar, "200", on=DAY)
    make_product(shop.company_id, shop.candle, 10, on=DAY, actor=USER)

    # 1.8 kg in 2 days is 0.9 kg a day; 18.4 kg left
    assert status_of(shop, shop.wax).days_left == 20


def test_low_stock_is_marked_for_reorder(shop):
    shop.stock(shop.wax, "20", on=date(2026, 10, 1))
    shop.stock(shop.jar, "200", on=date(2026, 10, 1))
    make_product(shop.company_id, shop.candle, 100, on=DAY, actor=USER)

    status = status_of(shop, shop.wax)

    # 2 kg left at 18 kg per 28 days is 3 days, below the 14 reorder days
    assert (status.days_left, status.reorder) == (3, True)


def test_unused_stock_has_no_days_left_and_an_empty_shelf_is_marked(shop):
    shop.stock(shop.wax, "3")

    unused, empty = status_of(shop, shop.wax), status_of(shop, shop.jar)

    assert (unused.days_left, unused.reorder) == (None, False)
    assert (empty.on_hand, empty.days_left, empty.reorder) == (0, None, True)
