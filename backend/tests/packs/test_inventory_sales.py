"""S2-08: sales orders, advances, part payments and marketplace payouts."""

import uuid

import pytest
from sqlalchemy import func, select

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.extensions import db
from app.models import AuditEntry, Event, LedgerEntry
from app.packs.inventory.models import StockMovement
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import (
    cancel_sales_order,
    create_sales_order,
    deliver_sales_order,
    receive_order_payment,
    record_payout,
    take_advance,
)
from app.packs.inventory.stock import stock_levels
from app.services.records import ledger
from app.services.records.ledger import Totals
from conftest import make_company
from shop import DAY, USER

WHEN = {"on": DAY, "actor": USER}


def sell(shop, quantity=2, **more):
    details = {"channel": "whatsapp", "lines": [Line(shop.candle, quantity)]} | WHEN | more
    return create_sales_order(shop.company_id, customer_id=shop.customer, **details)


def count(model) -> int:
    return db.session.scalar(select(func.count()).select_from(model))


@pytest.fixture
def stocked(shop):
    shop.stock(shop.candle, "20")
    return shop


def test_an_order_alone_moves_neither_stock_nor_money(stocked):
    order = sell(stocked)

    assert (order.total_minor, order.payer_id) == (90_000, stocked.customer)
    assert ledger.totals(stocked.company_id) == Totals(0, 0, 0, 0)
    assert stock_levels(stocked.company_id)[stocked.candle] == 20


def test_half_paid_then_delivered_leaves_half_owed(stocked):
    order = sell(stocked)

    take_advance(stocked.company_id, order.id, 45_000, **WHEN)
    assert ledger.totals(stocked.company_id) == Totals(45_000, 45_000, 0, 0)

    deliver_sales_order(stocked.company_id, order.id, **WHEN)
    assert ledger.totals(stocked.company_id) == Totals(45_000, 0, 45_000, 0)
    assert stock_levels(stocked.company_id)[stocked.candle] == 18
    (balance,) = ledger.customer_balances(stocked.company_id)
    assert (balance.name, balance.owed_to_you_minor) == ("Meera", 45_000)

    receive_order_payment(stocked.company_id, order.id, amount_minor=20_000, **WHEN)
    receive_order_payment(stocked.company_id, order.id, **WHEN)
    assert ledger.totals(stocked.company_id) == Totals(90_000, 0, 0, 0)
    with pytest.raises(AppError, match="already paid"):
        receive_order_payment(stocked.company_id, order.id, **WHEN)


def test_full_payment_before_the_work_leaves_nothing_owed(stocked):
    order = sell(stocked)
    take_advance(stocked.company_id, order.id, 90_000, **WHEN)

    deliver_sales_order(stocked.company_id, order.id, **WHEN)

    assert ledger.totals(stocked.company_id) == Totals(90_000, 0, 0, 0)


def test_an_advance_cannot_exceed_the_order(stocked):
    order = sell(stocked)
    take_advance(stocked.company_id, order.id, 80_000, **WHEN)

    with pytest.raises(AppError, match="more than the order is worth"):
        take_advance(stocked.company_id, order.id, 10_001, **WHEN)

    assert ledger.totals(stocked.company_id).held_minor == 80_000


def test_cancelling_returns_the_advance(stocked):
    order = sell(stocked)
    take_advance(stocked.company_id, order.id, 45_000, **WHEN)

    cancel_sales_order(stocked.company_id, order.id, **WHEN)

    assert order.status == "cancelled"
    assert ledger.totals(stocked.company_id) == Totals(0, 0, 0, 0)
    with pytest.raises(AppError, match="is cancelled, not confirmed"):
        deliver_sales_order(stocked.company_id, order.id, **WHEN)


def test_a_marketplace_payout_shows_its_fee(stocked):
    """₹1,000 of orders, ₹150 kept: cash rises by ₹850 and the fee is its own entry."""
    orders = [
        sell(
            stocked,
            channel="craft_bazaar",
            payer_id=stocked.market,
            lines=[Line(stocked.candle, 1, price_minor=price)],
        )
        for price in (60_000, 40_000)
    ]
    for order in orders:
        deliver_sales_order(stocked.company_id, order.id, **WHEN)
    # The marketplace owes the money, not the buyer
    (balance,) = ledger.customer_balances(stocked.company_id)
    assert (balance.name, balance.owed_to_you_minor) == ("Craft Bazaar Online", 100_000)

    ids = [order.id for order in orders]
    record_payout(stocked.company_id, ids, fee_minor=15_000, reference="PAY-7", **WHEN)

    assert ledger.totals(stocked.company_id) == Totals(85_000, 0, 0, 0)
    fee = db.session.query(LedgerEntry).filter_by(category="platform_fees").one()
    assert (fee.kind, fee.amount_minor) == ("expense", 15_000)
    assert fee.attributes == {"reference": "PAY-7"}


