"""S2-03: money in, out, held, owed and promised, always calculated from the entries."""

import threading
import uuid
from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models import Event, LedgerEntry
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.records.ledger import Source, Totals
from conftest import make_company

USER = Actor(kind="user", id="1")
DAY = date(2026, 11, 2)


@pytest.fixture
def customer(company_id):
    return create_contact(company_id, kind="customer", name="Meera", actor=USER)


@pytest.fixture
def supplier(company_id):
    return create_contact(company_id, kind="supplier", name="Deccan Wax", actor=USER)


def details(**overrides):
    return {"on": DAY, "description": "Test", "actor": USER} | overrides


def receivable(company_id, contact, amount, **more):
    return ledger.record_receivable(
        company_id, amount, contact_id=contact.id, category="sales", **details(**more)
    )


def commitment(company_id, contact, amount, **more):
    return ledger.record_commitment(
        company_id, amount, contact_id=contact.id, category="supplies", **details(**more)
    )


def test_an_empty_ledger_is_all_zeros(company_id):
    assert ledger.totals(company_id) == Totals(0, 0, 0, 0)


def test_the_worked_example_from_the_sprint_plan(company_id, customer):
    """₹5,000 order: ₹2,000 in advance, delivered, then the rest (sprint-02.md)."""
    order = Source("test_order", uuid.uuid4())
    ledger.record_advance(company_id, 200_000, contact_id=customer.id, source=order, **details())
    assert ledger.totals(company_id) == Totals(200_000, 200_000, 0, 0)
    assert ledger.totals(company_id).yours_minor == 0

    owed = receivable(company_id, customer, 500_000, source=order)
    ledger.earn_advance(
        company_id,
        200_000,
        contact_id=customer.id,
        source=order,
        receivable_id=owed.id,
        **details(),
    )
    assert ledger.totals(company_id) == Totals(200_000, 0, 300_000, 0)
    assert ledger.totals(company_id).yours_minor == 200_000

    ledger.receive_payment(company_id, owed.id, 300_000, **details())
    assert ledger.totals(company_id) == Totals(500_000, 0, 0, 0)


def test_a_refunded_advance_leaves_nothing(company_id, customer):
    ledger.record_advance(company_id, 50_000, contact_id=customer.id, **details())
    ledger.refund_advance(company_id, 50_000, contact_id=customer.id, **details())

    assert ledger.totals(company_id) == Totals(0, 0, 0, 0)


def test_no_more_than_what_is_held_can_be_refunded_or_earned(company_id, customer):
    first, second = (Source("test_order", uuid.uuid4()) for _ in range(2))
    ledger.record_advance(company_id, 50_000, contact_id=customer.id, source=first, **details())

    for use in (ledger.refund_advance, ledger.earn_advance):
        with pytest.raises(AppError, match="more than is held"):
            use(company_id, 50_001, contact_id=customer.id, source=first, **details())
        # Money held for one order cannot pay for another one
        with pytest.raises(AppError, match="more than is held"):
            use(company_id, 1, contact_id=customer.id, source=second, **details())


def test_a_commitment_is_not_spending_until_it_is_paid(company_id, supplier):
    ledger.record_income(company_id, 100_000, category="owner_funds", **details())
    promise = commitment(company_id, supplier, 60_000)
    assert ledger.totals(company_id) == Totals(100_000, 0, 0, 60_000)

    ledger.pay_commitment(company_id, promise.id, 20_000, **details())
    assert ledger.totals(company_id) == Totals(80_000, 0, 0, 40_000)
    assert ledger.open_minor(company_id, promise.id) == 40_000

    ledger.pay_commitment(company_id, promise.id, 40_000, **details())
    assert ledger.totals(company_id) == Totals(40_000, 0, 0, 0)


def test_paying_more_than_is_owed_is_refused(company_id, customer, supplier):
    owed = receivable(company_id, customer, 10_000)
    promise = commitment(company_id, supplier, 10_000)
    ledger.receive_payment(company_id, owed.id, 4_000, **details())

    with pytest.raises(AppError, match="more than is still owed"):
        ledger.receive_payment(company_id, owed.id, 6_001, **details())
    with pytest.raises(AppError, match="more than is still owed"):
        ledger.pay_commitment(company_id, promise.id, 10_001, **details())
    assert ledger.totals(company_id) == Totals(4_000, 0, 6_000, 10_000)


def test_a_payment_must_match_the_kind_of_promise(company_id, customer, supplier):
    owed = receivable(company_id, customer, 10_000)
    promise = commitment(company_id, supplier, 10_000)

    with pytest.raises(NotFoundError):
        ledger.pay_commitment(company_id, owed.id, 1, **details())
    with pytest.raises(NotFoundError):
        ledger.receive_payment(company_id, promise.id, 1, **details())


