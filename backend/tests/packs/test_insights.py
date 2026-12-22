"""S10-05 and S10-06: the numbers that fit a business, and a month or a quarter."""

from datetime import date, timedelta

import pytest

from app.core.periods import period_of
from app.packs.client_work.compare import open_jobs, quotes_won
from app.packs.inventory.compare import best_sellers, product_earns, sales_by_channel, slow_goods
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import create_sales_order, take_advance
from app.services.company.companies import get_company, today_in
from app.services.records import ledger
from app.services.talk.insights import insights_of, money_in_out
from app.services.talk.period_report import period_report
from conftest import login, make_company, make_staff, make_user
from shop import DAY, USER

TODAY = date(2026, 12, 15)


def sell(shop, item, quantity, on, channel="whatsapp"):
    return create_sales_order(
        shop.company_id,
        customer_id=shop.customer,
        channel=channel,
        lines=[Line(item, quantity)],
        on=on,
        actor=USER,
    )


@pytest.fixture
def busy(shop):
    """Stock on the shelf since October and five sales of candles in December."""
    shop.stock(shop.candle, "100", date(2026, 10, 1))
    shop.stock(shop.gift_box, "4", date(2026, 10, 1))
    for day in range(1, 6):
        sell(shop, shop.candle, 2, date(2026, 12, day), "whatsapp" if day < 4 else "website")
    return shop


def test_four_sales_are_too_little_to_say_what_sells(shop):
    shop.stock(shop.candle, "100", date(2026, 10, 1))
    for day in range(1, 5):
        sell(shop, shop.candle, 1, date(2026, 12, day))

    found = best_sellers(get_company(shop.company_id), TODAY)

    assert (found.enough, found.rows) == (False, ())
    assert found.why_not == "Only 4 sales in 30 days. Too little to say."


def test_best_sellers_and_channels_are_added_up_from_the_orders(busy):
    company = get_company(busy.company_id)

    [best] = best_sellers(company, TODAY).rows
    channels = sales_by_channel(company, TODAY).rows

    assert (best.name, best.value, best.note) == ("Rose candle", 450_000, "10 pcs sold")
    # Nothing to compare with: the records do not reach back over the time before
    assert best.before is None
    assert [(row.name, row.value) for row in channels] == [
        ("whatsapp", 270_000),
        ("website", 180_000),
    ]


def test_the_time_before_is_compared_only_when_there_are_records_of_it(busy):
    sell(busy, busy.candle, 3, date(2026, 10, 5))

    [best] = best_sellers(get_company(busy.company_id), TODAY).rows

    assert best.before == 0


def test_slow_goods_are_in_stock_for_a_month_and_not_sold(busy):
    found = slow_goods(get_company(busy.company_id), TODAY)

    assert [(row.name, row.value, row.note) for row in found.rows] == [
        ("Gift box", 4, "4 pcs left")
    ]


def test_what_a_product_earns_is_its_price_less_the_materials(shop):
    found = product_earns(get_company(shop.company_id), TODAY)

    # 450 rupees, less 180 g of wax at 180 rupees a kg and a jar at 22 rupees
    [candle] = found.rows
    assert (candle.name, candle.value) == ("Rose candle", 45_000 - 3_240 - 2_200)
    assert candle.note == "sells for ₹450"


def earn(company_id, amount, on, category="sales"):
    ledger.record_income(
        company_id, amount, category=category, on=on, description="Sold", actor=USER
    )


def test_money_this_month_is_set_beside_the_same_days_of_last_month(company_id):
    company = get_company(company_id)
    earn(company_id, 10_000, date(2026, 11, 1))
    earn(company_id, 700, date(2026, 11, 15))
    earn(company_id, 99_000, date(2026, 11, 16))
    earn(company_id, 2_500, date(2026, 12, 3))

    came_in, went_out = money_in_out(company, TODAY).rows

    assert (came_in.value, came_in.before) == (2_500, 10_700)
    assert (went_out.value, went_out.before) == (0, 0)


def test_less_than_a_month_of_records_is_too_little(company_id):
    earn(company_id, 10_000, date(2026, 12, 1))

    found = money_in_out(get_company(company_id), TODAY)

    assert not found.enough and "30 days of records" in found.why_not


def test_a_template_names_its_numbers_and_an_unused_pack_is_left_out(app, ctx, owner_id):
    maker = get_company(make_company(app, owner_id, name="Maker"))
    firm = get_company(make_company(app, owner_id, name="Firm", template_key="service_firm"))

    assert [found.insight.key for found in insights_of(maker)] == [
        "best_sellers",
        "slow_goods",
        "product_earns",
        "sales_by_channel",
        "money_in_out",
        "late_payers",
    ]
    assert [found.insight.key for found in insights_of(firm)] == [
        "quotes_won",
        "open_jobs",
        "late_payers",
        "money_in_out",
    ]
    assert not quotes_won(firm, TODAY).enough
    assert open_jobs(firm, TODAY).why_not == "No job is open right now."


