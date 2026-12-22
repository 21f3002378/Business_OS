"""S4-11: what to buy, from whom and for how much; the exact action; the explanation."""

import json
import math
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from test_stock_report import TODAY, Workshop

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.company import Company
from app.models.ledger import LedgerEntry
from app.models.org import Member
from app.models.work import RunStep, Task
from app.packs.inventory import position as position_module
from app.packs.inventory import restock as restock_module
from app.packs.inventory.items import record_supplier_price
from app.packs.inventory.models import Item, PurchaseOrder, PurchaseOrderLine
from app.packs.inventory.orders import Line
from app.packs.inventory.procurement import RESTOCK_PLAN, find_mistakes
from app.packs.inventory.purchasing import place_purchase_order, receive_purchase_order
from app.packs.inventory.restock import (
    OrderSuppliesIn,
    order_supplies,
    restock_plan,
    what_it_costs,
)
from app.scenarios.simulator import Simulator
from app.scenarios.spec import load_spec
from app.services.records.contacts import create_contact, set_contact_status
from app.services.work.tasks import create_task

USER = Actor(kind="user", id="1")
LONG_AGO = date(2026, 6, 1)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(position_module, "today_in", lambda company: TODAY)
    monkeypatch.setattr(restock_module, "today_in", lambda company: TODAY)


class Market(Workshop):
    """A workshop with suppliers. 100 jars are used in four weeks, so 20 last 5 days."""

    def __init__(self, company_id) -> None:
        super().__init__(company_id)
        self.suppliers = {}

    def supplier(self, name):
        contact = create_contact(self.company_id, kind="supplier", name=name, actor=USER)
        self.suppliers[name] = contact.id

    def offers(self, supplier, item, price_minor, lead_days, *, minimum=None, since=LONG_AGO):
        if supplier not in self.suppliers:
            self.supplier(supplier)
        record_supplier_price(
            self.company_id,
            supplier_id=self.suppliers[supplier],
            item_id=self.ids[item],
            price_minor=price_minor,
            lead_days=lead_days,
            min_quantity=minimum,
            valid_from=since,
            actor=USER,
        )

    def order(self, supplier, item, quantity):
        return place_purchase_order(
            self.company_id,
            supplier_id=self.suppliers[supplier],
            lines=[Line(self.ids[item], quantity)],
            on=TODAY,
            actor=USER,
        )

    def plan(self, cover_days=30):
        return restock_plan(db.session.get_one(Company, self.company_id), cover_days=cover_days)

    def action(self, *, item="Jar", supplier="Deccan", quantity="88", price_minor=1_000):
        line = {"item_id": self.ids[item], "quantity": quantity, "price_minor": price_minor}
        order = {"supplier_id": self.suppliers[supplier], "lines": [line]}
        return OrderSuppliesIn.model_validate({"orders": [order]})

    def explain(self) -> Task:
        member = db.session.scalars(
            select(Member).where(Member.role_key == "procurement_manager")
        ).one()
        task, _ = create_task(
            self.company_id,
            type=RESTOCK_PLAN,
            title="Plan",
            member=member,
            actor=USER,
            input={"cover_days": 30},
        )
        execute_task(task.id)
        return db.session.get_one(Task, task.id, populate_existing=True)


@pytest.fixture
def market(company_id) -> Market:
    market = Market(company_id)
    market.material("Jar", 120)
    market.product("Candle", {"Jar": 1})
    for week in range(4):
        market.make("Candle", 25, days_ago=7 * week)
    return market


def chosen(plan) -> list[tuple]:
    return [
        (order.supplier_name, buy.item.name, str(buy.offer.quantity), buy.chosen)
        for order in plan.orders
        for buy in order.buys
    ]


# --- The plan -----------------------------------------------------------------------------------


def test_enough_for_thirty_days_counting_what_is_left(market):
    """100 in 28 days is 107.14 in 30; 20 are left, so 88 whole jars."""
    market.offers("Deccan", "Jar", 1_000, 3)

    plan = market.plan()

    assert chosen(plan) == [("Deccan", "Jar", "88", "only")]
    assert plan.total_minor == 88_000
    assert plan.orders[0].arrives_on == TODAY + timedelta(days=3)


def test_the_cheapest_that_delivers_in_time(market):
    market.offers("Slow and cheap", "Jar", 800, 9)
    market.offers("In time", "Jar", 1_000, 5)
    market.offers("Fast and dear", "Jar", 1_500, 1)

    assert chosen(market.plan()) == [("In time", "Jar", "88", "cheapest_in_time")]


