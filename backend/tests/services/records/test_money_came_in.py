"""S7-11 and S7-12: the owner notes that a customer paid, and the reminder names the bill."""

import threading
import uuid
from datetime import timedelta

import pytest
from studio import set_day
from till import TODAY, USER, Till

from app.core.errors import AppError, ValidationFailedError
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.services.records import ledger
from app.services.records.receivables import late_payments, money_came_in, open_bills
from app.workforce.reminders import PAYMENT_REMINDERS, find_mistakes, plain_text
from conftest import csrf_headers, login, make_company, make_staff, make_user


@pytest.fixture
def till(company_id, monkeypatch) -> Till:
    set_day(monkeypatch, TODAY)
    return Till(company_id)


def bill(till, name="Meera", amount_minor=50_000, days_ago=20, reference="Invoice 7"):
    return ledger.record_receivable(
        till.company_id,
        amount_minor,
        contact_id=till.person(name).id,
        category="sales",
        on=TODAY - timedelta(days=days_ago),
        description="Sale",
        reference=reference,
        actor=USER,
    )


def paid(till, entry, amount_minor, **more):
    more = {"on": TODAY, "actor": USER} | more
    return money_came_in(till.company_id, entry.id, amount_minor, **more)


def test_all_or_a_part_can_be_paid_and_never_more_than_is_open(till):
    entry = bill(till)
    assert paid(till, entry, 20_000).description == "Payment: Invoice 7"
    with pytest.raises(AppError) as refused:
        paid(till, entry, 30_001)
    assert refused.value.code == "more_than_owed"
    [still_open] = open_bills(till.company)
    assert (still_open.bill.open_minor, still_open.is_late, still_open.bill.reference) == (
        30_000,
        True,
        "Invoice 7",
    )
    paid(till, entry, 30_000)
    assert open_bills(till.company) == []
    assert ledger.totals(till.company_id).cash_minor == 50_000


def test_a_day_in_the_future_is_refused(till):
    with pytest.raises(ValidationFailedError, match="future"):
        paid(till, bill(till), 1, on=TODAY + timedelta(days=1))


def test_a_double_click_counts_once_also_when_it_paid_everything(app, till):
    entry_id, company_id, request_id = bill(till).id, till.company_id, uuid.uuid4()
    db.session.commit()
    together = threading.Barrier(4)
    found = []

    def click():
        with app.app_context():
            together.wait(timeout=10)
            entry = money_came_in(
                company_id, entry_id, 50_000, on=TODAY, actor=USER, request_id=request_id
            )
            found.append(entry.id)
            db.session.remove()

    clicks = [threading.Thread(target=click) for _ in range(4)]
    for each in clicks:
        each.start()
    for each in clicks:
        each.join(timeout=30)

    assert len(found) == 4 and len(set(found)) == 1
    assert ledger.totals(company_id).cash_minor == 50_000


def test_bills_stand_in_the_order_of_the_day_to_pay(till):
    till.person("Slow", pay_within_days=60)
    bill(till, "Slow", days_ago=40)
    bill(till, "Quick", days_ago=10)
    assert [(each.name, each.is_late) for each in open_bills(till.company)] == [
        ("Quick", False),
        ("Slow", False),
    ]


# --- Through the API ------------------------------------------------------------------------------


def test_only_the_owner_sees_bills_and_notes_money(app, owner_client, owner_id, monkeypatch):
    company_id = make_company(app, owner_id)
    set_day(monkeypatch, TODAY)
    with app.app_context():
        entry_id = bill(Till(company_id)).id
        db.session.commit()
        db.session.remove()
    base = f"/api/v1/companies/{company_id}/ledger/open-bills"
    body = {"amount_minor": 10_000, "on": TODAY.isoformat(), "request_id": str(uuid.uuid4())}

    [shown] = owner_client.get(base).get_json()["bills"]
    assert (shown["contact_name"], shown["pay_by"]) == ("Meera", "2026-12-07")
    for _ in range(2):
        answer = owner_client.post(
            f"{base}/{entry_id}/payments", json=body, headers=csrf_headers(owner_client)
        )
        assert answer.status_code == 201, answer.get_json()
    assert owner_client.get(base).get_json()["bills"][0]["open_minor"] == 40_000

    make_staff(app, company_id)
    make_user(app, "bob@example.com")
    for email, status in (("staff@example.com", 403), ("bob@example.com", 404)):
        client = app.test_client()
        login(client, email)
        assert client.get(base).status_code == status
        answer = client.post(
            f"{base}/{entry_id}/payments",
            json=body | {"request_id": str(uuid.uuid4())},
            headers=csrf_headers(client),
        )
        assert answer.status_code == status
    missing = owner_client.post(
        f"{base}/{uuid.uuid4()}/payments", json=body, headers=csrf_headers(owner_client)
    )
    assert missing.status_code == 404


# --- The reminder ---------------------------------------------------------------------------------


def says(text) -> dict:
    return {"reminders": [{"customer": "Customer A", "text": text}], "leave_out": []}


def test_a_reminder_names_the_bill(till):
    bill(till)
    late = late_payments(till.company)
    [meera] = late.to_remind
    assert meera.references == ("Invoice 7",)
    assert plain_text(meera, "INR") == (
        "Hello Meera, a friendly reminder: ₹500 from 23 November (Invoice 7) is not paid yet. "
        "Could you please pay it soon? Thank you!"
    )
    good = "Hello Customer A, Invoice 7 of 23 November over ₹500 is still open. Thank you!"
    assert find_mistakes(late, says(good)) == []
    without = find_mistakes(late, says(good.replace("Invoice 7 of ", "The sale of ")))
    assert without == ["text for Customer A: name Invoice 7."]
    assert find_mistakes(late, says(good + " Also pay Invoice 8."))


def test_the_model_is_told_the_bill_only_if_it_has_a_name(till, monkeypatch):
    asked = []

    def answer(request, route):
        asked.append(request.messages[0].text)
        return {"reminders": [], "leave_out": []}

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
    bill(till, reference="Invoice 7")
    bill(till, "Joseph", reference=None)
    till.hire("payment_reminders")
    till.work(PAYMENT_REMINDERS)
    assert asked[0].count('"bills"') == 1
    assert '"bills": "Invoice 7"' in asked[0]
