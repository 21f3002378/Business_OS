"""S11-02 to S11-06: write down what happened, see it first, save once, take it back."""

import threading
import uuid
from datetime import timedelta
from decimal import Decimal

import pytest
from studio import set_day
from till import TODAY

from app.core.errors import AppError, ValidationFailedError
from app.extensions import db
from app.models.written import WrittenDown
from app.packs.inventory.insights import usage_per_day
from app.packs.inventory.models import PurchaseOrder, SalesOrder, StockMovement
from app.packs.inventory.reconcile import check_records
from app.packs.inventory.stock import stock_levels
from app.services.records import ledger
from app.services.talk import writing
from app.services.talk.writing import Thing
from conftest import csrf_headers, login, make_company, make_staff, make_user
from shop import USER

YESTERDAY = TODAY - timedelta(days=1)


@pytest.fixture(autouse=True)
def today(monkeypatch):
    set_day(monkeypatch, TODAY)


@pytest.fixture
def owner_row(owner_id):
    return owner_id


def agree(company_id):
    db.session.flush()
    assert [
        c.name + ": " + "; ".join(c.problems) for c in check_records(company_id) if not c.ok
    ] == []


def write(company_id, owner_id, kind, data, *, answers=None, group=None, sentence=None):
    """Look, then save what was seen: what the page does."""
    card = writing.look(company_id, Thing(kind, data, answers or {}))[1]
    assert card.ready, (card.problems, [q.text for q in card.questions])
    rows, made = writing.save(
        company_id,
        group or uuid.uuid4(),
        [Thing(kind, data, answers or {}, seen=card.sentence)],
        sentence=sentence,
        user_id=owner_id,
        actor=USER,
    )
    db.session.flush()
    return rows[0], made


def undo(company_id, owner_id, row, because="Wrong"):
    done = writing.undo(company_id, row.id, because, user_id=owner_id, actor=USER)
    db.session.flush()
    return done


def cash(company_id):
    return ledger.totals(company_id).cash_minor


def level(shop, item_id):
    return stock_levels(shop.company_id).get(item_id, Decimal(0))


# --- Money ----------------------------------------------------------------------------------


def test_a_cost_is_said_back_saved_and_taken_back(company_id, owner_id):
    data = {
        "amount_minor": 200_000,
        "what": "rent",
        "category": "rent",
        "on": YESTERDAY.isoformat(),
    }
    card = writing.look(company_id, Thing("spent", data))[1]
    assert card.sentence == "You spent ₹2,000 on rent yesterday."
    assert cash(company_id) == 0  # looking saved nothing
    row, _ = write(company_id, owner_id, "spent", data, sentence="paid 2000 rent yesterday")
    assert cash(company_id) == -200_000
    assert row.sentence == "paid 2000 rent yesterday" and row.happened_on == YESTERDAY
    agree(company_id)
    done = undo(company_id, owner_id, row, "It was 1,000")
    assert cash(company_id) == 0 and done.undone_because == "It was 1,000"
    agree(company_id)
    # Taking it back twice is still once
    assert undo(company_id, owner_id, row).undone_at == done.undone_at


def test_money_that_came_in_goes_against_the_oldest_bill_first(shop, owner_id):
    company_id = shop.company_id
    old = ledger.record_receivable(
        company_id, 50_000, contact_id=shop.customer, category="sales",
        on=TODAY - timedelta(days=30), description="Sale", actor=USER,
    )  # fmt: skip
    ledger.record_receivable(
        company_id, 30_000, contact_id=shop.customer, category="sales",
        on=TODAY - timedelta(days=10), description="Sale", actor=USER,
    )  # fmt: skip
    data = {"amount_minor": 60_000, "from": "Meera"}
    row, _ = write(company_id, owner_id, "came_in", data)
    assert ledger.open_minor(company_id, old.id) == 0
    assert cash(company_id) == 60_000
    agree(company_id)
    undo(company_id, owner_id, row)
    assert ledger.open_minor(company_id, old.id) == 50_000 and cash(company_id) == 0
    agree(company_id)


