"""S15-06: goods, stock, sellers and prices come in from a table, and can be taken back."""

from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from studio import set_day

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models.contact import Contact
from app.models.history import AuditEntry
from app.models.imports import ImportBatch
from app.packs.inventory import bring_in as import_goods
from app.packs.inventory.bring_in import look_at, save, undo
from app.packs.inventory.models import Item, StockMovement
from app.packs.inventory.stock import level_on, move_stock
from conftest import make_company, make_user

ME = Actor(kind="user", id="1")
TODAY = date(2026, 12, 14)
GOODS = "Item\tUnit\tPrice\nLavender candle\tpcs\t₹450\nSoy wax\tkg\t\nJar\tNos\t30"


@pytest.fixture
def real(app, ctx, monkeypatch):
    company_id = make_company(app, make_user(app), is_sample=False)
    set_day(monkeypatch, TODAY)
    return company_id


def items(company_id, *where):
    query = select(Item).where(Item.company_id == company_id, *where).order_by(Item.name)
    return list(db.session.scalars(query))


def active(company_id):
    return {item.name: item for item in items(company_id, Item.status == "active")}


# --- Goods --------------------------------------------------------------------------------


def test_goods_are_understood_before_anything_is_saved(real):
    look = look_at(real, "goods", GOODS)

    assert look.problems == []
    assert [(each.name, each.unit, each.price_minor, each.action) for each in look.lines] == [
        ("Lavender candle", "pcs", 45000, "new"),
        ("Soy wax", "kg", None, "new"),
        ("Jar", "pcs", 3000, "new"),
    ]
    assert items(real) == []


def test_saving_makes_the_goods_and_a_batch(real):
    look, batch = save(real, "goods", GOODS, actor=ME)

    assert len(look.new) == 3
    assert active(real)["Lavender candle"].sale_price_minor == 45000
    assert active(real)["Jar"].data_origin == "imported"
    assert (batch.kind, batch.status, batch.summary) == ("goods", "saved", "3 goods")


def test_the_same_text_twice_gives_no_double_and_no_second_batch(real):
    save(real, "goods", GOODS, actor=ME)
    look, batch = save(real, "goods", GOODS, actor=ME)

    assert batch is None
    assert {each.action for each in look.lines} == {"same"}
    assert len(items(real)) == 3
    assert db.session.scalar(select(func.count()).select_from(ImportBatch)) == 1


def test_one_bad_line_saves_nothing(real):
    text = GOODS + "\nCandle box\tbox\t10"
    look = look_at(real, "goods", text)

    assert [problem.line for problem in look.problems] == [5]
    with pytest.raises(ValidationFailedError) as raised:
        save(real, "goods", text, actor=ME)
    assert "Line 5" in raised.value.message
    assert items(real) == []


def test_a_name_twice_in_the_table_is_a_problem(real):
    look = look_at(real, "goods", GOODS + "\nlavender candle\tpcs\t500")
    assert look.problems[0].line == 5
    assert "line 2" in look.problems[0].text


def test_no_import_in_a_sample_company(app, ctx):
    sample = make_company(app, make_user(app, "s@example.com"), is_sample=True)
    with pytest.raises(AppError) as raised:
        look_at(sample, "goods", GOODS)
    assert raised.value.code == "not_in_samples"


# --- Stock --------------------------------------------------------------------------------


def test_stock_needs_goods_first(real):
    look = look_at(real, "stock", "Name,Count\nJar,12")
    assert "Bring in the goods first" in look.problems[0].text


def test_stock_is_counted_once(real):
    save(real, "goods", GOODS, actor=ME)
    table = "Name\tCount\tDay\nJar\t12\t1/12/2026\nSoy wax\t2.5\t"
    look, batch = save(real, "stock", table, actor=ME)

    jar, wax = active(real)["Jar"], active(real)["Soy wax"]
    assert level_on(jar, TODAY) == Decimal(12)
    assert level_on(wax, TODAY) == Decimal("2.5")
    assert batch.made["stock"] == 2
    again, second = save(real, "stock", table, actor=ME)
    assert second is None
    assert level_on(jar, TODAY) == Decimal(12)


def test_stock_below_zero_is_a_problem(real):
    save(real, "goods", GOODS, actor=ME)
    assert "below zero" in look_at(real, "stock", "Name,Count\nJar,-3").problems[0].text


# --- Sellers ------------------------------------------------------------------------------


def test_sellers_come_in_as_suppliers_once(real):
    table = "Supplier\tMobile\tWhat they sell\nWax House\t98765 43210\tSoy wax, jars\nBox Co\t\t"
    _, batch = save(real, "sellers", table, actor=ME)
    suppliers = list(db.session.scalars(select(Contact).where(Contact.kind == "supplier")))

    assert sorted(each.name for each in suppliers) == ["Box Co", "Wax House"]
    assert next(each for each in suppliers if each.name == "Wax House").notes == "Soy wax, jars"
    assert batch.summary == "2 sellers"
    assert save(real, "sellers", table, actor=ME)[1] is None


# --- Prices -------------------------------------------------------------------------------


