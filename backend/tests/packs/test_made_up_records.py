"""S6-10 and S6-11: a described sample company gets made-up records, and can start to work."""

import threading
from datetime import date, timedelta

import pytest
from plans import AGENCY, AGENCY_SAID, DANCE, DANCE_SAID, Aditi, said
from sqlalchemy import func, select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.workflows import start_workflow
from app.extensions import db
from app.models.contact import Contact
from app.models.control import Approval
from app.models.history import Event
from app.models.ledger import LedgerEntry
from app.models.work import Task
from app.packs.client_work.jobs import answer_quote, bills_for, parts_of
from app.packs.client_work.models import Enquiry, Quote
from app.packs.client_work.prices import price_list
from app.packs.inventory import position as position_module
from app.packs.inventory import restock as restock_module
from app.packs.inventory.models import Item
from app.packs.inventory.position import stock_position
from app.scenarios import made_up
from app.scenarios.made_up import (
    ask_to_fill,
    can_fill,
    fill_company_with_records,
    made_up_data,
)
from app.services.company.building_blocks import building_blocks
from app.services.records import ledger
from app.services.records.receivables import late_payments
from app.services.work.approvals import decide
from conftest import make_company, make_user

SYSTEM = Actor.system()
SHOP = "We have a small shop and sell paint, pipes and tools. Builders buy on credit."
SHOP_SAID = said(
    lines=[("resells", "paint, pipes and tools")],
    yes={"inventory": "sell paint, pipes and tools"},
    goods=["paint", "pipes", "tools"],
)
REPAIR = "We repair washing machines at home. We keep belts and door seals in a small room."
REPAIR_SAID = said(
    lines=[("visits", "repair washing machines")],
    yes={"inventory": "We keep belts and door seals"},
    materials=["belts", "door seals"],
)


@pytest.fixture
def aditi(app, ctx, monkeypatch) -> Aditi:
    return Aditi(make_user(app), monkeypatch)


def pottery(aditi):
    return aditi.create(aditi.answer(aditi.read(), "department:inventory"))


def described(aditi, text, says):
    return aditi.create(aditi.answer(aditi.read(text, says)))


def count(model, company_id, *where) -> int:
    query = select(func.count()).select_from(model).where(model.company_id == company_id, *where)
    return db.session.scalar(query)


def work(sent_jobs) -> list[str]:
    """What the worker does with every job."""
    ended = []
    while sent_jobs:
        ended.append(execute_task(sent_jobs.pop(0)[0]))
    return ended


def names_in_stock(company_id) -> set[str]:
    return set(db.session.scalars(select(Item.name).where(Item.company_id == company_id)))


def test_without_named_goods_the_product_is_called_after_the_line_of_business(aditi):
    text = "We run a lunch box service. We cook, and buy vegetables every two days."
    says = said(
        lines=[("makes", "lunch box service")],
        yes={"procurement": "buy vegetables every two days", "inventory": "buy vegetables"},
        materials=["vegetables"],
    )
    company = described(aditi, text, says)
    assert fill_company_with_records(company.id, actor=SYSTEM).problems == []
    names = names_in_stock(company.id)
    assert {"Lunch box service", "Vegetables"} <= names
    assert "Our product" not in names


def test_every_line_of_business_has_bills(ctx):
    data, _ = made_up_data()
    lines = [line.key for line in building_blocks().lines]
    assert sorted(bill.line for bill in data.bills) == sorted(lines)
    assert {way.line for way in data.stock.ways} <= set(lines)
    # Enough names when a company has every line
    assert len(data.people) >= 20


def test_a_company_without_stock_gets_customers_and_money(aditi):
    company = described(aditi, DANCE, DANCE_SAID)
    filled = fill_company_with_records(company.id, actor=SYSTEM)

    assert filled.problems == []
    assert count(Item, company.id) == 0
    totals = ledger.totals(company.id)
    assert totals.cash_minor > 0
    assert totals.owed_to_you_minor > 0
    texts = db.session.scalars(
        select(LedgerEntry.description).where(
            LedgerEntry.company_id == company.id, LedgerEntry.kind == "receivable"
        )
    )
    assert set(texts) == {"Dance class, monthly fee"}
    # Made up, and the dispatcher does not react to it
    assert count(LedgerEntry, company.id, LedgerEntry.data_origin != "generated") == 0
    assert count(Event, company.id, Event.dispatched_at.is_(None)) == 0
    emails = db.session.scalars(select(Contact.email).where(Contact.company_id == company.id))
    assert all(email.endswith("@example.com") for email in emails)


