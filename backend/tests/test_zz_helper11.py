"""Throw-away probes by helper11. DELETE BEFORE FINISHING."""

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from studio import set_day
from till import TODAY

from app.core.errors import AppError
from app.extensions import db
from app.packs.inventory.items import create_item
from app.packs.inventory.models import Item
from app.packs.inventory.reconcile import check_records
from app.packs.inventory.stock import stock_levels
from app.services import ledger, writing
from app.services.writing import Thing
from shop import USER

YESTERDAY = TODAY - timedelta(days=1)


@pytest.fixture(autouse=True)
def today(monkeypatch):
    set_day(monkeypatch, TODAY)


def bad(company_id):
    db.session.flush()
    return [c.name + ": " + "; ".join(c.problems) for c in check_records(company_id) if not c.ok]


def write(company_id, owner_id, kind, data, *, answers=None):
    card = writing.look(company_id, Thing(kind, data, answers or {}))[1]
    assert card.ready, (card.problems, [q.text for q in card.questions])
    rows, _ = writing.save(
        company_id, uuid.uuid4(), [Thing(kind, data, answers or {}, seen=card.sentence)],
        sentence=None, user_id=owner_id, actor=USER,
    )  # fmt: skip
    db.session.flush()
    return rows[0]


def undo(company_id, owner_id, row):
    done = writing.undo(company_id, row.id, "x", user_id=owner_id, actor=USER)
    db.session.flush()
    return done


def level(shop, item_id):
    return stock_levels(shop.company_id).get(item_id, Decimal(0))


# (5) wrong types -------------------------------------------------------------


def test_unit_as_list_in_bought(shop):
    data = {"items": [{"name": "Soy wax", "quantity": "1", "unit": ["kg"], "total_minor": 5}]}
    writing.look(shop.company_id, Thing("bought", data))


def test_unit_as_list_in_counted(shop):
    data = {"items": [{"name": "Soy wax", "quantity": "1", "unit": ["kg"]}]}
    writing.look(shop.company_id, Thing("counted", data))


def test_unit_as_dict_in_used(shop):
    data = {"items": [{"name": "Soy wax", "quantity": "1", "unit": {"a": 1}}]}
    writing.look(shop.company_id, Thing("used", data))


def test_superscript_amount(company_id):
    writing.look(company_id, Thing("spent", {"amount_minor": "²"}))


def test_huge_total_minor_bought(shop, owner_id):
    data = {"items": [{"name": "Soy wax", "quantity": "1", "unit": "kg", "total_minor": 10**19}]}
    write(shop.company_id, owner_id, "bought", data)


def test_huge_quantity_conversion(shop, owner_id):
    gitem = create_item(shop.company_id, kind="material", name="Dye", unit="g", actor=USER).id
    data = {"items": [{"item_id": str(gitem), "quantity": "99999999999", "unit": "kg",
                       "total_minor": 100}]}  # fmt: skip
    write(shop.company_id, owner_id, "bought", data)


def test_items_as_dict(shop):
    card = writing.look(shop.company_id, Thing("counted", {"items": {"a": 1}}))[1]
    assert not card.ready


def test_items_name_weird(shop):
    for name in ({"x": 1}, ["a"], 5, True, "   ", "\x00"):
        card = writing.look(
            shop.company_id, Thing("sold", {"items": [{"name": name, "quantity": "1",
                                                       "total_minor": 100}]})
        )[1]  # fmt: skip
        print(repr(name), card.ready, card.problems, card.notes)


def test_on_weird(company_id):
    for on in (20261213, ["2026-12-13"], {"a": 1}, "2026-W50-1", "2026-12-13 "):
        card = writing.look(company_id, Thing("spent", {"amount_minor": 100, "on": on}))[1]
        print(repr(on), card.ready, card.problems)


def test_nul_in_name_saved(shop, owner_id):
    data = {"items": [{"name": "Wa\x00x", "quantity": "1", "total_minor": 100}]}
    write(shop.company_id, owner_id, "bought", data)


def test_nul_in_spent(company_id, owner_id):
    write(company_id, owner_id, "spent", {"amount_minor": 100, "what": "te\x00a"})


# (1) money/stock --------------------------------------------------------------


def test_counted_on_a_past_day(shop, owner_id):
    c = shop.company_id
    shop.stock(shop.jar, "10", on=TODAY - timedelta(days=5))
    write(c, owner_id, "used", {"items": [{"name": "Glass jar", "quantity": "8"}],
                                "on": (TODAY - timedelta(days=2)).isoformat()})  # fmt: skip
    # the owner counted 10 on day -5, which is what the books said that day
    card = writing.look(c, Thing("counted", {"items": [{"name": "Glass jar", "quantity": "10"}],
                                             "on": (TODAY - timedelta(days=5)).isoformat()}))[1]
    print(card.notes)
    write(c, owner_id, "counted", {"items": [{"name": "Glass jar", "quantity": "10"}],
                                   "on": (TODAY - timedelta(days=5)).isoformat()})  # fmt: skip
    assert level(shop, shop.jar) == 2, level(shop, shop.jar)


