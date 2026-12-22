"""S5-15: every morning one brief, for the owner only, with nothing in it that is not true."""

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from office import USER, Office
from sqlalchemy import func, select, update
from till import TODAY, Till

from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import Refused, Transient
from app.engine.tick import run_tick
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.work import RunStep, Task, Trigger
from app.services.company.employees import mark_work, take_step
from app.services.records import receivables
from app.services.talk.briefs import MORNING_BRIEF, look_at_morning, todays_brief
from app.services.work.asking import ask
from app.workforce.brief import describe_morning, find_mistakes, plain_words
from conftest import make_company

GOOD = {
    "headline": "Priya asks you to remind one customer.",
    "advice": "Look at the reminder first. Your team finished 1 task.",
}


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(receivables, "today_in", lambda company: TODAY)


@pytest.fixture(params=["product_maker", "generic_business"])
def office(app, ctx, owner_id, sent_jobs, monkeypatch, request) -> Office:
    """Yesterday somebody was hired; her first reminder waits for the owner."""
    company_id = make_company(app, owner_id, template_key=request.param)
    office = Office(company_id, sent_jobs, monkeypatch)
    Till(company_id).owes("Joseph Fernandes", 419_400, days_ago=20)
    office.hire()
    office.work()
    return office


@pytest.fixture
def says(monkeypatch):
    """What the model writes, and what it was asked."""

    def script(answer):
        asked = []

        def speak(request, route):
            asked.append(request)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(speak))
        return asked

    return script


def company(office) -> Company:
    return db.session.get_one(Company, office.company_id)


def write(office) -> Task:
    """The owner asks the CEO for a brief now."""
    task, _ = ask(office.company_id, office.member("ceo").id, MORNING_BRIEF, actor=USER)
    return office.run(task.id)


def briefs(office) -> int:
    query = select(func.count()).where(Task.type == MORNING_BRIEF)
    return db.session.scalar(query.where(Task.company_id == office.company_id))


def test_one_call_turns_the_records_into_a_brief(office, says):
    asked = says(GOOD)

    task = write(office)

    assert (task.status, len(asked)) == ("done", 1)
    result = task.result
    assert {key: result[key] for key in GOOD} == GOOD
    assert result["words_by"] == "model"
    waiting = db.session.scalars(select(Approval).where(Approval.status == "pending")).one()
    assert result["waiting"] == {
        "total": 1,
        "first": [{"task_id": str(waiting.task_id), "who": "Priya", "text": waiting.summary}],
    }
    # The hire itself is done; the brief does not speak of itself
    assert [line["who"] for line in result["done"]["first"]] == ["Aditi"]
    assert todays_brief(company(office)).id == task.id


def test_every_number_equals_the_records(office):
    morning = look_at_morning(company(office))

    owed = db.session.scalar(
        select(func.count()).where(Task.status.in_(("needs_help", "waiting_approval")))
    )
    assert len(morning.waiting) == owed == 1
    numbers = {number.label: morning.value(number) for number in morning.numbers}
    if company(office).template_key == "generic_business":
        assert numbers == {"Open tasks": "1", "Unpaid invoices": "1", "Cash on hand": "₹0"}
    words = plain_words(morning)
    assert words["headline"] == "One thing waits for you: Remind 1 customer to pay ₹4,194."
    assert "Since yesterday your team finished one task." in words["advice"]
    facts = describe_morning(office.company_id, morning)
    assert find_mistakes(morning, facts, words) == []


@pytest.mark.parametrize(
    ("headline", "wrong"),
    [
        ("Priya wants to remind 1 customer about ₹4,194.", None),
        ("One request waits. Ask Priya about it.", None),
        ("It is quiet on 3 March.", "3 March"),
        ("Priya wants to remind 2 customers.", "'2'"),
        ("A customer owes ₹4,200.", "₹4,200"),
        ("Deepa Rao waits for your answer.", "Deepa Rao"),
        ("You have ₹4,194 of cash.", None),
        ("The stock lasts 12 days.", "12 days"),
        ("", "empty"),
    ],
)
def test_what_the_model_says_is_checked(office, headline, wrong):
    morning = look_at_morning(company(office))
    facts = describe_morning(office.company_id, morning)

    problems = find_mistakes(morning, facts, {"headline": headline, "advice": "Fine."})

    if wrong is None:
        assert problems == []
    else:
        assert wrong in " ".join(problems)