@pytest.mark.parametrize(
    ("kind", "back", "today", "expected"),
    [
        ("month", 0, TODAY, (date(2026, 12, 1), TODAY)),
        ("month", 1, TODAY, (date(2026, 11, 1), date(2026, 11, 30))),
        ("month", 1, date(2027, 1, 10), (date(2026, 12, 1), date(2026, 12, 31))),
        ("quarter", 0, TODAY, (date(2026, 10, 1), TODAY)),
        ("quarter", 1, TODAY, (date(2026, 7, 1), date(2026, 9, 30))),
        ("quarter", 4, date(2027, 2, 1), (date(2026, 1, 1), date(2026, 3, 31))),
    ],
)
def test_a_period_is_a_whole_month_or_quarter_and_this_one_ends_today(kind, back, today, expected):
    assert period_of(today, kind, back) == expected


def test_money_paid_ahead_and_the_owners_own_money_are_not_earnings(shop):
    company_id = shop.company_id
    earn(company_id, 500_000, date(2026, 10, 1), "owner_funds")
    shop.stock(shop.candle, "20", date(2026, 10, 1))
    earn(company_id, 30_000, date(2026, 11, 5))
    earn(company_id, 100_000, date(2026, 11, 6), "owner_funds")
    ledger.record_expense(
        company_id, 8_000, category="rent", on=date(2026, 11, 7), description="Rent", actor=USER
    )
    order = sell(shop, shop.candle, 2, DAY)
    take_advance(company_id, order.id, 20_000, on=date(2026, 11, 8), actor=USER)
    company = get_company(company_id)

    found = period_report(company, date(2026, 11, 1), date(2026, 11, 30))

    assert found.earned == {"sales": 30_000}
    assert found.spent == {"rent": 8_000}
    assert (found.left_over_minor, found.paid_ahead_minor, found.from_owner_minor) == (
        22_000,
        20_000,
        100_000,
    )
    assert (found.cash_start_minor, found.cash_end_minor) == (500_000, 642_000)
    # Every rupee of the change in cash is named
    assert found.cash_end_minor - found.cash_start_minor == (
        found.left_over_minor
        - found.from_held_minor
        + found.paid_ahead_minor
        - found.given_back_minor
        + found.from_owner_minor
    )
    assert found.held_minor == 20_000
    assert found.records_since == date(2026, 10, 1)


def test_money_held_counts_as_earned_when_the_work_is_done(shop):
    shop.stock(shop.candle, "20", date(2026, 10, 1))
    order = sell(shop, shop.candle, 2, date(2026, 10, 20))
    take_advance(shop.company_id, order.id, 90_000, on=date(2026, 10, 20), actor=USER)
    ledger.earn_advance(
        shop.company_id,
        90_000,
        contact_id=shop.customer,
        on=date(2026, 11, 9),
        description="Delivered",
        actor=USER,
    )
    company = get_company(shop.company_id)

    october = period_report(company, date(2026, 10, 1), date(2026, 10, 31))
    november = period_report(company, date(2026, 11, 1), date(2026, 11, 30))

    assert (october.earned_minor, october.paid_ahead_minor) == (0, 90_000)
    assert (november.earned_minor, november.from_held_minor) == (90_000, 90_000)
    assert november.cash_end_minor == november.cash_start_minor == 90_000


def test_the_owner_reads_both_and_nobody_else(app, owner_client, owner_id):
    company_id = make_company(app, owner_id)
    base = f"/api/v1/companies/{company_id}"

    insights = owner_client.get(f"{base}/insights").get_json()
    report = owner_client.get(f"{base}/report?kind=quarter&back=1").get_json()

    assert [each["key"] for each in insights["insights"]][0] == "best_sellers"
    assert insights["insights"][0]["enough"] is False
    with app.app_context():
        today = today_in(get_company(company_id))
    assert date.fromisoformat(report["end"]) < today - timedelta(days=0)
    assert (report["kind"], report["earned"], report["left_over_minor"]) == ("quarter", [], 0)

    stranger = app.test_client()
    make_user(app, "stranger@example.com")
    login(stranger, "stranger@example.com")
    for path in ("insights", "report"):
        assert stranger.get(f"{base}/{path}").status_code == 404

    make_staff(app, company_id)
    staff = app.test_client()
    login(staff, "staff@example.com")
    for path in ("insights", "report"):
        assert staff.get(f"{base}/{path}").status_code == 403
