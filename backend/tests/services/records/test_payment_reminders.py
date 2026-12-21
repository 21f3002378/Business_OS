"""S5-03: who pays late, a polite text for each, and one note when the owner agrees."""

import json
from datetime import timedelta

import pytest
from sqlalchemy import select, text
from till import TODAY, Till

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.contact import Contact
from app.models.control import Approval
from app.models.history import AuditEntry
from app.scenarios.simulator import Simulator
from app.scenarios.spec import load_spec
from app.services.records import receivables
from app.services.records.contacts import create_contact, set_contact_status
from app.services.records.receivables import late_payments
from app.services.work.approvals import decide
from app.workforce.reminders import PAYMENT_REMINDERS, find_mistakes, hide_customers, in_this_go
from desk import at_once

USER = Actor(kind="user", id="1")


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(receivables, "today_in", lambda company: TODAY)


@pytest.fixture
def till(company_id) -> Till:
    return Till(company_id)


def names(customers) -> list[str]:
    return [customer.name for customer in customers]


# --- Who is late ----------------------------------------------------------------------------------


def test_late_is_after_the_agreed_days_or_else_after_fourteen(till):
    till.person("Agreed", pay_within_days=30)
    till.person("Must pay at once", pay_within_days=0)
    till.owes("On the last day", 100, days_ago=14)
    till.owes("One day late", 100, days_ago=15)
    till.owes("Agreed", 100, days_ago=30)
    till.owes("Must pay at once", 100, days_ago=1)

    late = late_payments(till.company).to_remind

    assert [(who.name, who.days_late, who.agreed_days) for who in late] == [
        ("Must pay at once", 1, 0),
        ("One day late", 1, 14),
    ]


def test_part_payments_count_and_only_what_is_late_is_asked_for(till):
    half = till.owes("Meera", 50_000, days_ago=40)
    till.pays(half, 20_000)
    paid = till.owes("Meera", 10_000, days_ago=50)
    till.pays(paid, 10_000)
    till.owes("Meera", 7_000, days_ago=3)
    till.owes("Meera", 5_000, days_ago=20)

    [meera] = late_payments(till.company).to_remind

    assert (meera.late_minor, meera.since) == (35_000, TODAY - timedelta(days=40))
    assert meera.days_late == 26


def test_marketplaces_and_archived_customers_get_no_reminder(till):
    till.owes("Bazaar Online", 90_000, days_ago=60, kind="partner")
    till.owes("Gone", 500, days_ago=60)
    set_contact_status(till.company_id, till.people["Gone"], "archived", actor=USER)

    assert late_payments(till.company).to_remind == ()


@pytest.mark.parametrize(("days_ago", "again"), [(0, False), (6, False), (7, True)])
def test_nobody_is_reminded_twice_in_a_week(till, days_ago, again):
    till.owes("Meera", 500, days_ago=60)
    till.person("Meera", last_reminded_on=(TODAY - timedelta(days=days_ago)).isoformat())

    late = late_payments(till.company)

    assert (names(late.to_remind), names(late.reminded)) == (
        (["Meera"], []) if again else ([], ["Meera"])
    )


@pytest.mark.parametrize(("seed", "days"), [(1, 45), (2, 52), (3, 61)])
def test_the_list_equals_a_separate_calculation(company_id, seed, days):
    """Plain SQL, written without the code under test."""
    spec, archetype = load_spec("candle_studio")
    start = TODAY - timedelta(days=days - 1)
    Simulator(
        company_id, spec, archetype, start=start, end=TODAY, seed=seed, actor=Actor.system()
    ).run()
    db.session.commit()

    rows = db.session.execute(
        text(
            "SELECT c.name, sum(e.amount_minor - coalesce(p.paid, 0)) AS open "
            "FROM ledger_entries e JOIN contacts c ON c.id = e.contact_id "
            "LEFT JOIN (SELECT settles_id, sum(amount_minor) AS paid FROM ledger_entries "
            "  WHERE status = 'posted' GROUP BY 1) p ON p.settles_id = e.id "
            "WHERE e.company_id = :c AND e.kind = 'receivable' AND e.status = 'posted' "
            "AND c.kind IN ('customer', 'client') AND e.amount_minor > coalesce(p.paid, 0) "
            "AND CAST(:day AS date) - e.entry_date > "
            "  coalesce(CAST(c.attributes->>'pay_within_days' AS int), 14) GROUP BY 1"
        ),
        {"c": company_id, "day": TODAY},
    ).all()

    late = late_payments(Till(company_id).company)
    assert {(who.name, who.late_minor) for who in late.to_remind} == {
        (row.name, int(row.open)) for row in rows
    }