def test_more_than_the_bill_is_income_and_a_stranger_is_only_a_word(company_id, owner_id):
    row, _ = write(company_id, owner_id, "came_in", {"amount_minor": 99_900, "from": "A stranger"})
    assert cash(company_id) == 99_900 and "from A stranger" in row.data["card"]
    agree(company_id)


def test_the_day_may_not_be_in_the_future_or_long_ago(company_id):
    for days, text in ((1, "not come"), (-61, "60 days")):
        on = (TODAY + timedelta(days=days)).isoformat()
        card = writing.look(company_id, Thing("spent", {"amount_minor": 100, "on": on}))[1]
        assert not card.ready and text in card.problems[0]
    ok = (TODAY - timedelta(days=60)).isoformat()
    assert writing.look(company_id, Thing("spent", {"amount_minor": 100, "on": ok}))[1].ready


def test_an_amount_must_be_a_whole_number_above_zero(company_id):
    for bad in (0, -5, 1.5, None, True):
        card = writing.look(company_id, Thing("spent", {"amount_minor": bad}))[1]
        assert not card.ready


# --- Once ------------------------------------------------------------------------------------


def test_pressing_twice_is_once(company_id, owner_id):
    group = uuid.uuid4()
    data = {"amount_minor": 5_000, "what": "tea"}
    first, made = write(company_id, owner_id, "spent", data, group=group)
    again, made_again = write(company_id, owner_id, "spent", data, group=group)
    assert (made, made_again) == (True, False) and again.id == first.id
    assert cash(company_id) == -5_000
    assert db.session.query(WrittenDown).count() == 1


def test_two_taps_at_the_same_moment_are_one(app, company_id, owner_id):
    db.session.commit()
    group, together, found = uuid.uuid4(), threading.Barrier(3), []
    data = {"amount_minor": 7_000, "what": "tea", "on": TODAY.isoformat()}

    def tap():
        with app.app_context():
            card = writing.look(company_id, Thing("spent", data))[1]
            together.wait(timeout=10)
            rows, made = writing.save(
                company_id, group, [Thing("spent", data, seen=card.sentence)],
                sentence=None, user_id=owner_id, actor=USER,
            )  # fmt: skip
            found.append((rows[0].id, made))
            db.session.remove()

    taps = [threading.Thread(target=tap) for _ in range(3)]
    for each in taps:
        each.start()
    for each in taps:
        each.join(timeout=30)
    assert len({row_id for row_id, _ in found}) == 1 and sorted(m for _, m in found) == [
        False, False, True,
    ]  # fmt: skip
    assert cash(company_id) == -7_000


def test_nothing_is_saved_that_the_owner_did_not_see(company_id, owner_id):
    data = {"amount_minor": 5_000, "what": "tea"}
    with pytest.raises(AppError) as refused:
        writing.save(
            company_id, uuid.uuid4(), [Thing("spent", data, seen="You spent ₹1 on tea today.")],
            sentence=None, user_id=owner_id, actor=USER,
        )  # fmt: skip
    assert refused.value.code == "changed"
    with pytest.raises(ValidationFailedError):
        writing.save(
            company_id, uuid.uuid4(), [Thing("spent", {"what": "tea"}, seen="")],
            sentence=None, user_id=owner_id, actor=USER,
        )  # fmt: skip
    assert cash(company_id) == 0


# --- Goods -----------------------------------------------------------------------------------


def test_buying_goods_adds_stock_and_a_promise_and_can_be_taken_back(shop, owner_id):
    company_id = shop.company_id
    data = {
        "seller": "Deccan Wax",
        "items": [{"name": "Soy wax", "quantity": "10", "unit": "kg", "total_minor": 150_000}],
        "on": YESTERDAY.isoformat(),
    }
    card = writing.look(company_id, Thing("bought", data))[1]
    assert card.sentence == (
        "You bought 10 kg Soy wax for ₹1,500 from Deccan Wax yesterday, and it is paid."
    )
    row, _ = write(company_id, owner_id, "bought", data)
    assert level(shop, shop.wax) == 10 and cash(company_id) == -150_000
    agree(company_id)
    undo(company_id, owner_id, row)
    assert level(shop, shop.wax) == 0 and cash(company_id) == 0
    assert db.session.query(PurchaseOrder).one().status == "cancelled"
    assert ledger.totals(company_id).promised_minor == 0
    agree(company_id)