def test_a_promise_can_be_cancelled_only_while_nothing_is_paid(company_id, supplier):
    first, second = commitment(company_id, supplier, 100), commitment(company_id, supplier, 200)
    ledger.pay_commitment(company_id, second.id, 50, **details())

    ledger.cancel_promise(company_id, first.id, actor=USER)
    assert ledger.totals(company_id).promised_minor == 150
    with pytest.raises(AppError, match="was cancelled"):
        ledger.pay_commitment(company_id, first.id, 1, **details())
    with pytest.raises(AppError, match="already paid"):
        ledger.cancel_promise(company_id, second.id, actor=USER)


@pytest.mark.parametrize("amount", [0, -100, 10.5, True, "100"])
def test_amounts_are_positive_whole_paise(company_id, amount):
    with pytest.raises(ValidationFailedError, match="amount must be"):
        ledger.record_income(company_id, amount, category="sales", **details())


def test_other_currencies_and_unknown_categories_are_refused(company_id):
    with pytest.raises(ValidationFailedError, match="keeps its money in INR, not USD"):
        ledger.record_income(company_id, 100, category="sales", currency="USD", **details())
    with pytest.raises(ValidationFailedError, match="no ledger category"):
        ledger.record_expense(company_id, 100, category="candles", **details())
    with pytest.raises(ValidationFailedError, match="their own functions"):
        ledger.record_income(company_id, 100, category="customer_advance", **details())


def test_the_database_itself_refuses_a_negative_amount(company_id):
    entry = ledger.record_income(company_id, 100, category="sales", **details())
    entry.amount_minor = -100

    with pytest.raises(IntegrityError, match="amount_positive"):
        db.session.commit()
    db.session.rollback()


def test_balances_per_customer_largest_first(company_id, customer):
    other = create_contact(company_id, kind="customer", name="Zoya", actor=USER)
    paid_up = create_contact(company_id, kind="customer", name="Paid up", actor=USER)
    receivable(company_id, customer, 1_000)
    big = receivable(company_id, other, 9_000)
    ledger.receive_payment(company_id, big.id, 2_000, **details())
    done = receivable(company_id, paid_up, 500)
    ledger.receive_payment(company_id, done.id, 500, **details())

    balances = ledger.customer_balances(company_id)

    assert [(b.name, b.owed_to_you_minor) for b in balances] == [("Zoya", 7_000), ("Meera", 1_000)]


def test_totals_as_they_were_on_an_earlier_day(company_id):
    for day, amount in ((1, 100), (2, 200), (3, 400)):
        on = date(2026, 11, day)
        ledger.record_income(company_id, amount, category="sales", **details(on=on))

    assert ledger.totals(company_id, until=date(2026, 11, 2)).cash_minor == 300


def test_companies_never_see_each_others_money(app, company_id, owner_id, customer):
    other = make_company(app, owner_id, name="Other")
    owed = receivable(company_id, customer, 1_000)
    ledger.record_income(company_id, 5_000, category="sales", **details())

    assert ledger.totals(other) == Totals(0, 0, 0, 0)
    assert ledger.list_entries(other).items == []
    with pytest.raises(NotFoundError):
        ledger.receive_payment(other, owed.id, 1, **details())
    with pytest.raises(NotFoundError):
        receivable(other, customer, 1_000)


def test_paging_shows_newest_first_and_each_entry_once(company_id):
    for number in range(1, 8):
        # Several entries share a day
        on = date(2026, 11, 1 + number // 3)
        ledger.record_income(company_id, number, category="sales", **details(on=on))

    amounts, cursor = [], None
    while True:
        page = ledger.list_entries(company_id, cursor=cursor, limit=3)
        amounts += [entry.amount_minor for entry in page.items]
        cursor = page.next_cursor
        if cursor is None:
            break

    assert amounts == [7, 6, 5, 4, 3, 2, 1]


def test_an_old_entry_has_an_event_dated_that_day(company_id):
    ledger.record_income(company_id, 100, category="sales", **details(reference="UPI-42"))

    entry = db.session.query(LedgerEntry).one()
    event = db.session.query(Event).filter_by(type="ledger.entry_recorded").one()
    assert entry.attributes == {"reference": "UPI-42"}
    assert event.occurred_at.date() == DAY
    assert event.payload["amount_minor"] == 100


def test_two_payments_at_once_cannot_both_take_the_last_rupee(app, company_id, customer):
    owed_id = receivable(company_id, customer, 10_000).id
    db.session.remove()
    start, results = threading.Barrier(2), []

    def pay():
        with app.app_context():
            start.wait()
            try:
                ledger.receive_payment(company_id, owed_id, 10_000, **details())
                results.append("paid")
            except AppError as error:
                results.append(error.code)
            finally:
                db.session.remove()

    threads = [threading.Thread(target=pay) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert sorted(results) == ["more_than_owed", "paid"]
    assert ledger.totals(company_id).cash_minor == 10_000
