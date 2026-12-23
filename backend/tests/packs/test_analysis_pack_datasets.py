"""The datasets that the packs add (sprint 44, S44-03)."""

from datetime import date

import pandas as pd
from analysis_data import add_job

from app.engine.tools.analysis import datasets as sets
from app.extensions import db
from app.models.company import CompanyPack
from app.models.media import MediaFile
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import create_sales_order, deliver_sales_order
from app.packs.inventory.stock import adjust_stock, undo_movements
from app.services.records.ledger import Source
from shop import DAY, USER


def _order(shop, channel="whatsapp", lines=None, on=DAY):
    return create_sales_order(
        shop.company_id,
        customer_id=shop.customer,
        channel=channel,
        lines=lines or [Line(shop.candle, 2)],
        on=on,
        actor=USER,
    )


def test_sales_has_a_row_a_line_and_leaves_out_cancelled_orders(ctx, shop):
    shop.stock(shop.candle, "20")
    shop.stock(shop.gift_box, "20")
    _order(shop, lines=[Line(shop.candle, 2), Line(shop.gift_box, 1)])
    cancelled = _order(shop, channel="market")
    from app.packs.inventory.sales import cancel_sales_order

    cancel_sales_order(shop.company_id, cancelled.id, on=DAY, actor=USER)
    frame = sets.read_dataset(shop.company_id, "sales")
    assert sorted(frame["product"]) == ["Gift box", "Rose candle"]
    candle = frame[frame["product"] == "Rose candle"].iloc[0]
    assert candle["amount"] == 90_000 and candle["quantity"] == 2.0
    assert candle["customer"] == "Meera" and candle["channel"] == "whatsapp"


def test_stock_movements_and_their_undo_add_up(ctx, shop):
    shop.stock(shop.candle, "20")
    order = _order(shop)
    deliver_sales_order(shop.company_id, order.id, on=DAY, actor=USER)
    adjust_stock(shop.company_id, shop.candle, "-1", note="Broke", on=DAY, actor=USER)
    frame = sets.read_dataset(shop.company_id, "stock")
    assert frame[frame["item"] == "Rose candle"]["quantity"].sum() == 17.0
    undo_movements(shop.company_id, Source("inv_sales_order", order.id), actor=USER)
    frame = sets.read_dataset(shop.company_id, "stock")
    # The sale and its undo both stay, and they add up to zero
    assert frame[frame["item"] == "Rose candle"]["quantity"].sum() == 19.0
    assert len(frame[frame["reason"] == "Sold"]) == 2
    assert set(frame["reason"]) <= {"Sold", "Bought", "Made", "Counted again"}


def test_orders_stages_are_dates_or_empty(studio):
    company_id = studio.company_id
    add_job(
        company_id,
        asked=date(2026, 11, 1),
        delivered=date(2026, 11, 8),
        paid=date(2026, 11, 20),
    )
    add_job(company_id, client="Other", asked=date(2026, 11, 3), accepted=date(2026, 11, 5))
    frame = sets.read_dataset(company_id, "orders")
    first, second = frame.iloc[0], frame.iloc[1]
    assert first["asked"] == pd.Timestamp(2026, 11, 1)
    assert first["quoted"] == pd.Timestamp(2026, 11, 2)
    assert first["accepted"] == pd.Timestamp(2026, 11, 3)
    assert first["delivered"] == pd.Timestamp(2026, 11, 8)
    assert first["paid"] == pd.Timestamp(2026, 11, 20)
    assert pd.isna(second["delivered"]) and pd.isna(second["paid"])


def test_orders_paid_only_when_the_bills_are_settled(studio):
    company_id = studio.company_id
    add_job(company_id, asked=date(2026, 11, 1), delivered=date(2026, 11, 8))
    assert pd.isna(sets.read_dataset(company_id, "orders").iloc[0]["paid"])


def test_jobs_share_the_discount_and_the_hours_over_the_lines(studio):
    company_id = studio.company_id
    add_job(
        company_id,
        lines={"Logo": (1, 10_000_00), "Page": (3, 10_000_00)},
        asked=date(2026, 11, 1),
        delivered=date(2026, 11, 8),
        hours=8.0,
        discount=20,
    )
    frame = sets.read_dataset(company_id, "jobs")
    logo = frame[frame["service"] == "Logo"].iloc[0]
    page = frame[frame["service"] == "Page"].iloc[0]
    # 40,000 rupees before the discount, 32,000 after: a quarter and three quarters
    assert logo["amount"] == 8_000_00 and page["amount"] == 24_000_00
    assert logo["hours"] == 2.0 and page["hours"] == 6.0
    assert logo["days"] == 5.0  # accepted on the 3rd, first delivery on the 8th


def test_jobs_without_hours_or_delivery_have_empty_cells(studio):
    company_id = studio.company_id
    add_job(company_id, asked=date(2026, 11, 1))
    row = sets.read_dataset(company_id, "jobs").iloc[0]
    assert pd.isna(row["hours"]) and pd.isna(row["days"]) and pd.isna(row["rounds"])


def test_jobs_rounds_count_the_deliveries(studio):
    company_id = studio.company_id
    add_job(company_id, asked=date(2026, 11, 1), delivered=date(2026, 11, 8), rounds=3)
    assert sets.read_dataset(company_id, "jobs").iloc[0]["rounds"] == 3


def test_video_work_minutes_in_and_out(studio):
    company_id = studio.company_id
    db.session.add(
        CompanyPack(company_id=company_id, pack_key="video", version=1, data_origin="entered")
    )
    quote = add_job(company_id, asked=date(2026, 11, 1), delivered=date(2026, 11, 9))
    for role, seconds in (("main", 120), ("music", 300), ("extra", 60)):
        db.session.add(
            MediaFile(
                company_id=company_id,
                owner_type="order",
                owner_id=quote.enquiry_id,
                name=f"{role}.mp4",
                role=role,
                size=1,
                sha256="0" * 64,
                kind="video",
                duration=seconds,
            )
        )
    db.session.commit()
    row = sets.read_dataset(company_id, "video_work").iloc[0]
    assert row["minutes_in"] == 3.0  # the music is not footage
    assert row["minutes_out"] == 0.0
    assert row["days"] == 8