def test_goods_used_since_cannot_be_taken_back_and_nothing_is_half_done(shop, owner_id):
    company_id = shop.company_id
    data = {"items": [{"name": "Soy wax", "quantity": "10", "unit": "kg", "total_minor": 150_000}]}
    bought, _ = write(company_id, owner_id, "bought", data | {"on": YESTERDAY.isoformat()})
    write(
        company_id,
        owner_id,
        "used",
        {"items": [{"name": "Soy wax", "quantity": "8", "unit": "kg"}]},
    )
    with pytest.raises(AppError) as refused:
        undo(company_id, owner_id, bought)
    assert refused.value.code == "already_used" and "Only 2 kg of Soy wax" in refused.value.message
    db.session.rollback()
    assert level(shop, shop.wax) == 2
    assert db.session.get(WrittenDown, bought.id).undone_at is None
    agree(company_id)


def test_bought_on_credit_and_from_a_seller_without_a_name(shop, owner_id):
    company_id = shop.company_id
    data = {
        "items": [{"name": "Glass jar", "quantity": "24", "total_minor": 52_800}],
        "paid": False,
    }
    row, _ = write(company_id, owner_id, "bought", data)
    assert cash(company_id) == 0 and ledger.totals(company_id).promised_minor == 52_800
    assert "Seller without a name" in {c.name for c in _contacts(company_id)}
    agree(company_id)
    undo(company_id, owner_id, row)
    assert ledger.totals(company_id).promised_minor == 0
    agree(company_id)


def _contacts(company_id):
    from app.models.contact import Contact

    return db.session.query(Contact).filter_by(company_id=company_id).all()


def test_seven_pieces_for_a_hundred_is_exactly_a_hundred(shop, owner_id):
    company_id = shop.company_id
    shop.stock(shop.candle, "20")
    data = {"items": [{"name": "Rose candle", "quantity": "7", "total_minor": 10_000}]}
    row, _ = write(company_id, owner_id, "sold", data)
    assert cash(company_id) == 10_000
    assert db.session.query(SalesOrder).one().total_minor == 10_000
    agree(company_id)
    undo(company_id, owner_id, row)
    assert cash(company_id) == 0 and level(shop, shop.candle) == 20
    agree(company_id)


def test_a_sale_at_the_usual_price_and_goods_the_books_never_had(shop, owner_id):
    company_id = shop.company_id
    data = {"customer": "Meera", "items": [{"name": "Rose candle", "quantity": "3"}]}
    card = writing.look(company_id, Thing("sold", data))[1]
    assert card.sentence.startswith("You sold 3 pcs Rose candle for ₹1,350 to Meera today")
    assert "will be added as found" in card.notes[0]
    row, _ = write(company_id, owner_id, "sold", data)
    assert level(shop, shop.candle) == 0 and cash(company_id) == 135_000
    notes = [m.note for m in db.session.query(StockMovement).filter_by(reason="adjustment")]
    assert notes == ["Found while writing down"]
    agree(company_id)
    undo(company_id, owner_id, row)
    assert level(shop, shop.candle) == 3 and cash(company_id) == 0
    agree(company_id)