def test_when_nobody_is_fast_enough_the_fastest_and_the_plan_says_so(market):
    market.offers("Slow and cheap", "Jar", 800, 12)
    market.offers("Less slow", "Jar", 1_500, 8)

    plan = market.plan()

    assert chosen(plan) == [("Less slow", "Jar", "88", "fastest")]
    assert plan.buys[0].offer.late_days == 3


def test_a_minimum_can_make_the_cheaper_price_the_dearer_order(market):
    market.offers("Large orders only", "Jar", 900, 2, minimum=500)
    market.offers("Any order", "Jar", 1_000, 2)

    assert chosen(market.plan()) == [("Any order", "Jar", "88", "cheapest")]


def test_the_suppliers_minimum_is_met(market):
    market.offers("Deccan", "Jar", 900, 2, minimum=500)

    assert chosen(market.plan()) == [("Deccan", "Jar", "500", "only")]


def test_what_is_already_on_order_is_not_bought_twice(market):
    market.offers("Deccan", "Jar", 1_000, 3)
    market.order("Deccan", "Jar", 50)
    assert chosen(market.plan()) == [("Deccan", "Jar", "38", "only")]

    second = market.order("Deccan", "Jar", 40)
    plan = market.plan()

    assert plan.orders == ()
    assert plan.skipped[0].reason == (
        "Enough is already on order: 90 pcs, expected on 16 December."
    )
    # Once it is here it counts as stock, and the rest is bought again
    receive_purchase_order(market.company_id, second.id, on=TODAY, actor=USER)
    assert market.plan().orders == ()


def test_paused_suppliers_and_items_without_a_price_are_left_out(market):
    market.offers("Deccan", "Jar", 1_000, 3)
    market.offers("Cheaper", "Jar", 500, 3)
    set_contact_status(market.company_id, market.suppliers["Cheaper"], "paused", actor=USER)
    assert chosen(market.plan()) == [("Deccan", "Jar", "88", "only")]

    set_contact_status(market.company_id, market.suppliers["Deccan"], "paused", actor=USER)
    plan = market.plan()

    assert plan.orders == ()
    assert plan.skipped[0].reason == "No active supplier has a price for it."


def test_an_item_nobody_uses_is_left_to_the_owner(market):
    market.material("Ribbon", 0)
    market.offers("Deccan", "Ribbon", 100, 3)

    plan = market.plan()

    assert "Ribbon" in [skipped.item.name for skipped in plan.skipped]


def test_a_price_jump_is_shown_and_an_old_one_is_not(market):
    market.offers("Deccan", "Jar", 800, 3)
    market.offers("Deccan", "Jar", 1_000, 3, since=TODAY - timedelta(days=20))
    change = market.plan().buys[0].price_change
    assert (change.before_minor, change.percent) == (800, 25)
    assert change.changed_on == TODAY - timedelta(days=20)

    market.material("Lid", 120)
    market.product("Box", {"Lid": 1})
    market.make("Box", 100)
    market.offers("Deccan", "Lid", 800, 3)
    market.offers("Deccan", "Lid", 1_000, 3, since=TODAY - timedelta(days=100))
    lid = next(buy for buy in market.plan().buys if buy.item.name == "Lid")
    assert lid.price_change is None


@pytest.mark.parametrize(("seed", "days"), [(1, 45), (2, 52), (3, 61)])
def test_the_plan_equals_a_separate_calculation(company_id, seed, days):
    """Plain SQL and floats-free arithmetic, written without the code under test."""
    spec, archetype = load_spec("candle_studio")
    start = TODAY - timedelta(days=days - 1)
    Simulator(
        company_id, spec, archetype, start=start, end=TODAY, seed=seed, actor=Actor.system()
    ).run()
    db.session.commit()

    plan = restock_plan(db.session.get_one(Company, company_id), cover_days=30)

    assert {
        (order.supplier_name, buy.item.name, buy.offer.quantity, buy.offer.price_minor)
        for order in plan.orders
        for buy in order.buys
    } == by_hand(company_id)
    assert plan.total_minor == sum(buy.offer.quantity * buy.offer.price_minor for buy in plan.buys)