def test_the_amount_of_a_key_number_needs_its_words(office):
    Till(office.company_id).owes("Meera", 50_000, days_ago=1)
    morning = look_at_morning(company(office))
    facts = describe_morning(office.company_id, morning)
    if not any(number.label == "Unpaid invoices" for number in morning.numbers):
        pytest.skip("this kind of business does not watch its invoices")
    # "₹4,694 to collect" stands in the note of the unpaid invoices
    for headline, good in (("₹4,694 is there to collect.", True), ("₹4,694 is profit.", False)):
        problems = find_mistakes(morning, facts, {"headline": headline, "advice": "Fine."})
        assert (problems == []) is good, problems


@pytest.mark.parametrize(
    "answer",
    [
        Transient("busy"),
        Refused("no"),
        {"headline": "You earned ₹99,999.", "advice": "Well done."},
        {"headline": "Only this."},
    ],
)
def test_there_is_a_plain_brief_when_the_model_cannot(office, says, answer):
    asked = says(answer)

    task = write(office)

    assert task.status == "done"
    assert task.result["words_by"] == "code"
    assert task.result["headline"].startswith("One thing waits for you: ")
    if isinstance(answer, dict):
        # Asking again would cost a second call
        assert len(asked) == 1


def test_a_limit_or_a_real_company_is_no_reason_to_have_none(app, office, says, monkeypatch):
    asked = says(GOOD)
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_DAY", 0)

    task = write(office)

    assert (task.status, task.result["words_by"], asked) == ("done", "code", [])


def test_the_names_of_customers_stay_here(office, says):
    task = db.session.scalars(select(Task).where(Task.status == "done")).first()
    db.session.execute(
        update(Task)
        .where(Task.id == task.id)
        .values(result={"headline": "Joseph Fernandes, 98765 43210, owes the most."})
    )
    asked = says(GOOD)

    brief = write(office)

    sent = json.dumps([message.text for message in asked[0].messages])
    assert "a customer, (a phone number), owes the most." in sent
    assert "Joseph" not in sent
    assert "Joseph Fernandes" in brief.result["done"]["first"][0]["text"]


def morning_after(days: int) -> datetime:
    india = ZoneInfo("Asia/Kolkata")
    eight = datetime.now(india).replace(hour=8, minute=0, second=30, microsecond=0)
    return eight + timedelta(days=days)


def test_one_brief_a_day_also_after_a_week_without_the_app(office, says):
    says(GOOD)
    run_tick(morning_after(7))
    run_tick(morning_after(7) + timedelta(minutes=1))
    assert briefs(office) == 1
    office.work()

    # The app came back shortly before eight: the missed one and the one of today
    db.session.execute(
        update(Trigger)
        .where(Trigger.target["task_type"].astext == MORNING_BRIEF)
        .values(next_run_at=morning_after(7))
    )
    db.session.commit()
    asked = says({"headline": "Another one.", "advice": "Words."})
    run_tick(morning_after(7) + timedelta(minutes=2))
    office.work()

    assert briefs(office) == 2
    assert not [each for each in asked if "morning brief" in each.messages[0].text]
    assert todays_brief(company(office)).result["headline"] == GOOD["headline"]


def test_work_that_is_marked_today_is_not_the_work_of_today(office):
    task = db.session.scalars(select(Task).where(Task.status == "done")).first()
    long_ago = func.now() - timedelta(days=9)
    db.session.execute(update(Task).where(Task.id == task.id).values(updated_at=long_ago))
    db.session.commit()

    mark_work(office.company_id, task.id, "right", actor=USER)

    assert look_at_morning(company(office)).done == []


def test_nothing_is_promised_when_nobody_writes(office):
    from app.services.talk.briefs import next_brief_at

    assert next_brief_at(company(office)) is not None
    with pytest.raises(Exception, match="always stays at work"):
        take_step(office.company_id, office.member("ceo").id, "pause", actor=USER)
    db.session.execute(update(Trigger).values(enabled=False))
    assert next_brief_at(company(office)) is None


def test_the_steps_are_there_to_read(office, says):
    says(GOOD)
    write(office)
    names = db.session.scalars(
        select(RunStep.name).where(RunStep.name.in_(("look_at_morning", "check_answer")))
    ).all()
    assert "look_at_morning" in names