def test_came_in_after_undo_finds_the_bill_again(shop, owner_id):
    c = shop.company_id
    bill = ledger.record_receivable(
        c, 50_000, contact_id=shop.customer, category="sales",
        on=TODAY - timedelta(days=3), description="Sale", actor=USER,
    )  # fmt: skip
    row = write(c, owner_id, "came_in", {"amount_minor": 50_000, "from": "Meera"})
    undo(c, owner_id, row)
    assert ledger.open_minor(c, bill.id) == 50_000
    opened = [e for e in ledger.open_entries(c, "receivable") if e.id == bill.id]
    card = writing.look(c, Thing("came_in", {"amount_minor": 50_000, "from": "Meera"}))[1]
    print(opened, card.notes, card.data)
    assert card.data["pays"], "bill is not found again after undo"


def test_two_new_lines_same_name(shop, owner_id):
    c = shop.company_id
    data = {"items": [{"name": "Lavender", "quantity": "1", "unit": "kg", "total_minor": 100},
                      {"name": "Lavender", "quantity": "2", "unit": "kg", "total_minor": 200}]}
    card = writing.look(c, Thing("bought", data))[1]
    print(card.ready, card.problems, card.notes)
    write(c, owner_id, "bought", data)
    n = db.session.query(Item).filter_by(company_id=c, name="Lavender").count()
    assert n == 1, n


def test_counted_same_item_twice(shop, owner_id):
    c = shop.company_id
    data = {"items": [{"name": "Glass jar", "quantity": "5"}, {"name": "Glass jar",
                                                                "quantity": "8"}]}  # fmt: skip
    card = writing.look(c, Thing("counted", data))[1]
    print(card.ready, card.sentence, card.problems)
    assert not card.ready


def test_sold_material_by_id(shop, owner_id):
    c = shop.company_id
    shop.stock(shop.wax, "5")
    data = {"items": [{"item_id": str(shop.wax), "quantity": "1", "total_minor": 100}]}
    card = writing.look(c, Thing("sold", data))[1]
    print(card.ready, card.problems)
    assert not card.ready, "card is ready for selling a material"


def test_undo_sale_after_came_in_against_it(shop, owner_id):
    c = shop.company_id
    shop.stock(shop.candle, "20")
    sale = write(c, owner_id, "sold", {"customer": "Meera", "paid": False,
                                       "items": [{"name": "Rose candle", "quantity": "2"}]})  # fmt: skip
    came = write(c, owner_id, "came_in", {"amount_minor": 90_000, "from": "Meera"})
    assert ledger.totals(c).cash_minor == 90_000
    undo(c, owner_id, sale)
    print("cash after undoing sale", ledger.totals(c).cash_minor, bad(c))
    db.session.refresh(came)
    print("came_in undone?", came.undone_at)
    assert ledger.totals(c).cash_minor == 90_000, "the money that came in vanished"


def test_undo_purchase_with_part_payment_elsewhere(shop, owner_id):
    from app.packs.inventory.purchasing import pay_purchase_order
    from app.packs.inventory.models import PurchaseOrder

    c = shop.company_id
    row = write(c, owner_id, "bought", {"paid": False, "items": [
        {"name": "Soy wax", "quantity": "10", "unit": "kg", "total_minor": 150_000}]})  # fmt: skip
    order = db.session.query(PurchaseOrder).one()
    pay_purchase_order(c, order.id, on=TODAY, actor=USER, amount_minor=50_000)
    pay_purchase_order(c, order.id, on=TODAY, actor=USER, amount_minor=20_000)
    undo(c, owner_id, row)
    t = ledger.totals(c)
    assert (t.cash_minor, t.promised_minor) == (0, 0), t
    assert bad(c) == []


def test_undo_sale_with_partial_payments(shop, owner_id):
    from app.packs.inventory.models import SalesOrder
    from app.packs.inventory.sales import receive_order_payment

    c = shop.company_id
    row = write(c, owner_id, "sold", {"paid": False, "items": [
        {"name": "Rose candle", "quantity": "7", "total_minor": 10_000}]})  # fmt: skip
    order = db.session.query(SalesOrder).one()
    receive_order_payment(c, order.id, on=TODAY, actor=USER, amount_minor=3_333)
    undo(c, owner_id, row)
    undo(c, owner_id, row)
    t = ledger.totals(c)
    assert (t.cash_minor, t.owed_to_you_minor) == (0, 0), t
    assert bad(c) == []