def test_a_payout_is_all_or_nothing(stocked):
    mine = sell(stocked)
    theirs = sell(stocked, payer_id=stocked.market)
    for order in (mine, theirs):
        deliver_sales_order(stocked.company_id, order.id, **WHEN)

    with pytest.raises(ValidationFailedError, match="comes from one payer"):
        record_payout(stocked.company_id, [mine.id, theirs.id], fee_minor=0, **WHEN)
    with pytest.raises(ValidationFailedError, match="fee cannot be more"):
        record_payout(stocked.company_id, [theirs.id], fee_minor=90_001, **WHEN)
    for fee in (-1, 1.5):
        with pytest.raises(ValidationFailedError, match="whole number"):
            record_payout(stocked.company_id, [theirs.id], fee_minor=fee, **WHEN)

    assert ledger.totals(stocked.company_id) == Totals(0, 0, 180_000, 0)


def test_a_failed_delivery_leaves_no_trace(stocked, monkeypatch):
    """S2-04: stock, ledger, audit and events land together or not at all."""
    order = sell(stocked)
    take_advance(stocked.company_id, order.id, 45_000, **WHEN)
    models = (StockMovement, LedgerEntry, AuditEntry, Event)
    before = [count(model) for model in models]

    def power_cut(*args, **kwargs):
        raise RuntimeError("power cut")

    # The last ledger step of a delivery
    monkeypatch.setattr(ledger, "earn_advance", power_cut)
    with pytest.raises(RuntimeError, match="power cut"):
        deliver_sales_order(stocked.company_id, order.id, **WHEN)

    assert [count(model) for model in models] == before
    assert order.status == "confirmed"


def test_delivery_needs_enough_stock(stocked):
    order = sell(stocked, quantity=21)

    with pytest.raises(AppError, match="Only 20 pcs of Rose candle left"):
        deliver_sales_order(stocked.company_id, order.id, **WHEN)

    assert (order.status, ledger.totals(stocked.company_id).owed_to_you_minor) == ("confirmed", 0)


def test_orders_that_make_no_sense_are_refused(stocked):
    with pytest.raises(ValidationFailedError, match="not for sale"):
        sell(stocked, lines=[Line(stocked.wax, 1, price_minor=100)])
    with pytest.raises(ValidationFailedError, match="at least one line"):
        sell(stocked, lines=[])
    with pytest.raises(ValidationFailedError, match="worth more than zero"):
        sell(stocked, lines=[Line(stocked.candle, 1, price_minor=0)])
    with pytest.raises(ValidationFailedError, match="where the order came from"):
        sell(stocked, channel=" ")
    with pytest.raises(ValidationFailedError, match="is not a customer"):
        create_sales_order(
            stocked.company_id,
            customer_id=stocked.supplier,
            lines=[Line(stocked.candle, 1)],
            channel="whatsapp",
            **WHEN,
        )


def test_steps_out_of_order_are_refused(stocked):
    order = sell(stocked)
    with pytest.raises(AppError, match="is confirmed, not delivered"):
        receive_order_payment(stocked.company_id, order.id, **WHEN)

    deliver_sales_order(stocked.company_id, order.id, **WHEN)
    for step in (deliver_sales_order, cancel_sales_order):
        with pytest.raises(AppError, match="is delivered, not confirmed"):
            step(stocked.company_id, order.id, **WHEN)
    with pytest.raises(AppError, match="is delivered, not confirmed"):
        take_advance(stocked.company_id, order.id, 1, **WHEN)


def test_another_companys_order_is_not_found(app, stocked, owner_id):
    other = make_company(app, owner_id, name="Other")
    order = sell(stocked)

    for company_id, order_id in ((other, order.id), (stocked.company_id, uuid.uuid4())):
        with pytest.raises(NotFoundError):
            deliver_sales_order(company_id, order_id, **WHEN)
