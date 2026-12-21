"""S3-15, S3-16: the stock calculations, the low-stock event and the checked report."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import ToolResult
from app.engine.tick import run_tick
from app.extensions import db
from app.models.company import Company
from app.models.history import Event
from app.models.org import Member
from app.models.work import RunStep, Task
from app.packs.inventory import position as position_module
from app.packs.inventory import tools as tools_module
from app.packs.inventory.items import Ingredient, create_item, set_recipe
from app.packs.inventory.orders import Line
from app.packs.inventory.position import stock_position
from app.packs.inventory.purchasing import place_purchase_order, receive_purchase_order
from app.packs.inventory.report import STOCK_REPORT, find_mistakes
from app.packs.inventory.stock import adjust_stock, make_product
from app.scenarios.simulator import Simulator
from app.scenarios.spec import load_spec
from app.services.company.companies import today_in
from app.services.work.tasks import create_task

USER = Actor(kind="user", id="1")
TODAY = date(2026, 12, 13)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(position_module, "today_in", lambda company: TODAY)
    monkeypatch.setattr(tools_module, "today_in", lambda company: TODAY)


class Workshop:
    """Materials and products by name, and their use over the last weeks."""

    def __init__(self, company_id) -> None:
        self.company_id = company_id
        self.ids = {}

    def material(self, name, stock, *, reorder_days=14, unit="pcs", day=None):
        self._add("material", name, stock, day, unit=unit, reorder_days=reorder_days)

    def product(self, name, recipe):
        self._add("product", name, None, None, unit="pcs", sale_price_minor=10_000)
        lines = [Ingredient(self.ids[part], quantity) for part, quantity in recipe.items()]
        set_recipe(self.company_id, self.ids[name], lines, actor=USER)

    def _add(self, kind, name, stock, day, **more):
        item = create_item(self.company_id, kind=kind, name=name, actor=USER, **more)
        self.ids[name] = item.id
        if stock:
            on = day or TODAY - timedelta(days=60)
            adjust_stock(self.company_id, item.id, stock, note="Opening", on=on, actor=USER)

    def make(self, product, pieces, *, days_ago=0):
        on = TODAY - timedelta(days=days_ago)
        make_product(self.company_id, self.ids[product], pieces, on=on, actor=USER)

    def position(self):
        return stock_position(db.session.get_one(Company, self.company_id))

    def item(self, name):
        return next(item for item in self.position().items if item.name == name)

    def can_make(self, name):
        return next(product for product in self.position().products if product.name == name)

    def report(self) -> Task:
        member = db.session.scalars(
            select(Member).where(
                Member.company_id == self.company_id, Member.role_key == "inventory_manager"
            )
        ).one()
        task, _ = create_task(
            self.company_id, type=STOCK_REPORT, title="Stock report", member=member, actor=USER
        )
        execute_task(task.id)
        return db.session.get_one(Task, task.id, populate_existing=True)


@pytest.fixture
def workshop(company_id) -> Workshop:
    return Workshop(company_id)


@pytest.fixture
def small(workshop) -> Workshop:
    """Jars are low and stop the jar candle; labels are fine; the tin is low and tied."""
    workshop.material("Glass jar", 100)
    workshop.material("Label", 1000)
    workshop.material("Wax", "50.5", unit="kg", reorder_days=5)
    workshop.product("Jar candle", {"Glass jar": 1, "Label": 1, "Wax": "0.25"})
    for week in range(4):
        workshop.make("Jar candle", 20, days_ago=7 * week)
    return workshop


# --- S3-15: the calculations --------------------------------------------------------------------


def test_fast_movers_are_flagged_and_slow_movers_are_not(workshop):
    """Research test 1: 20 used a week, reorder at three weeks, 58 left."""
    workshop.material("Fast", 138, reorder_days=21)
    workshop.material("Slow", 12, reorder_days=21)
    workshop.product("Thing", {"Fast": 1})
    workshop.product("Rare thing", {"Slow": 1})
    for week in range(4):
        workshop.make("Thing", 20, days_ago=7 * week)
    workshop.make("Rare thing", 2, days_ago=3)

    fast, slow = workshop.item("Fast"), workshop.item("Slow")

    assert (fast.on_hand, fast.days_left, fast.reorder) == (58, 20, True)
    assert (slow.on_hand, slow.reorder) == (10, False)


def test_the_one_missing_part_is_named(workshop):
    """Research test 13: everything is there except one part."""
    workshop.material("Body", 40)
    workshop.material("Handle", 40)
    workshop.material("Screw", 0)
    workshop.product("Bag", {"Body": 1, "Handle": 2, "Screw": 4})

    bag = workshop.can_make("Bag")

    assert (bag.quantity, bag.limited_by) == (0, ("Screw",))


def test_materials_that_run_out_together_are_both_named(workshop):
    workshop.material("Body", 10)
    workshop.material("Handle", 21)
    workshop.material("Screw", 999)
    workshop.product("Bag", {"Body": 1, "Handle": 2, "Screw": 4})

    bag = workshop.can_make("Bag")

    assert (bag.quantity, bag.limited_by) == (10, ("Body", "Handle"))


def test_an_unused_material_is_low_only_when_none_is_left(workshop):
    workshop.material("Empty", 0)
    workshop.material("Waiting", 3)
    workshop.material("Not watched", 0, reorder_days=None)

    items = {item.name: (item.days_left, item.reorder) for item in workshop.position().items}

    assert items == {"Empty": (None, True), "Waiting": (None, False)}


def test_what_is_on_order_is_shown_until_it_arrives(shop, monkeypatch):
    def order(quantity, days):
        return place_purchase_order(
            shop.company_id,
            supplier_id=shop.supplier,
            lines=[Line(shop.wax, quantity)],
            on=TODAY - timedelta(days=3),
            expected_at=TODAY + timedelta(days=days),
            actor=USER,
        ).id

    first, _ = order("10", 2), order("5", 6)
    company = db.session.get_one(Company, shop.company_id)

    def wax():
        return next(i for i in stock_position(company).items if i.name == "Soy wax").on_order

    assert (wax().quantity, wax().expected_on) == (15, TODAY + timedelta(days=2))
    receive_purchase_order(shop.company_id, first, on=TODAY, actor=USER)
    assert (wax().quantity, wax().expected_on) == (5, TODAY + timedelta(days=6))


def test_two_items_with_the_same_name_stay_apart(workshop):
    workshop.material("Box", 0)
    workshop.material("Box", 5)

    assert [item.name for item in workshop.position().items] == ["Box", "Box (2)"] or [
        item.name for item in workshop.position().items
    ] == ["Box (2)", "Box"]


# --- S3-15: the event --------------------------------------------------------------------------


def low_events() -> list[dict]:
    query = select(Event).where(Event.type == "inv.stock_below_threshold").order_by(Event.seq)
    return [event.payload for event in db.session.scalars(query)]


def test_crossing_the_level_is_told_once(workshop):
    workshop.material("Jar", 100)
    workshop.product("Candle", {"Jar": 1})
    for pieces in (20, 20, 20, 20):  # 80, 60, 40 and 20 left
        workshop.make("Candle", pieces)
        run_tick()
    # 60 left after using 40 in 28 days lasts 42 days; 40 left after 60 lasts 18; 20 lasts 7
    assert low_events() == [{"item_id": str(workshop.ids["Jar"]), "days_left": 7}]

    workshop.make("Candle", 5)  # already low
    run_tick()
    assert len(low_events()) == 1


def test_events_handled_together_still_find_the_one_crossing(workshop):
    """The dispatcher may see five sales at once, after the last of them."""
    workshop.material("Jar", 100)
    workshop.product("Candle", {"Jar": 1})
    for pieces in (20, 20, 20, 20, 5):
        workshop.make("Candle", pieces)
    run_tick()

    assert low_events() == [{"item_id": str(workshop.ids["Jar"]), "days_left": 7}]


def test_after_a_delivery_the_next_crossing_counts_again(workshop):
    workshop.material("Jar", 100)
    workshop.product("Candle", {"Jar": 1})
    workshop.make("Candle", 80)
    run_tick()
    adjust_stock(workshop.company_id, workshop.ids["Jar"], 200, note="Bought", on=TODAY, actor=USER)
    run_tick()
    assert len(low_events()) == 1

    workshop.make("Candle", 150)
    run_tick()
    assert len(low_events()) == 2


def test_a_crossing_starts_one_restock_a_day(workshop, sent_jobs):
    for name in ("Jar", "Lid"):
        workshop.material(name, 100)
        workshop.product(f"{name} thing", {name: 1})
    run_tick()
    for name in ("Jar", "Lid"):
        workshop.make(f"{name} thing", 90)
        run_tick()

    assert len(low_events()) == 2
    [task] = db.session.scalars(select(Task)).all()
    assert (task.type, task.status) == ("inv.restock", "ready")
    assert task.input["because"].startswith("When a material drops")
    assert (task.id, "background") in sent_jobs


# --- S3-16: the report -------------------------------------------------------------------------


def truthful(request, route):
    """Looks everything up, then writes only what the tools said."""
    results = {m.call.name: m.output for m in request.messages if isinstance(m, ToolResult)}
    if not results:
        return [("inv_items_to_reorder", {}), ("inv_what_can_be_made", {})]
    low = results["inv_items_to_reorder"]["to_reorder"]
    answer = {
        "headline": f"{low[0]['item']} lasts {low[0]['lasts_days']} days." if low else "Fine."
    }
    if low:
        answer["to_reorder"] = [
            {"item": i["item"], "why": f"{i['left']} left. It lasts {i['lasts_days']} days."}
            for i in low
        ]
    products = results["inv_what_can_be_made"]["products"]
    if products:
        first = products[0]
        answer["production"] = (
            f"{first['product']}: {first['can_still_make']} more, "
            f"then {' and '.join(first['stopped_by'])} runs out."
        )
    return answer


def script(monkeypatch, *changes):
    """The truthful model, with one change per answer; the last one repeats."""
    given = list(changes)

    def say(request, route):
        answer = truthful(request, route)
        if isinstance(answer, list):
            return answer
        change = given.pop(0) if len(given) > 1 else given[0]
        return change(answer) if change else answer

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(say))


def test_the_report_has_the_calculated_tables_and_the_models_words(small, monkeypatch):
    script(monkeypatch, None)

    result = small.report().result

    assert result["words_by"] == "model"
    assert result["headline"] == "Glass jar lasts 7 days."
    [jar] = result["to_reorder"]
    assert jar == {
        "item_id": str(small.ids["Glass jar"]),
        "name": "Glass jar",
        "unit": "pcs",
        "on_hand": "20",
        "days_left": 7,
        "reorder_days": 14,
        "on_order": None,
        "expected_on": None,
        "why": "20 pcs left. It lasts 7 days.",
    }
    assert [row["name"] for row in result["enough"]] == ["Wax", "Label"]
    assert [(p["name"], p["quantity"], p["limited_by"]) for p in result["can_make"]] == [
        ("Jar candle", 20, ["Glass jar"])
    ]


def set_why(text):
    def change(answer):
        return answer | {"to_reorder": [{**answer["to_reorder"][0], "why": text}]}

    return change


LIES = {
    "another number": set_why("21 pcs left. It lasts 7 days."),
    "another number of days": set_why("It lasts 8 days."),
    "the stock told as days": set_why("It lasts 20 days."),
    "another unit": set_why("20 kg left."),
    "weeks": set_why("It lasts 1 week."),
    "a number as a word": set_why("It lasts eight days."),
    "a number of another item": set_why("It lasts 252 days."),
    "a wrong date": set_why("More comes on 2026-12-20."),
    "the number of another item in the headline": lambda a: a | {"headline": "Wax lasts 7 days."},
    "a number for nobody": lambda a: a | {"headline": "Something lasts 99 days."},
    "a wrong number to make": lambda a: a | {"production": "Jar candle: 25 pcs more."},
    "an invented item": lambda a: (
        a | {"to_reorder": [*a["to_reorder"], {"item": "Lavender oil", "why": "It is low."}]}
    ),
    "an item that is fine": lambda a: (
        a | {"to_reorder": [*a["to_reorder"], {"item": "Label", "why": "It is low."}]}
    ),
    "a missing item": lambda a: a | {"to_reorder": []},
    "the same item twice": lambda a: a | {"to_reorder": a["to_reorder"] * 2},
    "no headline": lambda a: a | {"headline": " "},
    "a missing field": lambda a: {"headline": "Fine."},
    "a wrong type": lambda a: a | {"to_reorder": "Glass jar"},
    "a novel": set_why("It is low. " * 40),
}


@pytest.mark.parametrize("lie", LIES.values(), ids=LIES.keys())
def test_every_kind_of_mistake_is_caught_and_corrected_once(small, monkeypatch, lie):
    script(monkeypatch, lie, None)

    task = small.report()

    assert (task.status, task.result["words_by"]) == ("done", "model")
    assert task.result["to_reorder"][0]["why"] == "20 pcs left. It lasts 7 days."
    checks = db.session.scalars(
        select(RunStep).where(RunStep.name == "check_answer").order_by(RunStep.seq)
    ).all()
    assert [bool(step.output["problems"]) for step in checks] == [True, False]


@pytest.mark.parametrize("lie", LIES.values(), ids=LIES.keys())
def test_a_model_that_stays_wrong_is_replaced_by_plain_words(small, monkeypatch, lie):
    script(monkeypatch, lie)

    result = small.report().result

    assert result["words_by"] == "code"
    assert result["headline"] == "1 item has to be reordered. Glass jar runs out first, in 7 days."
    assert result["to_reorder"][0]["why"] == "Lasts 7 days; the reorder level is 14 days."
    assert result["production"] == (
        "Jar candle stops first: 20 pcs can still be made, then Glass jar is used up."
    )


@pytest.mark.parametrize(
    "text",
    [
        "20 pcs of Glass jar are left, enough for 7 days.",
        "Only 20 pieces left; order before the 14-day level.",
        "It stops Jar candle after 20 pcs.",
        "It is the most urgent one.",
    ],
)
def test_true_sentences_pass(small, text):
    entry = {"item": "Glass jar", "why": text}
    answer = {"headline": "1 item is low.", "to_reorder": [entry], "production": "Fine."}

    assert find_mistakes(small.position(), answer) == []


def test_a_number_inside_a_name_is_not_a_claim(workshop):
    workshop.material("Wick, pack of 6", 3)
    workshop.product("Set of 12", {"Wick, pack of 6": 1})
    answer = {"headline": "Set of 12 needs Wick, pack of 6.", "production": "Set of 12: 3 pcs."}

    assert find_mistakes(workshop.position(), answer) == []


def test_without_low_items_there_is_nothing_to_list(workshop, monkeypatch):
    workshop.material("Jar", 100)
    script(monkeypatch, None)

    result = workshop.report().result

    assert (result["headline"], result["to_reorder"], result["production"]) == ("Fine.", [], "")


def test_an_empty_company_needs_no_model(workshop):
    task = workshop.report()

    assert task.result["headline"] == "There is no stock to check yet."
    assert [step.kind for step in db.session.scalars(select(RunStep))] == ["code"]


def test_the_stand_in_model_gives_a_whole_report(small):
    """What CI runs through the real worker."""
    result = small.report().result

    assert result["words_by"] == "model"
    assert [row["name"] for row in result["to_reorder"]] == ["Glass jar"]


# --- S3-16: against a separate count -----------------------------------------------------------


def by_hand(simulator: Simulator) -> tuple[dict, dict]:
    """The right answer from the simulator's own book. It never reads the database."""
    start = simulator.end - timedelta(days=27)
    waiting = [purchase for purchase in simulator.purchases if not purchase.received_on]
    low = {}
    for key, material in simulator.materials.items():
        used = sum((q for day, q in simulator.used[key] if day >= start), Decimal(0))
        left = simulator.book.stock[key]
        days = int(left * 28 / used) if used else None
        if (left == 0) if days is None else days <= material.reorder_days:
            coming = sum((p.quantities.get(key, Decimal(0)) for p in waiting), Decimal(0))
            low[material.name] = (left, days, coming)
    can_make = {}
    for key, recipe in simulator.recipes.items():
        enough = {part: int(simulator.book.stock[part] // need) for part, need in recipe.items()}
        stops = sorted(
            simulator.materials[p].name for p in enough if enough[p] == min(enough.values())
        )
        can_make[simulator.products[key].name] = (min(enough.values()), stops)
    return low, can_make


@pytest.mark.parametrize(("seed", "days"), [(1, 45), (2, 52), (3, 61)])
def test_the_report_equals_the_simulators_own_count(company_id, monkeypatch, seed, days):
    spec, archetype = load_spec("candle_studio")
    simulator = Simulator(
        company_id,
        spec,
        archetype,
        start=TODAY - timedelta(days=days - 1),
        end=TODAY,
        seed=seed,
        actor=Actor.system(),
    )
    simulator.run()
    db.session.commit()
    low, can_make = by_hand(simulator)
    script(monkeypatch, None)

    result = Workshop(company_id).report().result

    assert result["words_by"] == "model"
    assert {
        row["name"]: (Decimal(row["on_hand"]), row["days_left"], Decimal(row["on_order"] or 0))
        for row in result["to_reorder"]
    } == low
    assert {p["name"]: (p["quantity"], p["limited_by"]) for p in result["can_make"]} == can_make
    # A comparison of two empty lists would prove nothing
    assert low
    assert len(can_make) == len(spec.products)


def test_the_fixed_day_is_only_for_these_tests(company_id):
    assert today_in(db.session.get_one(Company, company_id)) >= TODAY