def test_bought_sold_then_undo_purchase(shop, owner_id):
    c = shop.company_id
    b = write(c, owner_id, "bought", {"items": [
        {"name": "Rose candle", "quantity": "10", "total_minor": 1000}],
        "on": (TODAY - timedelta(days=3)).isoformat()})  # fmt: skip
    s = write(c, owner_id, "sold", {"items": [{"name": "Rose candle", "quantity": "4"}],
                                    "on": (TODAY - timedelta(days=1)).isoformat()})  # fmt: skip
    with pytest.raises(AppError):
        undo(c, owner_id, b)
    db.session.rollback()
    undo(c, owner_id, s)
    undo(c, owner_id, b)
    assert level(shop, shop.candle) == 0
    assert bad(c) == []


def test_grams_on_kg_item_with_exact_sum(shop, owner_id):
    c = shop.company_id
    shop.stock(shop.candle, "20")
    row = write(c, owner_id, "bought", {"items": [
        {"name": "Soy wax", "quantity": "500", "unit": "g", "total_minor": 9_001},
        {"name": "Glass jar", "quantity": "3", "total_minor": 100}]})  # fmt: skip
    assert level(shop, shop.wax) == Decimal("0.5")
    assert ledger.totals(c).cash_minor == -9_101
    assert bad(c) == []
    undo(c, owner_id, row)
    assert bad(c) == []
    assert ledger.totals(c).cash_minor == 0


def test_bought_rounding_price_history(shop, owner_id):
    from app.packs.inventory.items import price_history

    c = shop.company_id
    write(c, owner_id, "bought", {"seller": "Deccan Wax", "items": [
        {"name": "Glass jar", "quantity": "2", "total_minor": 5}]})  # fmt: skip
    hist = [(p.price_minor, p.valid_from) for p in price_history(c, shop.jar)]
    print(hist)


def test_made_undo_after_sold(shop, owner_id):
    c = shop.company_id
    shop.stock(shop.wax, "5")
    shop.stock(shop.jar, "10")
    m = write(c, owner_id, "made", {"items": [{"name": "Rose candle", "quantity": "10"}]})
    write(c, owner_id, "sold", {"items": [{"name": "Rose candle", "quantity": "3"}]})
    with pytest.raises(AppError):
        undo(c, owner_id, m)
    db.session.rollback()
    assert bad(c) == []


def test_used_found_then_undo(shop, owner_id):
    c = shop.company_id
    u = write(c, owner_id, "used", {"items": [{"name": "Soy wax", "quantity": "300",
                                               "unit": "g"}]})  # fmt: skip
    undo(c, owner_id, u)
    print("wax after", level(shop, shop.wax))
    assert bad(c) == []


def test_counted_new_then_undo(shop, owner_id):
    c = shop.company_id
    r = write(c, owner_id, "counted", {"items": [{"name": "Twine", "quantity": "3",
                                                  "unit": "kg"}]})  # fmt: skip
    undo(c, owner_id, r)
    assert bad(c) == []


def test_counted_zero_when_zero(shop, owner_id):
    c = shop.company_id
    card = writing.look(c, Thing("counted", {"items": [{"name": "Glass jar", "quantity": "0"}]}))[1]
    print("ready", card.ready, card.notes)
    if card.ready:
        with pytest.raises(AppError) as e:
            write(c, owner_id, "counted", {"items": [{"name": "Glass jar", "quantity": "0"}]})
        print(e.value.code, e.value.status)


def test_sixty_days_and_undo(shop, owner_id):
    c = shop.company_id
    on = (TODAY - timedelta(days=60)).isoformat()
    r = write(c, owner_id, "sold", {"items": [{"name": "Rose candle", "quantity": "3"}], "on": on})
    undo(c, owner_id, r)
    assert bad(c) == []


def test_came_in_rest_and_bill(shop, owner_id):
    c = shop.company_id
    ledger.record_receivable(
        c, 50_000, contact_id=shop.customer, category="sales",
        on=TODAY - timedelta(days=3), description="Sale", actor=USER,
    )  # fmt: skip
    r = write(c, owner_id, "came_in", {"amount_minor": 70_000, "from": "Meera"})
    undo(c, owner_id, r)
    t = ledger.totals(c)
    assert (t.cash_minor, t.owed_to_you_minor) == (0, 50_000)
    assert bad(c) == []


def test_came_in_pays_bill_dated_after_payment(shop, owner_id):
    c = shop.company_id
    ledger.record_receivable(
        c, 50_000, contact_id=shop.customer, category="sales",
        on=TODAY, description="Sale", actor=USER,
    )  # fmt: skip
    r = write(c, owner_id, "came_in", {"amount_minor": 50_000, "from": "Meera",
                                       "on": (TODAY - timedelta(days=20)).isoformat()})  # fmt: skip
    print(r.data)
    print(ledger.totals(c, until=TODAY - timedelta(days=1)))