@pytest.mark.parametrize("days_later", range(0, 35, 5))
def test_somebody_is_late_and_something_runs_low_on_any_day(aditi, monkeypatch, days_later):
    """Whichever weekday and day of the month it is when the button is pressed."""
    day = date(2026, 12, 13) + timedelta(days=days_later)
    for module in (
        "app.services.records.receivables",
        "app.packs.inventory.position",
        made_up.__name__,
    ):
        monkeypatch.setattr(f"{module}.today_in", lambda company: day)
    for company in (
        pottery(aditi),
        described(aditi, DANCE, DANCE_SAID),
        described(aditi, AGENCY, AGENCY_SAID),
    ):
        assert fill_company_with_records(company.id, actor=SYSTEM).problems == []
        assert late_payments(company).to_remind, company.template_key
        assert ledger.totals(company.id).cash_minor > 0
        if company.template_key == "product_maker":
            assert stock_position(company).low


@pytest.mark.parametrize(
    ("text", "says", "items"),
    [
        (
            SHOP,
            SHOP_SAID,
            {"Paint", "Paint (storeroom)", "Pipes", "Pipes (storeroom)", "Tools"}
            | {"Tools (storeroom)"},
        ),
        (REPAIR, REPAIR_SAID, {"Customer visit", "Belts", "Door seals"}),
    ],
)
def test_the_items_have_the_names_from_the_text(aditi, text, says, items):
    company = described(aditi, text, says)
    filled = fill_company_with_records(company.id, actor=SYSTEM)

    assert filled.problems == []
    found = set(db.session.scalars(select(Item.name).where(Item.company_id == company.id)))
    assert found == items


def test_a_mixed_company_has_stock_and_bills_for_classes(aditi):
    company = pottery(aditi)
    fill_company_with_records(company.id, actor=SYSTEM)

    names = set(db.session.scalars(select(Item.name).where(Item.company_id == company.id)))
    assert names == {"Clay pots", "Clay", "Packing box"}
    fees = LedgerEntry.description == "Pottery classes, monthly fee"
    assert count(LedgerEntry, company.id, fees) > 10
    # Rent is paid once, not once for each line of business
    rent = select(func.count()).where(
        LedgerEntry.company_id == company.id, LedgerEntry.category == "rent"
    )
    assert db.session.scalar(rent) == 2


def jobs_of(company_id) -> dict[str, tuple]:
    """Client by client: the quote, and which parts are done, invoiced and still to be paid."""
    found = {}
    for quote in db.session.scalars(select(Quote).where(Quote.company_id == company_id)):
        parts = parts_of(company_id, quote.id)
        bills = bills_for(company_id, [part.id for part in parts])
        client = db.session.get_one(Contact, quote.contact_id).name
        found[client] = (
            quote.status,
            sum(part.done_on is not None for part in parts),
            len(parts),
            [bills[part.id]["open_minor"] for part in parts if part.id in bills],
        )
    return found


def test_an_agency_has_clients_at_every_point_of_a_job(aditi, sent_jobs):
    company = described(aditi, AGENCY, AGENCY_SAID)
    sent_jobs.clear()
    filled = fill_company_with_records(company.id, actor=SYSTEM)

    assert filled.problems == []
    assert jobs_of(company.id) == {
        "Blue Door Bakery": ("accepted", 2, 2, [0, 0]),
        "Sunrise Travels": ("accepted", 2, 3, [0, 30_000_00]),
        "Nair Dental Care": ("accepted", 1, 2, [0]),
        "Little Oak School Shop": ("sent", 0, 2, []),
    }
    # The fifth client still waits for a quote, which is the first work in this company
    assert count(Enquiry, company.id) == 5
    late = late_payments(company).to_remind
    assert [(each.name, each.late_minor) for each in late] == [("Sunrise Travels", 30_000_00)]
    # Money for the start of the two jobs that are not finished belongs to the clients
    assert ledger.totals(company.id).held_minor == 30_000_00 + 19_500_00
    # Nobody starts to work because of something that is long over
    assert sent_jobs == []
    assert count(Task, company.id, Task.type == "cw.invoice") == 0
    # Jobs take the place of the plain bills, and the costs are there once
    assert count(LedgerEntry, company.id, LedgerEntry.kind == "receivable") == 5
    assert count(LedgerEntry, company.id, LedgerEntry.category == "rent") == 2


