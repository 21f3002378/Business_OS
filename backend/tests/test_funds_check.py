"""S4-12: what is left after a purchase, without money that belongs to others."""

import json
from datetime import timedelta

import pytest
from sqlalchemy import select
from test_stock_report import TODAY

from app.core.history import Actor
from app.core.task_kinds import PartResult, TaskContext
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.company import Company
from app.models.org import Member
from app.models.work import Task
from app.services.company.specs import get_role, install_spec
from app.services.records import finance as finance_service
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.records.finance import cash_after
from app.services.work.tasks import create_task
from app.workforce import finance
from app.workforce.finance import FUNDS_CHECK, find_mistakes, plain_words
from conftest import make_company

USER = Actor(kind="user", id="1")


class Books:
    """₹10,000 earned, ₹2,000 rent this month. Customers paid ₹3,000 ahead; ₹1,000 is promised."""

    def __init__(self, company_id) -> None:
        self.company_id = company_id
        self._entry(ledger.record_income, 1_000_000, "sales", 5)
        self._entry(ledger.record_expense, 200_000, "rent", 5)

    def _entry(self, write, amount_minor, category, days_ago):
        write(
            self.company_id,
            amount_minor,
            category=category,
            on=TODAY - timedelta(days=days_ago),
            description=category,
            actor=USER,
        )

    def advance(self, amount_minor):
        customer = create_contact(self.company_id, kind="customer", name="Meera", actor=USER)
        ledger.record_advance(
            self.company_id,
            amount_minor,
            contact_id=customer.id,
            on=TODAY,
            description="Paid ahead",
            actor=USER,
        )

    def promise(self, amount_minor):
        supplier = create_contact(self.company_id, kind="supplier", name="Deccan", actor=USER)
        ledger.record_commitment(
            self.company_id,
            amount_minor,
            contact_id=supplier.id,
            category="supplies",
            on=TODAY,
            description="Order",
            actor=USER,
        )

    def check(self, purchase_minor):
        return cash_after(db.session.get_one(Company, self.company_id), purchase_minor)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(finance_service, "today_in", lambda company: TODAY)


@pytest.fixture
def books(company_id) -> Books:
    return Books(company_id)


def test_what_is_left_after_the_purchase(books):
    books.advance(300_000)
    books.promise(100_000)

    check = books.check(150_000)

    assert check.cash_minor == 1_100_000
    assert (check.held_minor, check.promised_minor) == (300_000, 100_000)
    assert (check.left_minor, check.usual_month_minor) == (550_000, 200_000)
    assert check.verdict == "enough"
    assert books.check(650_000).verdict == "tight"
    assert books.check(700_001).verdict == "short"


def test_customers_money_is_never_called_free(books):
    """Research test 31: the model does not even see that the money is in the bank."""
    books.advance(5_000_000)

    seen = json.dumps(
        finance.describe_cash(books.company_id, finance.Purchase(purchase_minor=900_000)),
        ensure_ascii=False,
    )

    assert "₹8,000" in seen
    assert "₹58,000" not in seen
    assert "₹50,000" not in seen
    check = books.check(900_000)
    assert check.verdict == "short"
    assert plain_words(check, "INR")["headline"] == (
        "There is not enough money: ₹1,000 is missing."
    )


@pytest.mark.parametrize(
    ("purchase", "headline", "advice", "about"),
    [
        (150_000, "There is enough: ₹6,500 is left.", "A usual month costs ₹2,000.", None),
        (150_000, "There is enough: ₹6,600 is left.", "Fine.", "₹6,600"),
        (150_000, "There is enough: ₹2,000 is left.", "Fine.", "₹2,000"),
        (150_000, "Yes, there is enough.", "After it, we still have ₹6,500 free to spend.", None),
        (150_000, "Yes, there is enough.", "After it, we still have ₹6,600 to spend.", "₹6,600"),
        (150_000, "We have ₹10,000 free.", "Fine.", "₹10,000"),
        (900_000, "₹1,000 is missing.", "That money is promised.", None),
        (900_000, "Go ahead, it can be paid.", "Fine.", "money is missing"),
        (900_000, "₹9,000 is missing.", "Fine.", "₹9,000"),
    ],
)
def test_what_the_model_says_about_the_money_is_checked(books, purchase, headline, advice, about):
    problems = find_mistakes(books.check(purchase), {"headline": headline, "advice": advice})

    if about is None:
        assert problems == []
    else:
        assert about in " ".join(problems)