def test_a_new_product_is_added_when_it_is_sold_and_asked_about_when_it_looks_alike(shop, owner_id):
    company_id = shop.company_id
    new = {"items": [{"name": "Mini candle", "quantity": "2", "total_minor": 20_000}]}
    card = writing.look(company_id, Thing("sold", new))[1]
    assert "A new product, Mini candle, will be added." in card.notes
    # "Rose candles" looks like "Rose candle": the owner decides
    alike = {"items": [{"name": "Rose candles", "quantity": "2"}]}
    card = writing.look(company_id, Thing("sold", alike))[1]
    [question] = card.questions
    assert [label for _, label in question.options] == [
        "Rose candle",
        "No, “Rose candles” is a new item",
    ]
    answered = {question.key: question.options[0][0]}
    assert writing.look(company_id, Thing("sold", alike, answered))[1].ready
    # Nothing is created by looking
    from app.packs.inventory.models import Item

    assert db.session.query(Item).filter_by(company_id=company_id, name="Mini candle").count() == 0
    write(company_id, owner_id, "sold", new)
    assert db.session.query(Item).filter_by(company_id=company_id, name="Mini candle").count() == 1
    agree(company_id)


def test_making_candles_uses_the_recipe_and_can_be_taken_back(shop, owner_id):
    company_id = shop.company_id
    shop.stock(shop.wax, "5")
    shop.stock(shop.jar, "10")
    data = {"items": [{"name": "Rose candle", "quantity": "10"}]}
    row, _ = write(company_id, owner_id, "made", data)
    assert level(shop, shop.candle) == 10 and level(shop, shop.jar) == 0
    assert level(shop, shop.wax) == Decimal("3.2")
    agree(company_id)
    undo(company_id, owner_id, row)
    assert level(shop, shop.candle) == 0 and level(shop, shop.jar) == 10
    assert level(shop, shop.wax) == 5
    agree(company_id)


def test_a_product_without_a_recipe_cannot_be_made_by_a_sentence(shop):
    card = writing.look(
        shop.company_id, Thing("made", {"items": [{"name": "Gift box", "quantity": "1"}]})
    )[1]
    assert not card.ready and "no recipe" in card.problems[0]


def test_counting_changes_the_books_to_what_was_counted(shop, owner_id):
    company_id = shop.company_id
    shop.stock(shop.jar, "10", on=YESTERDAY)
    data = {"items": [{"name": "Glass jar", "quantity": "7"}]}
    card = writing.look(company_id, Thing("counted", data))[1]
    assert "Glass jar: 10 → 7 pcs" in card.notes
    row, _ = write(company_id, owner_id, "counted", data)
    assert level(shop, shop.jar) == 7
    agree(company_id)
    undo(company_id, owner_id, row)
    assert level(shop, shop.jar) == 10
    agree(company_id)
    same = writing.look(
        company_id, Thing("counted", {"items": [{"name": "Glass jar", "quantity": "10"}]})
    )[1]
    assert "already" in same.notes[0]


def test_what_was_undone_does_not_count_as_use(shop, owner_id):
    company_id = shop.company_id
    shop.stock(shop.candle, "20", on=TODAY - timedelta(days=5))
    data = {"items": [{"name": "Rose candle", "quantity": "7"}], "on": YESTERDAY.isoformat()}
    row, _ = write(company_id, owner_id, "sold", data)
    assert usage_per_day(company_id, on=TODAY)[shop.candle] > 0
    undo(company_id, owner_id, row)
    assert shop.candle not in usage_per_day(company_id, on=TODAY)


def test_one_sentence_with_two_things_saves_both_or_neither(shop, owner_id):
    company_id = shop.company_id
    good = {"amount_minor": 1_000, "what": "tea"}
    bad = {"items": [{"name": "Nothing like it", "quantity": "1"}]}
    seen = writing.look(company_id, Thing("spent", good))[1].sentence
    things = [Thing("spent", good, seen=seen), Thing("used", bad)]
    with pytest.raises(ValidationFailedError):
        writing.save(company_id, uuid.uuid4(), things, sentence=None, user_id=owner_id, actor=USER)
    db.session.rollback()
    assert cash(company_id) == 0 and db.session.query(WrittenDown).count() == 0


