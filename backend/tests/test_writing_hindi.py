"""S20-03: the card in Hindi, and before and after equal to the records."""

import uuid
from datetime import timedelta

import pytest
from studio import set_day
from till import TODAY

from app.core.writing_local import changes_for, words_for
from app.extensions import db
from app.models.company import Company
from app.packs.inventory.stock import stock_levels
from app.services.records import ledger
from app.services.talk import writing
from app.services.talk.writing import Thing
from shop import USER

YESTERDAY = TODAY - timedelta(days=1)


@pytest.fixture(autouse=True)
def today(monkeypatch):
    set_day(monkeypatch, TODAY)


def cash(company_id):
    return ledger.totals(company_id).cash_minor


def look(company_id, kind, data):
    found = writing.look(company_id, Thing(kind, data))[1]
    return db.session.get(Company, company_id), found


def test_a_spent_card_says_it_in_hindi_with_the_same_numbers(shop):
    company, found = look(
        shop.company_id,
        "spent",
        {"amount_minor": 200_000, "what": "rent", "on": YESTERDAY.isoformat()},
    )

    hindi = words_for(company, found, "hi")

    assert "कल" in hindi and "rent" in hindi and "2,000" in hindi.replace("₹", "")
    assert "You spent" in found.sentence  # what the owner "saw" for the check stays English
    assert words_for(company, found, "en") is None


def test_before_and_after_of_cash_equal_the_records_after_saving(shop, owner_id):
    shop.stock(shop.candle, "20")
    ledger.record_income(
        shop.company_id, 90_000, category="sales", on=TODAY, description="Sold", actor=USER
    )
    company, found = look(
        shop.company_id, "spent", {"amount_minor": 20_000, "on": TODAY.isoformat()}
    )

    [change] = changes_for(company, found)
    writing.save(
        shop.company_id, uuid.uuid4(), [Thing("spent", found.data, {}, seen=found.sentence)],
        sentence=None, user_id=owner_id, actor=USER,
    )  # fmt: skip
    after = cash(shop.company_id)

    assert change["what"] == "cash"
    assert change["before"].replace(",", "").endswith("900")
    assert change["after"].replace(",", "").endswith(str(after // 100))


def test_a_sold_card_shows_stock_before_and_after_and_it_is_what_stock_becomes(shop, owner_id):
    shop.stock(shop.candle, "20")
    data = {"items": [{"name": "Rose candle", "quantity": "3", "total_minor": 45_000}]}
    company, found = look(shop.company_id, "sold", data)
    assert found.ready, found.problems

    changes = changes_for(company, found)
    stock = next(each for each in changes if each["what"] == "stock")
    writing.save(
        shop.company_id, uuid.uuid4(), [Thing("sold", data, {}, seen=found.sentence)],
        sentence=None, user_id=owner_id, actor=USER,
    )  # fmt: skip
    db.session.flush()

    left = stock_levels(shop.company_id)[shop.candle]
    assert stock["before"].startswith("20") and stock["after"].startswith("17")
    assert str(left).startswith("17")
    assert any(each["what"] == "cash" for each in changes)
    hindi = words_for(company, found, "hi")
    assert "बेचा" in hindi and "3" in hindi