# --- The texts ------------------------------------------------------------------------------------

GOOD = (
    "Hello {who}, ₹4,194 from our sale on 23 November is still open. "
    "Could you please pay it soon? Thank you!"
)


@pytest.fixture
def joseph(till) -> Till:
    till.owes("Joseph Fernandes", 419_400, days_ago=20)
    return till


def answer(*texts, leave_out=()):
    entries = [{"customer": who, "text": text} for who, text in texts]
    return {"reminders": entries, "leave_out": list(leave_out)}


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        (GOOD, None),
        (GOOD.replace("4,194", "4,914"), "₹4,914"),
        (GOOD.replace("23 November", "25 November"), "25 November"),
        (GOOD.replace("{who}", "Customer B"), "there is no Customer B"),
        (GOOD.replace("{who}", "there"), "greet the customer"),
        (GOOD + " Pay within 3 days.", "'3 days'"),
        (GOOD + " Regards, Meera Candle Shop", "'Meera Candle Shop'"),
        (GOOD + " [Your name]", "nothing to fill in"),
        ("Hello {who}, please pay soon.", "₹4,194 is late"),
    ],
)
def test_wrong_amounts_names_and_dates_in_a_text_are_caught(joseph, text, problem):
    written = answer(("Customer A", text.replace("{who}", "Customer A")))

    problems = find_mistakes(late_payments(joseph.company), written)

    if problem is None:
        assert problems == []
    else:
        assert problem in " ".join(problems)


def test_nobody_may_be_forgotten_doubled_or_left_out_by_the_model(joseph):
    joseph.owes("Meera", 100, days_ago=15)
    late = late_payments(joseph.company)
    text = GOOD.format(who="Customer A")

    missing = find_mistakes(late, answer(("Customer A", text)))
    doubled = find_mistakes(late, answer(("Customer A", text), ("Customer A", text)))
    left_out = find_mistakes(late, answer(("Customer A", text), leave_out=["Customer B"]))

    assert missing == ["reminders: Customer B is missing."]
    assert "reminders: Customer A is listed more than once." in doubled
    assert left_out == ["leave_out: the owner did not speak of Customer B."]


def test_names_in_the_owners_words_are_hidden(joseph):
    joseph.owes("Meera Nair", 100, days_ago=2)
    customers = in_this_go(late_payments(joseph.company))

    hidden = hide_customers(
        "not joseph, and not Meera nair", customers, ["Meera Nair", "Joseph Fernandes"]
    )

    assert hidden == "not Customer A, and not another customer"


# --- The whole work -------------------------------------------------------------------------------


@pytest.fixture
def asked(monkeypatch):
    """What the model was sent. It answers well, and follows "leave out Customer X"."""
    requests = []

    def say(request, route):
        requests.append(request)
        facts = json.loads(request.messages[0].text.split("The facts:\n")[1])
        out = [c["customer"] for c in facts["customers"] if c["customer"] in note_of(facts)]
        return answer(
            *(
                (
                    c["customer"],
                    f"Hello {c['customer']}, {c['is_late_with']} from {c['date_of_the_sale']} "
                    "is open. Please pay soon, thank you!",
                )
                for c in facts["customers"]
                if c["customer"] not in out
            ),
            leave_out=out,
        )

    def note_of(facts):
        return facts.get("owner_wrote", "")

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(say))
    return requests


def waiting(task) -> Approval:
    query = select(Approval).where(Approval.task_id == task.id, Approval.status == "pending")
    return db.session.scalars(query).one()


def test_the_owner_reads_the_texts_and_names_never_reach_the_model(joseph, asked):
    joseph.hire("payment_reminders")

    task = joseph.work(PAYMENT_REMINDERS)

    request = waiting(task)
    assert request.summary == "Remind 1 customer to pay ₹4,194."
    [reminder] = request.card["reminders"]
    assert reminder["text"].startswith("Hello Joseph Fernandes, ₹4,194 from 23 November")
    assert len(asked) == 1
    sent = json.dumps([m.text for m in asked[0].messages]) + asked[0].system
    assert "Joseph" not in sent and "Fernandes" not in sent
    # Nothing is noted before the owner agrees
    assert "last_reminded_on" not in joseph.person("Joseph Fernandes").attributes