def test_a_company_without_stock_writes_money_but_not_goods(app, owner_id):
    firm = make_company(app, owner_id, name="A firm", template_key="service_firm")
    with app.app_context():
        assert [k.key for k in writing.kinds_for(firm)] == ["spent", "came_in"]
        with pytest.raises(ValidationFailedError):
            writing.look(firm, Thing("sold", {"items": []}))
        db.session.remove()


# --- Through the API --------------------------------------------------------------------------


class Browser:
    def __init__(self, app, email) -> None:
        self.app = app
        with app.app_context():
            self.client = app.test_client()
            login(self.client, email)

    def get(self, path):
        with self.app.app_context():
            return self.client.get(path)

    def post(self, path, body):
        with self.app.app_context():
            return self.client.post(path, json=body, headers=csrf_headers(self.client))


def test_the_api_looks_saves_once_lists_and_undoes(app, company_id, owner_id):
    db.session.commit()
    browser = Browser(app, "owner@example.com")
    base = f"/api/v1/companies/{company_id}/written-down"
    thing = {"kind": "spent", "data": {"amount_minor": 12_300, "what": "tea"}}
    looked = browser.post(f"{base}/look", {"things": [thing]})
    assert looked.status_code == 200 and looked.get_json()["ready"] is True
    seen = looked.get_json()["cards"][0]["sentence"]
    save = {
        "group_id": str(uuid.uuid4()),
        "sentence": "tea 123",
        "things": [thing | {"seen": seen}],
    }
    first = browser.post(base, save)
    second = browser.post(base, save)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.get_json()["items"][0]["id"] == second.get_json()["items"][0]["id"]
    listed = browser.get(base).get_json()
    assert [i["card"] for i in listed["items"]] == [seen]
    written_id = listed["items"][0]["id"]
    refused = browser.post(f"{base}/{written_id}/undo", {"because": ""})
    assert refused.status_code == 422
    undone = browser.post(f"{base}/{written_id}/undo", {"because": "Wrong day"})
    assert undone.status_code == 200 and undone.get_json()["undone"] is True
    kinds = browser.get(f"{base}/kinds").get_json()["kinds"]
    assert {k["key"] for k in kinds} >= {"spent", "came_in", "bought", "sold"}


def test_only_the_owner_writes_down_and_only_in_their_own_company(app, company_id, owner_id):
    staff_id = make_staff(app, company_id, "worker@example.com")
    assert staff_id
    other_owner = make_user(app, "other@example.com")
    other = make_company(app, other_owner, name="Other")
    base = f"/api/v1/companies/{company_id}/written-down"
    thing = {"kind": "spent", "data": {"amount_minor": 100}}
    staff = Browser(app, "worker@example.com")
    assert staff.post(f"{base}/look", {"things": [thing]}).status_code == 403
    assert staff.get(base).status_code == 403
    stranger = Browser(app, "other@example.com")
    assert stranger.post(f"{base}/look", {"things": [thing]}).status_code == 404
    # Their own company's row cannot be undone through mine
    mine = Browser(app, "owner@example.com")
    card = mine.post(f"{base}/look", {"things": [thing]}).get_json()["cards"][0]["sentence"]
    saved = mine.post(
        base, {"group_id": str(uuid.uuid4()), "things": [thing | {"seen": card}]}
    ).get_json()["items"][0]["id"]
    other_base = f"/api/v1/companies/{other}/written-down"
    assert stranger.post(f"{other_base}/{saved}/undo", {"because": "x"}).status_code == 404


# --- What the helper found ----------------------------------------------------------------------


def test_counting_on_a_past_day_uses_the_books_of_that_day(shop, owner_id):
    company_id = shop.company_id
    shop.stock(shop.jar, "10", on=TODAY - timedelta(days=5))
    write(
        company_id, owner_id, "used",
        {"items": [{"name": "Glass jar", "quantity": "8"}], "on": (TODAY - timedelta(days=2)).isoformat()},  # noqa: E501
    )  # fmt: skip
    data = {
        "items": [{"name": "Glass jar", "quantity": "10"}],
        "on": (TODAY - timedelta(days=5)).isoformat(),
    }
    card = writing.look(company_id, Thing("counted", data))[1]
    assert "already" in card.notes[0]


