"""S5-04: the money of the last days, equal to the ledger, in any kind of business."""

import json
from datetime import timedelta

import pytest
from sqlalchemy import text
from till import TODAY, Till

from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.scenarios.simulator import Simulator
from app.scenarios.spec import load_spec
from app.services.records import ledger
from app.workforce import money_report as module
from app.workforce.money_report import (
    MONEY_REPORT,
    Period,
    describe_money,
    find_mistakes,
    money_report,
    plain_words,
)
from conftest import make_company
from crew import make_spec

USER = Actor(kind="user", id="1")


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(module, "today_in", lambda company: TODAY)


@pytest.fixture
def till(company_id) -> Till:
    """This week: ₹3,000 sales, ₹1,000 ahead, ₹1,200 wages. Before: ₹9,000 sales, ₹500 rent."""
    till = Till(company_id, member="finance_manager")
    for write, minor, category, days in (
        (ledger.record_income, 300_000, "sales", 0),
        (ledger.record_income, 900_000, "sales", 7),
        (ledger.record_expense, 120_000, "wages", 6),
        (ledger.record_expense, 50_000, "rent", 20),
    ):
        on = TODAY - timedelta(days=days)
        write(company_id, minor, category=category, on=on, description="x", actor=USER)
    ledger.record_advance(
        company_id,
        100_000,
        contact_id=till.person("Meera Nair").id,
        on=TODAY,
        description="Paid ahead",
        actor=USER,
    )
    till.owes("Joseph Fernandes", 70_000, days_ago=2)
    return till


def test_a_week_is_seven_days_with_today(till):
    week = money_report(till.company, 7)

    assert week.came_in == {"sales": 300_000, "customer_advance": 100_000}
    assert week.went_out == {"wages": 120_000}
    assert (week.in_minor, week.out_minor) == (400_000, 120_000)
    # All cash is ₹11,300, and ₹1,000 of it is not the owner's
    assert week.free_minor == 1_030_000
    assert money_report(till.company, 30).out_minor == 170_000


@pytest.mark.parametrize(("seed", "days"), [(1, 45), (2, 52), (3, 61)])
def test_every_amount_equals_a_separate_calculation(company_id, seed, days):
    """Plain SQL, written without the code under test."""
    spec, archetype = load_spec("candle_studio")
    start = TODAY - timedelta(days=days - 1)
    Simulator(
        company_id, spec, archetype, start=start, end=TODAY, seed=seed, actor=Actor.system()
    ).run()
    db.session.commit()

    def rows(kind):
        query = text(
            "SELECT category, sum(amount_minor) FROM ledger_entries WHERE company_id = :c AND "
            "status = 'posted' AND kind = :kind AND entry_date > CAST(:day AS date) - 30 AND "
            "entry_date <= :day GROUP BY 1"
        )
        found = db.session.execute(query, {"c": company_id, "day": TODAY, "kind": kind}).all()
        return {category: int(minor) for category, minor in found}

    report = money_report(Till(company_id).company, 30)

    assert report.came_in == rows("income")
    assert report.went_out == rows("expense")
    assert report.in_minor == sum(rows("income").values())
    owed = {who.name: who.owed_to_you_minor for who in ledger.customer_balances(company_id)}
    assert [who.owed_to_you_minor for who in report.owing] == sorted(owed.values())[::-1][:3]


@pytest.mark.parametrize(
    ("headline", "problem"),
    [
        ("₹4,000 came in and ₹1,200 went out in the last 7 days.", None),
        ("₹3,000 of sales came in, and ₹1,200 went out.", None),
        ("₹10,300 is free to spend.", None),
        ("Customer A owes you ₹700.", None),
        ("₹1,200 came in and ₹4,000 went out.", "₹1,200"),
        ("₹11,300 is free to spend.", "₹11,300"),
        ("₹4,000 is free to spend.", "₹4,000"),
        ("Customer B owes you ₹700.", "Customer B"),
        ("Joseph Fernandes owes you ₹700.", "Joseph Fernandes"),
        ("₹2,800 is the profit.", "₹2,800"),
    ],
)
def test_what_the_model_says_is_checked(till, headline, problem):
    problems = find_mistakes(
        money_report(till.company, 7), {"headline": headline, "advice": "Fine."}
    )

    if problem is None:
        assert problems == []
    else:
        assert problem in " ".join(problems)


def test_money_of_customers_is_never_called_free(till):
    facts = describe_money(till.company_id, Period(days=7))

    assert facts["free_to_spend"] == "₹10,300"
    assert facts["paid_ahead_by_customers_and_not_yours_yet"] == "₹1,000"
    # The whole sum on the bank account is not told
    assert "₹11,300" not in json.dumps(facts, ensure_ascii=False)
    assert "Joseph" not in json.dumps(facts)


def test_missing_money_must_be_said(till):
    supplier = till.person("Deccan", "supplier")
    ledger.record_commitment(
        till.company_id,
        2_000_000,
        contact_id=supplier.id,
        category="supplies",
        on=TODAY,
        description="Order",
        actor=USER,
    )
    report = money_report(till.company, 7)

    said = {"headline": "₹4,000 came in.", "advice": "All is well."}
    assert find_mistakes(report, said) == ["advice: say how much money is missing."]
    assert find_mistakes(report, plain_words(report) | {"advice": "₹9,700 is missing."}) == []
    assert "₹9,700 is missing" in plain_words(report)["advice"]


@pytest.mark.parametrize("template", ["product_maker", "generic_business"])
def test_the_work_in_any_business(app, ctx, owner_id, monkeypatch, template):
    """Also in one without stock (the generic template has no packs)."""
    company_id = make_company(app, owner_id, template_key=template)
    till = Till(company_id, member="finance_manager")
    till.owes("Joseph Fernandes", 70_000, days_ago=2)
    till.hire("money_report")
    monkeypatch.setattr(
        FakeAdapter,
        "script",
        staticmethod(
            lambda request, route: {
                "headline": "₹0 came in and ₹0 went out.",
                "advice": "Customer A owes ₹700.",
            }
        ),
    )

    task = till.work(MONEY_REPORT)

    assert (task.status, task.result["words_by"]) == ("done", "model")
    assert task.result["advice"] == "Joseph Fernandes owes ₹700."
    assert task.result["owing"][0]["owed_minor"] == 70_000


def test_without_any_money_no_model_is_asked(company_id, monkeypatch):
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda *_: pytest.fail("asked")))
    till = Till(company_id)
    till.hire("money_report")

    task = till.work(MONEY_REPORT)

    assert task.result["headline"].startswith("No money is written down yet")


def test_a_monthly_report_is_about_a_month():
    def spec(cron):
        rule = {"key": "r", "label": "x", "cron": cron, "task_type": MONEY_REPORT}
        kind = {"key": MONEY_REPORT, "title": "Money", "tier": "standard"}
        return make_spec(task_types=[kind], schedules=[rule])

    assert module.days_covered(spec("0 9 1 * *")) == 30
    assert module.days_covered(spec("0 9 * * 1")) == 7
