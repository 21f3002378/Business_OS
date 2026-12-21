"""S2-07: purchase orders, from promise to payment."""

from datetime import date
from decimal import Decimal

import pytest

from app.core.errors import AppError, ValidationFailedError
from app.extensions import db
from app.models import Company
from app.packs.inventory.items import current_price, price_history
from app.packs.inventory.models import StockMovement
from app.packs.inventory.orders import Line
from app.packs.inventory.purchasing import (
    cancel_purchase_order,
    outstanding_quantities,
    pay_purchase_order,
    place_purchase_order,
    receive_purchase_order,
)
from app.packs.inventory.stock import stock_levels
from app.services.records import ledger
from app.services.records.contacts import set_contact_status
from app.services.records.ledger import Totals
from shop import DAY, USER

WHEN = {"on": DAY, "actor": USER}


def place(shop, *lines):
    return place_purchase_order(
        shop.company_id,
        supplier_id=shop.supplier,
        lines=list(lines) or [Line(shop.jar, 100)],
        **WHEN,
    )


def receive(shop, order, **more):
    return receive_purchase_order(shop.company_id, order.id, **WHEN, **more)


def pay(shop, order, amount_minor=None):
    return pay_purchase_order(shop.company_id, order.id, amount_minor=amount_minor, **WHEN)


def test_placing_an_order_promises_money_but_spends_none(shop):
    order = place(shop, Line(shop.jar, 100), Line(shop.wax, "7.5"))

    # 100 x ₹22 + 7.5 kg x ₹180
    assert order.total_minor == 220_000 + 135_000
    assert order.expected_at == date(2026, 11, 7)
    assert ledger.totals(shop.company_id) == Totals(0, 0, 0, 355_000)
    assert stock_levels(shop.company_id) == {}


def test_a_short_delivery_keeps_the_rest_open(shop):
    order = place(shop)

    receive(shop, order, quantities={shop.jar: 60})

    assert order.status == "part_received"
    assert stock_levels(shop.company_id)[shop.jar] == 60
    assert outstanding_quantities(shop.company_id, order.id) == {shop.jar: Decimal(40)}

    receive(shop, order)
    assert order.status == "received"
    assert stock_levels(shop.company_id)[shop.jar] == 100
    with pytest.raises(AppError, match="Everything on this order has arrived"):
        receive(shop, order)


def test_an_order_is_complete_only_when_every_line_is(shop):
    order = place(shop, Line(shop.jar, 100), Line(shop.wax, 5))

    receive(shop, order, quantities={shop.jar: 100})

    assert order.status == "part_received"


@pytest.mark.parametrize(
    ("quantity", "message"), [(101, "Only 100 pcs"), (0, "more than zero"), (-5, "more than zero")]
)
def test_wrong_deliveries_are_refused(shop, quantity, message):
    order = place(shop)

    with pytest.raises(AppError, match=message):
        receive(shop, order, quantities={shop.jar: quantity})


def test_paying_in_parts_ends_the_promise(shop):
    ledger.record_income(
        shop.company_id, 1_000_000, category="owner_funds", description="Savings", **WHEN
    )
    order = place(shop)

    pay(shop, order, 70_000)
    assert ledger.totals(shop.company_id) == Totals(930_000, 0, 0, 150_000)

    pay(shop, order)
    assert ledger.totals(shop.company_id) == Totals(780_000, 0, 0, 0)
    with pytest.raises(AppError, match="already paid"):
        pay(shop, order)


def test_a_price_we_are_charged_joins_the_history(shop):
    place(shop, Line(shop.wax, 5, price_minor=23_000))

    history = [price.price_minor for price in price_history(shop.company_id, shop.wax)]
    assert history == [18_000, 23_000]
    latest = current_price(shop.company_id, shop.supplier, shop.wax, on=DAY)
    assert (latest.price_minor, latest.lead_days, latest.min_quantity) == (23_000, 5, 5)


def test_only_an_untouched_order_can_be_cancelled(shop):
    untouched, arrived, paid = place(shop), place(shop), place(shop)
    receive(shop, arrived, quantities={shop.jar: 1})
    pay(shop, paid, 1)

    cancel_purchase_order(shop.company_id, untouched.id, **WHEN)

    assert untouched.status == "cancelled"
    assert ledger.totals(shop.company_id).promised_minor == 220_000 + 219_999
    with pytest.raises(AppError, match="have arrived"):
        cancel_purchase_order(shop.company_id, arrived.id, **WHEN)
    with pytest.raises(AppError, match="already paid"):
        cancel_purchase_order(shop.company_id, paid.id, **WHEN)
    for use in (receive_purchase_order, pay_purchase_order, cancel_purchase_order):
        with pytest.raises(AppError, match="was cancelled"):
            use(shop.company_id, untouched.id, **WHEN)


def test_orders_respect_the_suppliers_minimum_and_status(shop):
    with pytest.raises(AppError, match="sells at least 5 kg of Soy wax"):
        place(shop, Line(shop.wax, "4.999"))
    with pytest.raises(ValidationFailedError, match="twice"):
        place(shop, Line(shop.wax, 5), Line(shop.wax, 6))
    with pytest.raises(ValidationFailedError, match="no price yet"):
        place(shop, Line(shop.candle, 1))

    set_contact_status(shop.company_id, shop.supplier, "paused", actor=USER)
    with pytest.raises(AppError, match="is paused"):
        place(shop)


def test_goods_already_ordered_still_arrive_from_a_paused_supplier(shop):
    order = place(shop)
    set_contact_status(shop.company_id, shop.supplier, "paused", actor=USER)

    receive(shop, order)

    assert order.status == "received"


def test_a_template_can_collect_lot_and_expiry_on_receipt(shop):
    """Decision D20: extra fields on the movement, no columns."""
    order = place(shop)
    with pytest.raises(ValidationFailedError, match="does not use this field"):
        receive(shop, order, extra={"lot_code": "A-17"})

    company = db.session.get(Company, shop.company_id)
    lot = {"key": "lot_code", "label": "Lot", "type": "text"}
    company.settings = company.settings | {"fields": {"stock_receipt": [lot]}}
    db.session.commit()
    receive(shop, order, extra={"lot_code": "A-17"})

    assert db.session.query(StockMovement).one().attributes == {"lot_code": "A-17"}