def test_a_payment_taken_back_opens_the_bill_for_money_that_comes_in_again(shop, owner_id):
    company_id = shop.company_id
    ledger.record_receivable(
        company_id, 50_000, contact_id=shop.customer, category="sales",
        on=TODAY - timedelta(days=3), description="Sale", actor=USER,
    )  # fmt: skip
    data = {"amount_minor": 50_000, "from": "Meera"}
    row, _ = write(company_id, owner_id, "came_in", data)
    undo(company_id, owner_id, row)
    again = writing.look(company_id, Thing("came_in", data))[1]
    assert again.data["pays"] and again.data["rest_minor"] == 0
    assert "goes against" in again.sentence


def test_money_written_on_its_own_stops_the_sale_from_being_taken_back(shop, owner_id):
    company_id = shop.company_id
    shop.stock(shop.candle, "5")
    sale, _ = write(
        company_id, owner_id, "sold",
        {"customer": "Meera", "paid": False, "items": [{"name": "Rose candle", "quantity": "2"}]},
    )  # fmt: skip
    write(company_id, owner_id, "came_in", {"amount_minor": 90_000, "from": "Meera"})
    with pytest.raises(AppError) as refused:
        undo(company_id, owner_id, sale)
    assert refused.value.code == "paid_separately"


def test_the_same_new_name_twice_and_odd_values_are_a_card_problem_not_a_crash(shop):
    company_id = shop.company_id
    twice = {"items": [{"name": "Lavender", "quantity": "1", "total_minor": 100}] * 2}
    assert not writing.look(company_id, Thing("bought", twice))[1].ready
    counted = {
        "items": [{"name": "Glass jar", "quantity": "5"}, {"name": "glass jar", "quantity": "8"}]
    }
    assert not writing.look(company_id, Thing("counted", counted))[1].ready
    odd = [
        ("bought", {"items": [{"name": "Jar", "quantity": "1", "unit": ["kg"], "total_minor": 5}]}),
        ("bought", {"items": [{"name": "Jar", "quantity": "1", "total_minor": 10**19}]}),
        ("spent", {"amount_minor": "²"}),
        ("spent", {"amount_minor": 100, "what": "tea\x00"}),
        ("sold", {"items": [{"item_id": str(shop.wax), "quantity": "1", "total_minor": 100}]}),
    ]
    for kind, data in odd:
        card = writing.look(company_id, Thing(kind, data))[1]
        assert not card.ready or "\x00" not in card.sentence


def test_only_the_owner_reads_one_contact_with_the_phone(app, shop, owner_id):
    from app.services.records.contacts import update_contact

    update_contact(shop.company_id, shop.customer, actor=USER, changes={"phone": "98765 43210"})
    db.session.commit()
    make_staff(app, shop.company_id, "worker2@example.com")
    path = f"/api/v1/companies/{shop.company_id}/contacts/{shop.customer}"
    found = Browser(app, "owner@example.com").get(path)
    assert found.status_code == 200 and found.get_json()["phone"] == "98765 43210"
    assert Browser(app, "worker2@example.com").get(path).status_code == 403


def test_the_check_of_sentences_judges_kinds_amounts_and_day():
    from app.cli.writing import judge

    card = {
        "ready": True,
        "things": [{"kind": "spent", "data": {"amount_minor": 200_000, "on": "2026-12-12"}}],
    }
    each = {"kinds": ["spent"], "amounts": [200_000], "day_back": 1}
    assert judge(each, card, TODAY) == []
    assert judge(each | {"day_back": 2}, card, TODAY) == ["day is 2026-12-12, expected 2026-12-11"]
    assert judge({"kinds": []}, None, TODAY) == []
    assert judge({"kinds": ["spent"]}, None, TODAY)
    assert judge({"kinds": ["spent"], "ready": False}, card, TODAY) == [
        "ready is True, expected False"
    ]