def by_hand(company_id) -> set[tuple]:
    def rows(query):
        return db.session.execute(text(query), {"c": company_id, "day": TODAY}).all()

    stock = dict(
        rows(
            "SELECT item_id, sum(quantity) FROM inv_stock_movements WHERE company_id=:c GROUP BY 1"
        )
    )
    used = dict(
        rows(
            "SELECT item_id, -sum(quantity) FROM inv_stock_movements WHERE company_id=:c AND "
            "quantity < 0 AND reason IN ('sale','production') "
            "AND moved_on > CAST(:day AS date) - 28 "
            "GROUP BY 1"
        )
    )
    ordered = dict(
        rows(
            "SELECT l.item_id, sum(l.quantity) FROM inv_purchase_order_lines l JOIN "
            "inv_purchase_orders o ON o.id = l.order_id WHERE o.company_id=:c AND "
            "o.status='ordered' GROUP BY 1"
        )
    )
    prices = rows(
        "SELECT DISTINCT ON (p.supplier_id, p.item_id) p.item_id, c.name, p.price_minor, "
        "p.lead_days, p.min_quantity FROM inv_supplier_prices p JOIN contacts c "
        "ON c.id = p.supplier_id WHERE p.company_id=:c AND p.valid_from <= :day AND "
        "c.status='active' ORDER BY p.supplier_id, p.item_id, p.valid_from DESC, p.seq DESC"
    )
    result = set()
    for item in rows("SELECT id, name, reorder_days FROM inv_items WHERE company_id=:c"):
        if item.reorder_days is None or item.id not in used:
            continue
        days_left = math.floor(stock[item.id] * 28 / used[item.id])
        if days_left > item.reorder_days:
            continue
        need = used[item.id] * 30 / 28 - stock[item.id] - ordered.get(item.id, 0)
        offers = [
            (price.lead_days > days_left, quantity * price.price_minor, price, quantity)
            for price in prices
            if price.item_id == item.id
            for quantity in [Decimal(math.ceil(max(need, price.min_quantity or 0)))]
        ]
        if need <= 0 or not offers:
            continue
        if all(late for late, *_ in offers):
            offers.sort(key=lambda offer: (offer[2].lead_days, offer[1]))
        else:
            offers.sort(key=lambda offer: offer[:2])
        _, _, price, quantity = offers[0]
        result.add((price.name, item.name, quantity, price.price_minor))
    return result


# --- The action ---------------------------------------------------------------------------------


def counts() -> tuple[int, int]:
    orders = db.session.scalars(select(PurchaseOrder)).all()
    promises = db.session.scalars(select(LedgerEntry).where(LedgerEntry.kind == "commitment")).all()
    return len(orders), len(promises)


def test_the_action_orders_exactly_what_it_says(market):
    market.offers("Deccan", "Jar", 1_000, 3)
    wanted = market.action()
    impact = what_it_costs(market.company_id, wanted)
    assert impact.amount_minor == 88_000
    assert [(q.name, q.quantity, q.unit) for q in impact.quantities] == [("Jar", 88, "pcs")]
    assert counts() == (0, 0)

    outcome = order_supplies(market.company_id, wanted, USER)
    db.session.commit()

    assert outcome["headline"] == "Ordered 1 item from 1 supplier for ₹880."
    [order] = db.session.scalars(select(PurchaseOrder)).all()
    assert (str(order.id), order.total_minor) == (outcome["order_ids"][0], 88_000)
    assert order.expected_at == TODAY + timedelta(days=3)
    [line] = db.session.scalars(select(PurchaseOrderLine)).all()
    assert (line.quantity, line.price_minor) == (88, 1_000)
    assert counts() == (1, 1)


def test_a_new_price_a_paused_supplier_and_an_archived_item_stop_it(market):
    market.offers("Deccan", "Jar", 1_000, 3)
    wanted = market.action()

    market.offers("Deccan", "Jar", 1_100, 3, since=TODAY)
    with pytest.raises(AppError, match="changed the price of Jar: it was ₹10 and is ₹11 now"):
        what_it_costs(market.company_id, wanted)

    wanted = market.action(price_minor=1_100)
    set_contact_status(market.company_id, market.suppliers["Deccan"], "paused", actor=USER)
    with pytest.raises(AppError, match="Deccan is paused"):
        what_it_costs(market.company_id, wanted)

    set_contact_status(market.company_id, market.suppliers["Deccan"], "active", actor=USER)
    what_it_costs(market.company_id, wanted)
    db.session.get_one(Item, market.ids["Jar"]).status = "archived"
    with pytest.raises(AppError, match="Jar is not used any more"):
        what_it_costs(market.company_id, wanted)


