"""S2-11 and S2-12: simulated history is repeatable, and stock and cash reconcile.

The long runs are marked ``slow``; ``pytest -m "not slow"`` skips them while you work.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text, update

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models import AuditEntry, Company, Contact, Event, LedgerEntry
from app.packs.inventory.insights import stock_status
from app.packs.inventory.models import (
    Item,
    PurchaseOrder,
    SalesOrder,
    StockMovement,
    SupplierPrice,
)
from app.packs.inventory.reconcile import check_records
from app.packs.inventory.stock import stock_levels
from app.scenarios.loader import Loaded, compare_with_book, load_scenario, simulate_into
from app.scenarios.simulator import Simulator
from app.scenarios.spec import load_spec
from app.services.records import ledger
from conftest import PASSWORD, make_company

UNTIL = date(2025, 12, 13)
SYSTEM = Actor.system()


def load(owner_id: int, days: int, seed: int) -> Loaded:
    return load_scenario(owner_id, "candle_studio", actor=SYSTEM, days=days, seed=seed, until=UNTIL)


def problems(checks) -> list[str]:
    return [f"{check.name}: {problem}" for check in checks for problem in check.problems]


def count(model, *where) -> int:
    return db.session.scalar(select(func.count()).select_from(model).where(*where))


# --- The run ------------------------------------------------------------------------------


def fingerprint(loaded: Loaded) -> dict:
    """Everything that should repeat, without ids, which are always new."""
    company_id = loaded.company.id
    names = {
        item.id: item.name
        for item in db.session.scalars(select(Item).where(Item.company_id == company_id))
    }
    entries = db.session.execute(
        select(LedgerEntry.entry_date, LedgerEntry.kind, LedgerEntry.amount_minor)
        .where(LedgerEntry.company_id == company_id)
        .order_by(LedgerEntry.seq)
    )
    return {
        "totals": ledger.totals(company_id),
        "stock": {names[key]: value for key, value in stock_levels(company_id).items()},
        # One payout covers its orders in id order, so only the order may differ
        "entries": sorted(tuple(entry) for entry in entries),
        "orders": dict(loaded.summary.orders_by_month),
    }


def test_the_same_seed_gives_the_same_history(ctx, owner_id):
    first, again, other = load(owner_id, 20, 5), load(owner_id, 20, 5), load(owner_id, 20, 6)

    assert first.company.id != again.company.id
    assert fingerprint(first) == fingerprint(again)
    assert fingerprint(first) != fingerprint(other)
    assert problems([*first.checks, *again.checks, *other.checks]) == []


def test_a_month_reconciles_and_leaves_a_proper_history(ctx, owner_id):
    loaded = load(owner_id, 30, 3)
    company_id = loaded.company.id

    assert problems(loaded.checks) == []
    assert all(check.compared for check in loaded.checks), "every check looked at something"
    assert (loaded.start, loaded.end) == (date(2025, 11, 14), UNTIL)
    assert loaded.company.is_sample

    # Real records, marked as made up, each with its audit row and event
    for model in (Contact, Item, LedgerEntry, StockMovement, SalesOrder, PurchaseOrder):
        assert count(model, model.company_id == company_id) > 0
        assert count(model, model.company_id == company_id, model.data_origin != "generated") == 0
    entries = count(LedgerEntry, LedgerEntry.company_id == company_id)
    recorded = "ledger.entry_recorded"
    assert count(AuditEntry, AuditEntry.action == recorded) == entries
    assert count(Event, Event.type == recorded) == entries
    # Old news: the dispatcher must not react to it (D23)
    assert count(Event, Event.company_id == company_id, Event.dispatched_at.is_(None)) == 0
    emails = db.session.scalars(select(Contact.email).where(Contact.company_id == company_id))
    assert all(email.endswith("example.com") for email in emails)
    assert loaded.company.settings["scenario"]["seed"] == 3


@pytest.mark.slow
def test_half_a_year_reconciles(ctx, owner_id):
    assert problems(load(owner_id, 180, 2).checks) == []


@pytest.mark.slow
def test_a_year_has_a_peak_and_every_incident_can_be_found(ctx, owner_id):
    loaded = load(owner_id, 365, 1)
    company_id, incidents = loaded.company.id, loaded.summary.incidents

    assert problems(loaded.checks) == []

    # The peak month is 3 to 5 times a summer month (H1)
    by_month = loaded.summary.orders_by_month
    summer = sum(by_month[f"2025-{month:02}"] for month in range(4, 9)) / 5
    assert 3 <= max(by_month.values()) / summer <= 5

    spec, _ = load_spec("candle_studio")
    assert set(incidents) == {incident.kind for incident in spec.incidents}
    ids = {
        record.name: record.id
        for model in (Contact, Item)
        for record in db.session.scalars(select(model).where(model.company_id == company_id))
    }

    # A jar costs more from one day on
    prices = db.session.scalars(
        select(SupplierPrice)
        .where(SupplierPrice.item_id == ids["Glass jar"])
        .where(SupplierPrice.supplier_id == ids["Kaanch Ghar Jars and Boxes"])
        .order_by(SupplierPrice.valid_from)
    ).all()
    assert [price.price_minor for price in prices] == [3500, 4480]
    assert prices[1].valid_from == incidents["price_jump"]["day"]

    # The wax trader was paused with an order open, so that order came late
    late = db.session.get(PurchaseOrder, incidents["supplier_paused"]["order_id"])
    arrived = db.session.scalar(
        select(StockMovement.moved_on).where(StockMovement.source_id == late.id).limit(1)
    )
    assert late.supplier_id == ids["Saat Rang Wax Traders"]
    assert late.expected_at < incidents["supplier_paused"]["until"] < arrived

    # The marketplace still keeps money from more than two weeks ago
    unpaid = ledger.open_by_source(
        company_id,
        "receivable",
        "inv_sales_order",
        db.session.scalars(
            select(SalesOrder.id).where(
                SalesOrder.payer_id == ids["Haat Online Marketplace"],
                SalesOrder.status == "delivered",
                SalesOrder.ordered_on < UNTIL - timedelta(days=14),
            )
        ).all(),
    )
    assert sum(unpaid.values()) > 0

    # A customer paid half, and the next order waits for a decision
    half = incidents["half_payment"]
    owed = ledger.open_by_source(company_id, "receivable", "inv_sales_order", [half["order_id"]])
    assert owed == {half["order_id"]: half["unpaid"]}
    second = db.session.get(SalesOrder, half["second_order_id"])
    assert (second.status, second.customer_id) == ("confirmed", ids["Joseph Fernandes"])

    # An advance is held for a job that is not done
    advance = incidents["advance_order"]
    source = ledger.Source("inv_sales_order", advance["order_id"])
    assert ledger.held_for(company_id, source=source) == advance["advance"] > 0

    # Nobody reordered the wax, and it runs low
    wax = db.session.get(Item, ids["Soy wax"])
    assert stock_status(company_id, [wax], on=UNTIL)[wax.id].reorder
    ordered_since = db.session.scalar(
        select(func.count())
        .select_from(StockMovement)
        .where(StockMovement.item_id == wax.id, StockMovement.reason == "purchase")
        .where(StockMovement.moved_on > incidents["missed_restock"]["day"] + timedelta(days=14))
    )
    assert ordered_since == 0


def test_a_workshop_that_cannot_keep_up_cancels_and_refunds(ctx, company_id):
    """Late orders are cancelled and advances returned, and the books still agree."""
    spec, archetype = load_spec("candle_studio")
    slow = spec.model_copy(update={"pieces_made_per_day": 1, "incidents": []})
    start = UNTIL - timedelta(days=34)

    simulator = Simulator(company_id, slow, archetype, start=start, end=UNTIL, seed=1, actor=SYSTEM)
    simulator.run()

    assert simulator.summary.cancelled > 0
    refunds = (LedgerEntry.kind == "expense", LedgerEntry.category == "customer_advance")
    assert count(LedgerEntry, *refunds) > 0
    assert problems([*compare_with_book(simulator), *check_records(company_id)]) == []


# --- Who may be simulated -----------------------------------------------------------------


def test_a_real_company_is_refused(app, ctx, owner_id):
    real = make_company(app, owner_id, is_sample=False)

    with pytest.raises(AppError, match="sample company") as refused:
        simulate_into(real, "candle_studio", actor=SYSTEM, days=5, until=UNTIL)

    assert refused.value.code == "not_a_sample"
    assert count(Contact) == count(LedgerEntry) == 0


def test_a_company_with_records_is_refused(ctx, shop):
    with pytest.raises(AppError) as refused:
        simulate_into(shop.company_id, "candle_studio", actor=SYSTEM, days=5, until=UNTIL)

    assert refused.value.code == "not_empty"


@pytest.mark.parametrize(
    "wrong", [{"days": 0}, {"days": 731}, {"days": 5, "until": date(2999, 1, 1)}]
)
def test_a_wrong_period_saves_nothing(ctx, owner_id, wrong):
    with pytest.raises(ValidationFailedError):
        load_scenario(owner_id, "candle_studio", actor=SYSTEM, **wrong)

    assert count(Company) == 0


def test_a_failure_half_way_saves_nothing(ctx, owner_id, monkeypatch):
    def broken(self, day):
        raise RuntimeError("power cut")

    monkeypatch.setattr(Simulator, "_pay_monthly_costs", broken)
    with pytest.raises(RuntimeError, match="power cut"):
        load(owner_id, 5, 1)

    assert count(Company) == count(LedgerEntry) == count(Event) == 0


# --- Reconciliation can fail --------------------------------------------------------------


def test_every_kind_of_tampering_is_found_and_named(ctx, owner_id):
    """One record is changed behind the services' back, then put back, one at a time."""
    company_id = load(owner_id, 20, 4).company.id
    assert problems(check_records(company_id)) == []

    def one(model, *where):
        return db.session.scalars(
            select(model).where(model.company_id == company_id, *where).limit(1)
        ).one()

    sold = one(StockMovement, StockMovement.reason == "sale")
    used = one(StockMovement, StockMovement.reason == "production", StockMovement.quantity < 0)
    opening = one(StockMovement, StockMovement.reason == "adjustment")
    rent = one(LedgerEntry, LedgerEntry.category == "rent")
    owed = one(LedgerEntry, LedgerEntry.kind == "receivable")
    paid = one(LedgerEntry, LedgerEntry.kind == "income", LedgerEntry.settles_id.is_not(None))
    waiting = one(SalesOrder, SalesOrder.status == "confirmed")
    bought = one(PurchaseOrder, PurchaseOrder.status == "received")

    def change(model, record_id: uuid.UUID, **values):
        return update(model).where(model.id == record_id).values(**values)

    def remove(model, record_id: uuid.UUID):
        return model.__table__.delete().where(model.__table__.c.id == record_id)

    cases = [
        (change(StockMovement, sold.id, quantity=sold.quantity - 1), str(sold.source_id)),
        (change(StockMovement, used.id, quantity=used.quantity * 2), str(used.source_id)),
        (change(StockMovement, opening.id, quantity=Decimal("0.5")), str(opening.item_id)),
        (remove(StockMovement, sold.id), str(sold.source_id)),
        (change(LedgerEntry, rent.id, amount_minor=rent.amount_minor + 1), str(rent.id)),
        (change(LedgerEntry, rent.id, category="marketing"), str(rent.id)),
        (change(LedgerEntry, rent.id, entry_date=UNTIL - timedelta(days=1)), str(rent.id)),
        (remove(LedgerEntry, rent.id), str(rent.id)),
        (change(LedgerEntry, owed.id, status="cancelled"), str(owed.source_id)),
        (change(LedgerEntry, paid.id, amount_minor=paid.amount_minor * 9), str(paid.id)),
        (change(SalesOrder, waiting.id, status="delivered"), str(waiting.id)),
        (change(SalesOrder, waiting.id, total_minor=1), str(waiting.id)),
        (change(PurchaseOrder, bought.id, status="ordered"), str(bought.id)),
    ]
    for statement, record_id in cases:
        with db.session.begin_nested() as savepoint:
            db.session.execute(statement.execution_options(synchronize_session=False))
            db.session.expire_all()
            found = problems(check_records(company_id))
            savepoint.rollback()
        db.session.expire_all()
        shown = str(statement.compile(compile_kwargs={"literal_binds": False}))
        assert found, f"not noticed: {shown}"
        assert any(record_id in problem for problem in found), f"{shown}: not named in {found}"

    assert problems(check_records(company_id)) == []