def test_the_price_list_has_the_words_of_the_owner(aditi):
    goods = AGENCY_SAID | {"goods": ["logos", "websites"]}
    company = described(aditi, AGENCY, goods)
    assert fill_company_with_records(company.id, actor=SYSTEM).problems == []
    names = [item.name for item in price_list(company.id)]
    assert names == ["Extra work", "Logos", "Monthly care", "Websites"]


def test_a_name_of_the_owner_can_be_one_of_our_words(ctx):
    slots = made_up_data()[0].projects.price_list
    names = [name for _, name in made_up._price_list(slots, ["monthly care", "Logos", "logos"])]
    assert names == ["Monthly care", "Logos", "Extra work", "Monthly care, other"]


def test_the_next_quote_and_invoice_have_the_next_number(aditi, sent_jobs):
    company = described(aditi, AGENCY, AGENCY_SAID)
    fill_company_with_records(company.id, actor=SYSTEM)
    quote = db.session.scalars(
        select(Quote).where(Quote.company_id == company.id, Quote.status == "sent")
    ).one()
    answer_quote(company.id, quote.id, "accepted", actor=aditi.actor)
    task = db.session.scalars(
        select(Task).where(Task.company_id == company.id, Task.type == "cw.invoice")
    ).one()
    execute_task(task.id)
    approval = db.session.scalars(select(Approval).where(Approval.task_id == task.id)).one()
    decide(company.id, approval.id, "approve", actor=aditi.actor)

    assert parts_of(company.id, quote.id)[0].invoice_number == 6
    assert [p for check in made_up.check_everything(company.id) for p in check.problems] == []


def test_a_maker_with_projects_has_stock_and_jobs(aditi):
    text = "We make chairs and sell them, and we plan interiors. We buy wood from a supplier."
    both = said(
        lines=[("makes", "chairs"), ("projects", "interiors")],
        yes={"procurement": "We buy wood from a supplier"},
        goods=["chairs"],
    )
    company = aditi.create(aditi.answer(aditi.read(text, both), "department:inventory"))
    assert fill_company_with_records(company.id, actor=SYSTEM).problems == []

    assert "Chairs" in names_in_stock(company.id)
    assert "Chairs" not in {item.name for item in price_list(company.id)}
    assert len(jobs_of(company.id)) == 4


def test_without_the_sales_department_projects_are_plain_bills(aditi):
    seen = aditi.answer(aditi.read(AGENCY, AGENCY_SAID))
    company = aditi.create(seen, departments=["finance"])
    assert fill_company_with_records(company.id, actor=SYSTEM).problems == []

    assert count(Enquiry, company.id) == 0
    assert count(LedgerEntry, company.id, LedgerEntry.kind == "receivable") > 3


def test_only_an_empty_sample_can_be_filled(app, aditi):
    real = aditi.read(is_sample=False)
    ticks = ("line:classes", "department:scheduling")
    real = aditi.create(aditi.answer(real, *ticks))
    with pytest.raises(AppError, match="only go into a sample company"):
        fill_company_with_records(real.id, actor=SYSTEM)
    assert not can_fill(real.id)

    # A company from a template has nobody who does this
    old = make_company(app, aditi.user_id)
    assert not can_fill(old)
    with pytest.raises(AppError, match="that you described"):
        ask_to_fill(old, actor=aditi.actor)

    used = described(aditi, DANCE, DANCE_SAID)
    made_up.create_contact(used.id, kind="customer", name="Meera", actor=aditi.actor)
    assert not can_fill(used.id)
    with pytest.raises(AppError, match="already has records"):
        ask_to_fill(used.id, actor=aditi.actor)