def test_when_the_second_order_fails_the_first_does_not_exist(market):
    market.offers("Deccan", "Jar", 1_000, 3)
    market.offers("Other", "Jar", 1_000, 3, minimum=500)
    both = OrderSuppliesIn(
        orders=[*market.action().orders, *market.action(supplier="Other").orders]
    )
    db.session.commit()

    with pytest.raises(AppError, match="sells at least 500"):
        order_supplies(market.company_id, both, USER)

    db.session.rollback()
    assert counts() == (0, 0)


@pytest.mark.parametrize("wrong", [{"quantity": "0"}, {"quantity": "-5"}, {"price_minor": 0}])
def test_an_action_that_makes_no_sense_cannot_be_written(market, wrong):
    market.supplier("Deccan")
    with pytest.raises(ValueError):
        market.action(**wrong)


# --- The explanation ----------------------------------------------------------------------------


@pytest.fixture
def asked(monkeypatch) -> list:
    """The requests the model gets. It answers with the stand-in's made-up sentence."""
    requests = []

    def say(request, route):
        requests.append(request)
        return fill(request.output_schema)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(say))
    return requests


def test_neha_looks_up_the_options_and_asks_once(market, asked):
    market.offers("Deccan Wax Traders", "Jar", 1_000, 3)
    market.offers("Secret Second Supplier", "Jar", 1_500, 1)

    task = market.explain()

    assert task.status == "done", task.status_reason
    assert task.result["words_by"] == "model"
    assert task.result["total_minor"] == 88_000
    [order] = task.result["orders"]
    assert order["supplier_name"] == "Deccan Wax Traders"
    assert [(line["name"], line["quantity"]) for line in order["lines"]] == [("Jar", "88")]
    steps = db.session.scalars(select(RunStep).order_by(RunStep.seq)).all()
    assert [step.name for step in steps] == [
        "plan_restock",
        "inv_restock_options",
        "answer",
        "check_answer",
    ]
    [request] = asked
    sent = json.dumps([request.system, request.messages[0].text, request.output_schema])
    assert "Supplier A" in sent
    assert "Supplier B" in sent
    assert "Deccan" not in sent
    assert "Secret" not in sent


def test_the_real_names_come_back_into_the_sentences(market, monkeypatch):
    market.offers("Deccan Wax Traders", "Jar", 1_000, 3)
    answer = {
        "headline": "Jars run out soon, so we buy them from Supplier A.",
        "orders": [{"supplier": "Supplier A", "why": "Supplier A needs 3 days for the Jar."}],
    }
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda request, route: answer))

    result = market.explain().result

    assert result["headline"] == "Jars run out soon, so we buy them from Deccan Wax Traders."
    assert result["orders"][0]["why"] == "Deccan Wax Traders needs 3 days for the Jar."


@pytest.mark.parametrize(
    ("lie", "about"),
    [
        ("The Jar costs ₹881.", "₹881"),
        ("The Jar comes on 17 December.", "17 December"),
        ("Supplier C is cheaper for the Jar.", "Supplier C"),
        ("The Jar is cheaper at Golden Wax House.", "Golden Wax House"),
        ("We need 880 pcs of the Jar.", "880 pcs"),
    ],
)
def test_a_wrong_explanation_is_caught(market, lie, about):
    market.offers("Deccan", "Jar", 1_000, 3)
    market.offers("Other", "Jar", 1_500, 1)
    answer = {"headline": "Jars run out.", "orders": [{"supplier": "Supplier A", "why": lie}]}

    problems = find_mistakes(market.plan(), answer)

    assert len(problems) == 1
    assert about in problems[0]


def test_a_model_that_stays_wrong_is_replaced_by_plain_words(market, monkeypatch):
    market.offers("Deccan", "Jar", 800, 3)
    market.offers("Deccan", "Jar", 1_000, 3, since=TODAY - timedelta(days=20))
    lie = {"headline": "It costs ₹5.", "orders": []}
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda request, route: lie))

    result = market.explain().result

    assert result["words_by"] == "code"
    assert result["headline"] == "1 item to buy from 1 supplier, enough for 30 days."
    assert result["orders"][0]["why"] == (
        "Jar: the only supplier with a price. "
        "Jar costs 25% more than before 23 November, when it was ₹8."
    )


def test_with_nothing_to_buy_no_model_is_asked(company_id, asked):
    task = Market(company_id).explain()

    assert (task.status, task.result["headline"]) == ("done", "Nothing has to be ordered today.")
    assert task.result["orders"] == []
    assert asked == []