# --- The commands -------------------------------------------------------------------------


@pytest.mark.parametrize("days_ago", [0, 1, 2, 4, 8, 15])
def test_somebody_is_late_with_paying_on_any_day(app, ctx, owner_id, days_ago, monkeypatch):
    """S5-18: whoever loads the sample finds work for the payment reminders."""
    from app.services.company.companies import today_in
    from app.services.records import receivables
    from app.services.records.receivables import late_payments

    company = db.session.get_one(Company, make_company(app, owner_id))
    day = today_in(company) - timedelta(days=days_ago)
    simulate_into(company.id, "candle_studio", actor=Actor.system(), until=day)
    monkeypatch.setattr(receivables, "today_in", lambda company: day)

    late = late_payments(company)

    assert late.to_remind
    agreed = {c.name: c.pay_later_days for c in load_spec("candle_studio")[0].customers}
    for customer in late.to_remind:
        assert customer.agreed_days == (agreed[customer.name] or 14)


def test_load_scenario_and_reconcile_commands(app, clean_db):
    runner = app.test_cli_runner()
    runner.invoke(args=["create-user", "cli@example.com", "--password", PASSWORD])

    loaded = runner.invoke(
        args=["load-scenario", "cli@example.com", "--days", "15", "--until", UNTIL.isoformat()]
    )
    assert loaded.exit_code == 0, loaded.output
    assert "Kumudini Candle Studio, " in loaded.output
    assert "Stock and cash reconcile." in loaded.output
    assert loaded.output.isascii(), "some Windows consoles cannot print the rupee sign"

    with app.app_context():
        company_id = db.session.scalar(select(Company.id))
        db.session.remove()
    fine = runner.invoke(args=["reconcile", str(company_id)])
    assert fine.exit_code == 0, fine.output
    assert "All records agree." in fine.output

    with app.app_context():
        db.session.execute(
            text("update ledger_entries set amount_minor = 5 where category = 'owner_funds'")
        )
        db.session.commit()
    wrong = runner.invoke(args=["reconcile", str(company_id)])
    assert wrong.exit_code == 1
    assert "Opening balance from the owner" in wrong.output
    assert "The records do not agree." in wrong.output


def test_the_commands_explain_what_is_wrong(app, clean_db):
    runner = app.test_cli_runner()

    nobody = runner.invoke(args=["load-scenario", "nobody@example.com"])
    assert nobody.exit_code == 1
    assert "create-user nobody@example.com" in nobody.output

    runner.invoke(args=["create-user", "cli@example.com", "--password", PASSWORD])
    unknown = runner.invoke(args=["load-scenario", "cli@example.com", "--scenario", "bakery"])
    assert unknown.exit_code == 1
    assert "candle_studio" in unknown.output

    missing = runner.invoke(args=["reconcile", str(uuid.uuid4())])
    assert missing.exit_code == 1