def test_the_button_fills_once_and_then_everybody_starts(aditi, sent_jobs):
    company = described(aditi, DANCE, DANCE_SAID)
    sent_jobs.clear()
    assert can_fill(company.id)

    first, is_new = ask_to_fill(company.id, actor=aditi.actor)
    again, is_new_again = ask_to_fill(company.id, actor=aditi.actor)
    assert (first.id, is_new, is_new_again) == (again.id, True, False)
    # The job comes twice, as queues may do
    execute_task(first.id)
    entries = count(LedgerEntry, company.id)
    assert execute_task(first.id) == "skipped"

    assert not can_fill(company.id)
    assert db.session.get_one(Task, first.id).result["days"] == 60
    assert count(LedgerEntry, company.id) == entries
    started = db.session.scalars(
        select(Task.type)
        .where(Task.company_id == company.id, Task.created_by_kind == "system")
        .order_by(Task.created_at)
    ).all()
    assert sorted(started[:2]) == ["fin.money_report", "fin.payment_reminders"]
    # The brief comes last, so that it knows what the others found
    assert started[2:] == ["org.morning_brief"]
    assert "failed for now" not in work(sent_jobs)
    # Asked again afterwards, it is still the same task and nothing new is written
    assert ask_to_fill(company.id, actor=aditi.actor)[0].id == first.id
    assert fill_company_with_records(company.id, actor=SYSTEM) is None


def test_two_workers_at_the_same_moment_fill_it_once(app, aditi):
    company_id = described(aditi, DANCE, DANCE_SAID).id
    db.session.remove()
    ended = []

    def fill():
        with app.app_context():
            ended.append(fill_company_with_records(company_id, actor=SYSTEM) is not None)
            db.session.remove()

    threads = [threading.Thread(target=fill) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(ended) == [False, True]


def test_nothing_stays_when_the_records_do_not_agree(aditi, monkeypatch):
    company = described(aditi, DANCE, DANCE_SAID)
    wrong = made_up.Check("money", problems=["one rupee is missing"])
    monkeypatch.setattr(made_up, "check_records", lambda company_id: [wrong])

    with pytest.raises(RuntimeError, match="one rupee is missing"):
        fill_company_with_records(company.id, actor=SYSTEM)

    assert count(LedgerEntry, company.id) == count(Contact, company.id) == 0
    assert can_fill(company.id)


@pytest.mark.parametrize(("text", "says"), [(None, None), (SHOP, SHOP_SAID)])
def test_the_restock_of_a_described_company_ends_in_one_request(
    aditi, sent_jobs, text, says, monkeypatch
):
    # A fixed Monday: on some other weekdays the made-up business has nothing to reorder
    day = date(2026, 12, 14)
    for module in (position_module, restock_module):
        monkeypatch.setattr(module, "today_in", lambda company: day)
    company = described(aditi, text, says) if text else pottery(aditi)
    fill_company_with_records(company.id, actor=SYSTEM, until=day)
    sent_jobs.clear()

    start_workflow(company.id, "restock", actor=aditi.actor, because="a test")
    work(sent_jobs)

    requests = db.session.scalars(select(Approval).where(Approval.company_id == company.id)).all()
    assert [request.status for request in requests] == ["pending"]
    card = requests[0].card
    low = [item.name for item in stock_position(company).low if not item.on_order]
    assert low
    assert all(name in str(card) for name in low)
    assert requests[0].amount_minor > 0


def test_filling_a_described_sample_also_writes_its_chat_lines(aditi, sent_jobs):
    """S29-02: the rooms of a described sample were empty after "Fill it with made-up records"."""
    from app.models.chat import ChatMessage

    company = described(aditi, AGENCY, AGENCY_SAID)
    task, _ = ask_to_fill(company.id, actor=aditi.actor)
    execute_task(task.id)
    db.session.expire_all()

    assert db.session.scalars(select(ChatMessage).where(ChatMessage.company_id == company.id)).all()