def test_approving_twice_notes_it_once(app, joseph, asked):
    joseph.hire("payment_reminders")
    request_id = waiting(joseph.work(PAYMENT_REMINDERS)).id
    company_id = joseph.company_id
    db.session.commit()
    db.session.remove()

    assert at_once(app, company_id, request_id, ["approve"] * 3) == ["approved"] * 3

    assert joseph.person("Joseph Fernandes").attributes["last_reminded_on"] == TODAY.isoformat()
    noted = db.session.scalars(select(AuditEntry).where(AuditEntry.action == "contact.reminded"))
    assert len(noted.all()) == 1
    assert late_payments(joseph.company).to_remind == ()
    # The next time there is nobody to remind, so no model is asked
    before = len(asked)
    task = joseph.work(PAYMENT_REMINDERS)
    assert (task.status, len(asked)) == ("done", before)
    assert task.result["headline"] == "Everybody who is late was reminded in the last 7 days."


def test_who_paid_in_the_meantime_is_not_reminded(joseph, asked):
    joseph.hire("payment_reminders")
    request = waiting(joseph.work(PAYMENT_REMINDERS))
    entry = receivables.ledger.open_entries(joseph.company_id, "receivable")[0]
    joseph.pays(entry, 419_400)

    with pytest.raises(AppError, match="different by now"):
        receivables.check_still_late(joseph.company_id, {entry.contact_id: 419_400})
    after = decide(joseph.company_id, request.id, "approve", actor=USER)

    assert after.status != "approved"
    assert "last_reminded_on" not in joseph.person("Joseph Fernandes").attributes


def test_the_owner_can_leave_a_customer_out(joseph, asked):
    joseph.owes("Meera Nair", 12_000, days_ago=15)
    joseph.hire("payment_reminders")
    task = joseph.work(PAYMENT_REMINDERS)
    assert len(waiting(task).card["reminders"]) == 2

    decide(joseph.company_id, waiting(task).id, "change", reason="Not Joseph", actor=USER)
    execute_task(task.id)

    [left] = waiting(task).card["reminders"]
    assert left["name"] == "Meera Nair"
    assert waiting(task).card["because"] == 'You asked: "Not Joseph"'


def test_when_the_model_writes_nonsense_code_writes_the_text(joseph, monkeypatch):
    monkeypatch.setattr(
        FakeAdapter, "script", staticmethod(lambda request, route: answer(("Customer A", "Pay!")))
    )
    joseph.hire("payment_reminders")

    request = waiting(joseph.work(PAYMENT_REMINDERS))

    assert request.card["reminders"][0]["text"] == (
        "Hello Joseph Fernandes, a friendly reminder: ₹4,194 from 23 November is not paid yet. "
        "Could you please pay it soon? Thank you!"
    )


def test_at_most_five_at_once(till, asked):
    for number in range(7):
        till.owes(f"Customer number {number}", 1_000 + number, days_ago=20 + number)
    till.hire("payment_reminders")

    card = waiting(till.work(PAYMENT_REMINDERS)).card

    assert (len(card["reminders"]), card["later"]) == (5, 2)


def test_a_customer_of_another_company_cannot_be_noted(app, owner_id, joseph):
    from conftest import make_company

    other = make_company(app, owner_id, name="Other")
    stranger = create_contact(other, kind="customer", name="Stranger", actor=USER).id

    with pytest.raises(AppError):
        receivables.check_still_late(joseph.company_id, {stranger: 100})
    receivables.note_reminders(joseph.company_id, {stranger: "Pay"}, actor=USER)

    contact = db.session.get_one(Contact, stranger, populate_existing=True)
    assert contact.attributes == {}


def test_two_lists_on_one_day_never_hold_the_same_customer(joseph, asked):
    joseph.owes("Meera Nair", 12_000, days_ago=15)
    joseph.hire("payment_reminders")
    first = joseph.work(PAYMENT_REMINDERS)
    assert len(waiting(first).card["reminders"]) == 2

    # A second list while the first still waits: nobody is left to put on it
    second = joseph.work(PAYMENT_REMINDERS)

    assert second.status == "done"
    assert second.result["reminders"] == []


def test_a_customer_noted_today_is_not_noted_twice(joseph, asked):
    joseph.hire("payment_reminders")
    contact = joseph.person("Joseph Fernandes")
    texts = {contact.id: "Hello"}

    receivables.note_reminders(joseph.company_id, texts, actor=USER)
    receivables.note_reminders(joseph.company_id, texts, actor=USER)

    noted = db.session.scalars(select(AuditEntry).where(AuditEntry.action == "contact.reminded"))
    assert len(noted.all()) == 1