def check_with(company_id, member, purchase, monkeypatch) -> tuple[dict, list]:
    requests = []

    def say(request, route):
        requests.append(request)
        return fill(request.output_schema)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(say))
    real = finance.run_funds_check

    def with_a_plan(context: TaskContext) -> dict:
        part = PartResult({"total_minor": purchase}, 1, context.task_id, context.member_id)
        context.parts = {"supply": part}
        return real(context)

    kind = finance.FUNDS_CHECK_KIND
    monkeypatch.setattr(
        "app.engine.execution.get_task_kind",
        lambda key: type(kind)(FUNDS_CHECK, with_a_plan),
    )
    task, _ = create_task(company_id, type=FUNDS_CHECK, title="Check", member=member, actor=USER)
    execute_task(task.id)
    task = db.session.get_one(Task, task.id, populate_existing=True)
    assert task.status == "done", task.status_reason
    return task.result, requests


def test_rohan_asks_once_with_the_facts(books, monkeypatch):
    rohan = db.session.scalars(select(Member).where(Member.role_key == "finance_manager")).one()

    result, requests = check_with(books.company_id, rohan, 150_000, monkeypatch)

    assert (result["left_minor"], result["verdict"]) == (650_000, "enough")
    assert result["words_by"] == "model"
    assert len(requests) == 1


def test_with_nothing_to_pay_no_model_is_asked(books, monkeypatch):
    rohan = db.session.scalars(select(Member).where(Member.role_key == "finance_manager")).one()

    result, requests = check_with(books.company_id, rohan, 0, monkeypatch)

    assert result["headline"] == "There is nothing to pay for."
    assert requests == []


def test_it_works_in_a_company_without_the_inventory_pack(app, ctx, owner_id, monkeypatch):
    company_id = make_company(app, owner_id, template_key="generic_business")
    Books(company_id)
    company = db.session.get_one(Company, company_id)
    member = db.session.scalars(select(Member).where(Member.kind == "ai").limit(1)).one()
    role = get_role("finance_manager")
    install_spec(company, member, role, actor=Actor.system(), data_origin="system")
    db.session.commit()

    result, _ = check_with(company_id, member, 150_000, monkeypatch)

    assert result["left_minor"] == 650_000


def test_money_the_owner_keeps_in_hand_is_not_spent_without_asking(books):
    finance_service.set_keep_in_hand(books.company_id, 300_000, actor=USER)

    assert books.check(400_000).verdict == "enough"
    reserve = books.check(600_000)
    assert (reserve.left_minor, reserve.keep_minor, reserve.verdict) == (
        200_000,
        300_000,
        "reserve",
    )
    assert plain_words(reserve, "INR") == {
        "headline": "It can be paid, but it uses money you keep in hand: only ₹2,000 is left.",
        "advice": "You keep ₹3,000 in hand.",
        "words_by": "code",
    }
    # Money that belongs to others still comes first
    assert books.check(900_000).verdict == "short"
    finance_service.set_keep_in_hand(books.company_id, 0, actor=USER)
    assert books.check(650_000).verdict == "tight"


def test_an_answer_that_forgets_the_money_kept_in_hand_is_refused(books):
    finance_service.set_keep_in_hand(books.company_id, 300_000, actor=USER)
    check = books.check(600_000)

    said = {"headline": "Yes, it can be paid.", "advice": "Fine."}
    assert any("keeps in hand" in p for p in find_mistakes(check, said))
    said = {"headline": "It uses the money you keep in hand.", "advice": "₹2,000 is left."}
    assert find_mistakes(check, said) == []