def test_prices_change_known_goods_and_make_new_ones(real):
    save(real, "goods", GOODS, actor=ME)
    table = "Name,Unit,Price\nLavender candle,,500\nJar,,30\nRose candle,pcs,420"
    look = look_at(real, "prices", table)
    assert [(each.name, each.action) for each in look.lines] == [
        ("Lavender candle", "changes"),
        ("Jar", "same"),
        ("Rose candle", "new"),
    ]
    _, batch = save(real, "prices", table, actor=ME)

    assert active(real)["Lavender candle"].sale_price_minor == 50000
    assert active(real)["Rose candle"].sale_price_minor == 42000
    assert len(batch.made["prices"]) == 1


def test_a_new_good_in_the_price_table_needs_its_unit(real):
    look = look_at(real, "prices", "Name,Price\nRose candle,420")
    assert "Write its unit" in look.problems[0].text


# --- Undo ---------------------------------------------------------------------------------


def test_undo_archives_the_goods_and_twice_is_fine(real):
    _, batch = save(real, "goods", GOODS, actor=ME)

    undo(real, batch.id, actor=ME)
    undo(real, batch.id, actor=ME)

    assert active(real) == {}
    assert len(items(real)) == 3
    assert db.session.get(ImportBatch, batch.id).status == "undone"
    actions = set(
        db.session.scalars(select(AuditEntry.action).where(AuditEntry.company_id == real))
    )
    assert "records.import_undone" in actions


def test_undo_of_prices_puts_the_old_price_back(real):
    save(real, "goods", GOODS, actor=ME)
    _, batch = save(real, "prices", "Name,Price\nLavender candle,500", actor=ME)

    undo(real, batch.id, actor=ME)

    assert active(real)["Lavender candle"].sale_price_minor == 45000


def test_undo_of_stock_writes_the_opposite_movement(real):
    save(real, "goods", GOODS, actor=ME)
    _, batch = save(real, "stock", "Name,Count\nJar,12", actor=ME)

    undo(real, batch.id, actor=ME)

    assert level_on(active(real)["Jar"], TODAY) == Decimal(0)
    movements = db.session.scalar(select(func.count()).select_from(StockMovement))
    assert movements == 2


def test_undo_after_a_sale_says_no_and_removes_nothing(real):
    _, goods = save(real, "goods", GOODS, actor=ME)
    _, counted = save(real, "stock", "Name,Count\nLavender candle,5", actor=ME)
    candle = active(real)["Lavender candle"]
    move_stock(real, {candle.id: Decimal(-2)}, reason="sale", on=TODAY, actor=ME)

    with pytest.raises(AppError) as stock_raised:
        undo(real, counted.id, actor=ME)
    assert stock_raised.value.code == "already_used"
    with pytest.raises(AppError) as goods_raised:
        undo(real, goods.id, actor=ME)
    assert goods_raised.value.code == "import_changed"
    assert "Lavender candle" in goods_raised.value.message
    assert len(active(real)) == 3
    assert level_on(candle, TODAY) == Decimal(3)


def test_undo_of_sellers_says_no_when_the_seller_was_changed(real):
    _, batch = save(real, "sellers", "Name\nWax House", actor=ME)
    supplier = db.session.scalar(select(Contact).where(Contact.name == "Wax House"))
    supplier.status = "paused"
    db.session.flush()

    with pytest.raises(AppError):
        undo(real, batch.id, actor=ME)


def test_the_kinds_are_known(real):
    with pytest.raises(ValidationFailedError):
        look_at(real, "cars", GOODS)
    assert set(import_goods.COLUMNS) == {"goods", "stock", "sellers", "prices"}


# --- The API ------------------------------------------------------------------------------


@pytest.fixture
def owned(app, owner_id):
    return make_company(app, owner_id, is_sample=False)


def test_the_api_looks_saves_lists_and_undoes(owner_client, owned):
    from conftest import csrf_headers

    path = f"/api/v1/companies/{owned}/import"
    headers = csrf_headers(owner_client)
    body = {"text": GOODS}

    seen = owner_client.post(f"{path}/goods/look", json=body, headers=headers).get_json()
    assert (seen["kind"], seen["new"], seen["batch"]) == ("goods", 3, None)
    assert [column["label"] for column in seen["columns"]] == ["Name", "Unit", "Price"]

    saved = owner_client.post(f"{path}/goods", json=body, headers=headers).get_json()
    assert saved["batch"]["summary"] == "3 goods"
    again = owner_client.post(f"{path}/goods", json=body, headers=headers).get_json()
    assert again["batch"] is None

    listed = owner_client.get(f"{path}s").get_json()["batches"]
    assert [each["status"] for each in listed] == ["saved"]

    undone = owner_client.post(f"{path}/{listed[0]['id']}/undo", headers=headers)
    assert (undone.status_code, undone.get_json()["status"]) == (200, "undone")


def test_the_api_refuses_what_is_not_clear_and_staff(app, owner_client, owned):
    from conftest import csrf_headers, login, make_staff

    path = f"/api/v1/companies/{owned}/import"
    headers = csrf_headers(owner_client)
    refused = owner_client.post(
        f"{path}/goods", json={"text": "Name,Unit\nCandle,box"}, headers=headers
    )
    assert (refused.status_code, refused.get_json()["error"]["code"]) == (
        422,
        "import_has_problems",
    )
    assert owner_client.post(f"{path}/cars", json={"text": "x"}, headers=headers).status_code == 404

    make_staff(app, owned)
    client = app.test_client()
    login(client, "staff@example.com")
    for each in (f"{path}/goods/look", f"{path}/goods"):
        answer = client.post(each, json={"text": GOODS}, headers=csrf_headers(client))
        assert answer.status_code == 403
