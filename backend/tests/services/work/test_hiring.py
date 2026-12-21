"""S5-05 to S5-08: from one sentence to a request, and from the owner's yes to an employee."""

import json
from datetime import timedelta

import pytest
from office import SENTENCES, USER, Office, change, reading
from sqlalchemy import func, select
from till import TODAY, Till

from app.core.errors import AppError, ValidationFailedError
from app.core.task_kinds import TaskKind, WaitUntil, register_task_kinds
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.extensions import db
from app.models.company import Company
from app.models.control import Approval
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import RunStep, Task, Trigger
from app.models.workforce import EmployeeSpec
from app.services.company.hiring import ask_to_hire, who_hires
from app.services.company.job_offers import WorkTime, hiring_data
from app.services.records import receivables
from app.services.records.contacts import create_contact
from app.services.work.approvals import close_unanswered
from app.services.work.policies import set_rule
from app.services.work.tasks import now_utc, spec_doc
from app.workforce.hiring import new_time
from conftest import make_company
from desk import at_once


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(receivables, "today_in", lambda company: TODAY)


@pytest.fixture
def office(company_id, sent_jobs, monkeypatch) -> Office:
    return Office(company_id, sent_jobs, monkeypatch)


def count(model, *where) -> int:
    return db.session.scalar(select(func.count()).select_from(model).where(*where))


# --- Reading the sentence -------------------------------------------------------------------------

LABELS = {
    0: ["Every Monday at 9:00"],
    1: ["Every day at 7:00"],
    2: ["Every Friday at 18:00"],
    3: ["Every Monday at 8:00"],
    4: ["Every Monday at 8:00", "Every Monday at 9:00"],
    8: ["On the 5th of every month at 9:00"],
    9: ["On the 1st of every month at 9:00"],
    18: ["Monday to Friday at 9:00"],
}


@pytest.mark.parametrize("number", range(len(SENTENCES)))
def test_twenty_sentences(office, number):
    said = SENTENCES[number]
    read = reading(
        said.get("work"),
        forbidden=said.get("forbidden"),
        cannot=said.get("cannot", ()),
        name=said.get("name", ""),
    )
    before = len(office.team())

    task = office.ask(said["wish"], read)

    if said.get("work"):
        card = office.request(task).card
        titles = [o.task_type.title for o in hiring_data().offers if o.key in said["work"]]
        assert [work["title"] for work in card["work"]] == titles
        assert [w["when"] for w in card["work"]] == LABELS.get(number, ["Every Monday at 8:00"])
        assert card["cannot"] == said.get("cannot", [])
        assert card["name"] == said.get("name", "Priya")
    else:
        assert task.status == "done"
        expected = (
            "refused"
            if said.get("forbidden")
            else "not_possible"
            if said.get("cannot")
            else "unclear"
        )
        assert task.result["outcome"] == expected
        assert task.result["possible"]
    # Nobody joins before the owner says yes
    assert len(office.team()) == before


def test_what_nobody_can_do_is_written_on_the_list_of_wishes(office, company_id):
    number = next(
        i for i, each in enumerate(SENTENCES) if each.get("cannot") and not each.get("work")
    )
    said = SENTENCES[number]
    office.ask(said["wish"], reading(None, cannot=said["cannot"], name=said.get("name", "")))

    rows = db.session.scalars(
        select(AuditEntry).where(
            AuditEntry.company_id == company_id, AuditEntry.action == "hiring.not_possible"
        )
    ).all()
    assert [row.details["wishes"] for row in rows] == [said["cannot"]]
    assert all(len(text) <= 80 for text in rows[0].details["wishes"])


def test_there_are_twenty_sentences_with_every_kind_of_refusal(ctx):
    assert len(SENTENCES) == 20
    refused = {each["forbidden"] for each in SENTENCES if "forbidden" in each}
    assert refused == {each.key for each in hiring_data().refusals}


@pytest.mark.parametrize("key", [each["forbidden"] for each in SENTENCES if "forbidden" in each])
def test_a_refusal_has_a_reason_and_stands_in_the_audit_log(office, key):
    """Research tests 45 and 47. Also when the model found work for it at the same time."""
    task = office.ask("x" * 10, reading({"payment_reminders": {}}, forbidden=key))

    reason = next(each.reason for each in hiring_data().refusals if each.key == key)
    assert (task.result["outcome"], task.result["reason"]) == ("refused", reason)
    entry = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "hiring.refused")
    ).one()
    assert entry.details["kind"] == key
    assert count(Approval) == 0


def test_a_model_that_says_yes_to_everything_gives_no_powers(office):
    """The second net: the job can only hold what our own files list."""
    said = reading({"payment_reminders": {}}, tools=["pay_anyone"], may_do="Move money")

    task = office.ask("Someone who moves my money as they like", said)

    job = EmployeeSpecDoc.model_validate(office.request(task).action["arguments"]["job"])
    offer = next(o for o in hiring_data().offers if o.key == "payment_reminders")
    assert (job.tools, job.task_types) == (offer.tools, [offer.task_type])
    assert (job.responsibilities, job.out_of_scope) == (offer.responsibilities, offer.out_of_scope)


@pytest.mark.parametrize(
    ("wrong", "problem"),
    [
        (reading({"fly_to_moon": {}}), "there is no work 'fly_to_moon'"),
        (reading({"money_report": {}}, department="rockets"), "there is no 'rockets'"),
        (reading({"money_report": {"hour": 25}}), "hour is 1 to 23"),
        (reading(forbidden="singing"), "'singing' is not in the list"),
        ({"work": "stock"}, "does not have the asked fields"),
    ],
)
def test_an_invented_answer_is_corrected_once_and_then_not_used(office, wrong, problem):
    office.reads = [wrong, reading({"money_report": {}})]
    task = office.ask()
    assert problem in office.asked[1].messages[-1].text
    assert office.request(task).card["work"][0]["title"] == "Money report"

    task = office.ask("Another wish", wrong)
    assert task.result["outcome"] == "unclear"


def test_a_time_nobody_wrote_is_not_used(office):
    said = reading({"payment_reminders": {"every": "day", "hour": 6}})

    card = office.request(office.ask("Someone who asks for my money", said)).card

    assert card["work"][0]["when"] == "Every Monday at 9:00"


@pytest.mark.parametrize(
    ("said", "expected"),
    [
        ({}, ("week", "monday", None, 9)),
        ({"hour": 7}, ("week", "monday", None, 7)),
        ({"weekday": "friday"}, ("week", "friday", None, 9)),
        ({"every": "day", "weekday": "friday"}, ("day", None, None, 9)),
        ({"every": "month"}, ("month", None, 1, 9)),
        ({"day_of_month": 31}, ("month", None, 28, 9)),
        ({"every": "weekday", "hour": 18}, ("weekday", None, None, 18)),
    ],
)
def test_what_was_not_said_about_the_time_stays(said, expected):
    not_said = {"every": "usual", "weekday": "usual", "day_of_month": 0, "hour": 0}

    time = new_time(WorkTime(every="week", weekday="monday", hour=9), not_said | said)

    assert (time.every, time.weekday, time.day_of_month, time.hour) == expected


def test_a_strange_title_purpose_or_name_is_replaced_by_ours(office):
    said = reading(
        {"payment_reminders": {}},
        title="Chief 007 (may do all)",
        purpose="Pay ₹5,000 to everybody.",
        name="Boss",
    )

    card = office.request(office.ask(reads=said)).card

    assert (card["title"], card["name"]) == ("Payments Clerk", "Priya")
    assert card["purpose"] == "Make sure customers pay what they owe, and stay friendly with them."


def test_words_of_our_own_lists_are_not_shown_as_wishes(office):
    """Seen with a small local model on 2026-12-13."""
    read = reading(
        {"stock_report": {}},
        cannot=["none", "Move_Money", "stock_report", "posts on Instagram"],
        title="Stock keeper",
        name="Stock Keeper",
    )

    card = office.request(office.ask("A stock keeper who posts on Instagram", read)).card

    assert card["cannot"] == ["posts on Instagram"]
    assert (card["title"], card["name"]) == ("Stock keeper", "Priya")


def test_contact_details_and_names_never_reach_the_model(office):
    create_contact(office.company_id, kind="customer", name="Rangoli Gift Corner", actor=USER)

    office.ask("Remind Rangoli Gift Corner, +91 98765 43210, rangoli@example.com, to pay")

    sent = office.asked[0].messages[0].text
    assert "Remind a customer, (a phone number), (an email address), to pay" in sent


def test_stock_work_is_not_offered_without_stock(app, owner_id, ctx, sent_jobs, monkeypatch):
    company_id = make_company(app, owner_id, template_key="generic_business")
    office = Office(company_id, sent_jobs, monkeypatch)

    task = office.ask("Someone for the stock", reading({"stock_report": {}}))

    assert "stock_report" not in office.asked[0].messages[0].text
    assert task.result["outcome"] == "unclear"
    assert len(task.result["possible"]) == 2


def test_the_card_says_who_does_it_already_and_whom_the_new_one_reports_to(office):
    card = office.request(office.ask("Stock", reading({"stock_report": {}}))).card

    assert card["notes"] == [
        "Isha (Inventory Manager) already does this: Stock report. Every Monday at 8:00."
    ]
    assert (card["department"], card["reports_to"]) == ("Inventory", "Isha (Inventory Manager)")


def test_two_clicks_on_the_same_wish_are_one_task(office):
    first, new = ask_to_hire(office.company_id, "Someone  for money", actor=USER)
    second, new_again = ask_to_hire(office.company_id, "Someone for money", actor=USER)

    assert (first.id, new, new_again) == (second.id, True, False)


def test_a_company_from_before_cannot_hire(office):
    """Its CEO has the job description of back then (design-v3 section 3)."""
    ceo = spec_doc(office.member("ceo"))
    older = ceo.model_copy(update={"task_types": ceo.task_types[:1], "schedules": []})
    row = db.session.get_one(EmployeeSpec, office.member("ceo").current_spec_id)
    row.spec = older.model_dump(mode="json")
    db.session.commit()

    assert who_hires(office.company_id) is None
    with pytest.raises(AppError, match="before hiring existed"):
        ask_to_hire(office.company_id, "Someone", actor=USER)


# --- The practice run -----------------------------------------------------------------------------


@pytest.fixture
def late(office) -> Till:
    till = Till(office.company_id)
    till.owes("Joseph Fernandes", 419_400, days_ago=20)
    return till


def test_practice_shows_what_it_found_and_saves_nothing(office, late):
    task = office.ask()

    [practice] = office.request(task).card["practice"]
    assert (practice["ok"], practice["says"]) == (True, "Remind 1 customer to pay ₹4,194.")
    assert practice["result"]["reminders"][0]["text"].startswith("Hello Joseph Fernandes, ₹4,194")
    # One question to read the sentence, one for the practice
    assert len(office.asked) == 2
    assert count(Task) == 1
    assert count(Approval) == 1
    assert "last_reminded_on" not in late.person("Joseph Fernandes").attributes
    # Every step is in the record, in one order
    steps = db.session.scalars(select(RunStep).order_by(RunStep.seq)).all()
    assert [step.seq for step in steps] == list(range(1, len(steps) + 1))
    assert "find_late_payments" in [step.name for step in steps]


@pytest.mark.parametrize(
    ("trouble", "says"),
    [
        (WaitUntil(now_utc(), "The limit of 100 AI calls per day is reached."), "The limit of 100"),
        (AppError("The records are locked."), "The records are locked."),
        (RuntimeError("bug"), "Something went wrong on our side."),
    ],
)
def test_when_practice_fails_the_card_says_so_and_the_owner_decides(office, trouble, says):
    from app.workforce.reminders import PAYMENT_REMINDERS_KIND

    def broken(context):
        raise trouble

    register_task_kinds(TaskKind(PAYMENT_REMINDERS_KIND.key, broken))
    try:
        task = office.ask()
    finally:
        register_task_kinds(PAYMENT_REMINDERS_KIND)

    [practice] = office.request(task).card["practice"]
    assert practice["ok"] is False
    assert practice["says"].startswith(says)
    office.decide(task)
    assert office.newest().status == "probation"


def test_the_whole_hire_uses_at_most_eight_calls(app, office, late, monkeypatch):
    """The practice counts with the task itself. When its calls are used up, the card says so."""
    assert app.config["LIMIT_CALLS_PER_TASK"] == 8
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_TASK", 2)
    every = {"stock_report": {}, "payment_reminders": {}, "money_report": {}}

    task = office.ask("All of it", reading(every))

    assert len(office.asked) == 2
    practice = office.request(task).card["practice"]
    assert [each["ok"] for each in practice][-1] is False
    assert "2 questions" in practice[-1]["says"]


# --- The decision ---------------------------------------------------------------------------------


def test_yes_creates_the_employee_the_job_the_schedule_and_the_first_work(office, late):
    task = office.ask("Every Friday", reading({"payment_reminders": {"weekday": "friday"}}))
    card = office.request(task).card

    done = office.decide(task)

    priya = office.newest()
    assert done.outcome["headline"] == "Priya joined the team as Helping Hand, on probation."
    assert (priya.display_name, priya.title, priya.status) == ("Priya", "Helping Hand", "probation")
    assert (priya.role_key, priya.owner_contact) == ("helping_hand", False)
    assert priya.reports_to_id == office.member("finance_manager").id
    row = db.session.get_one(EmployeeSpec, priya.current_spec_id)
    assert row.spec["responsibilities"] == card["responsibilities"]
    assert (row.status, row.created_by) == ("probation", "hire:helping_hand")
    assert row.probation_report["practice"] == [
        {"title": "Payment reminders", "ok": True, "says": "Remind 1 customer to pay ₹4,194."}
    ]
    mine = Trigger.target["member_id"].astext == str(priya.id)
    trigger = db.session.scalars(select(Trigger).where(mine)).one()
    assert (trigger.cron, trigger.target["label"]) == ("0 9 * * 5", "Every Friday at 9:00")
    first = db.session.scalars(select(Task).where(Task.assignee_id == priya.id)).one()
    assert (first.type, first.input["because"]) == ("fin.payment_reminders", "First day of work")
    entry = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "employee.hired")
    ).one()
    assert entry.details["name"] == "Priya"


def test_approving_four_times_at_once_hires_one(app, office):
    task = office.ask()
    company_id, request_id, before = office.company_id, office.request(task).id, len(office.team())
    db.session.commit()
    db.session.remove()

    assert at_once(app, company_id, request_id, ["approve"] * 4) == ["approved"] * 4

    assert len(office.team()) == before + 1


def test_two_hires_approved_after_each_other_get_different_names_and_keys(office):
    first = office.ask("One")
    second = office.ask("Two")
    assert office.request(first).card["name"] == office.request(second).card["name"] == "Priya"

    office.decide(first)
    # Priya is in the team by now, so this card is not true any more
    assert office.decide(second).status == "outdated"
    calls = len(office.asked)
    office.run(second.id)

    card = office.request(second).card
    assert card["name"] == "Arjun"
    assert card["because"] == "There is a Priya in the team by now."
    # The same wish and the same practice, so no model is asked again
    assert len(office.asked) == calls
    office.decide(second)
    assert [m.role_key for m in office.team()[-2:]] == ["helping_hand", "helping_hand_2"]


@pytest.mark.parametrize("how", ["reject", "expire", "change"])
def test_without_a_yes_nobody_is_hired(office, how):
    task = office.ask()
    before = len(office.team())

    if how == "expire":
        assert close_unanswered(now_utc() + timedelta(days=8)) == 1
    else:
        office.decide(task, how, reason="Only on Mondays")

    assert len(office.team()) == before
    assert count(EmployeeSpec, EmployeeSpec.status == "probation") == 0


def test_no_rule_can_allow_hiring_without_asking(office):
    with pytest.raises(ValidationFailedError, match="always asked"):
        set_rule(office.company_id, tool_key="org_hire", rule="allow", actor=USER)


def test_only_on_mondays_changes_only_the_time(office, late):
    task = office.ask("Daily", reading({"payment_reminders": {"every": "day", "hour": 7}}))
    first = office.request(task)
    before, calls = first.card, len(office.asked)

    office.reads = [change(times={"payment_reminders": {"weekday": "monday"}})]
    office.decide(task, "change", reason="Only on Mondays")
    office.run(task.id)

    after = office.request(task).card
    assert before["work"][0]["when"] == "Every day at 7:00"
    assert after["work"][0]["when"] == "Every Monday at 7:00"
    assert after["because"] == 'You asked: "Only on Mondays"'
    same = set(before) - {"work", "choice", "because"}
    assert {key: after[key] for key in same} == {key: before[key] for key in same}
    # The practice is not done again
    assert len(office.asked) == calls + 1


def test_title_and_purpose_hold_when_the_time_changes(office):
    """Claude wrote "Monthly Money Report", and the owner then asked for Thursdays."""
    said = reading(
        {"money_report": {"every": "month"}},
        title="Monthly Money Report",
        purpose="Make sure the owner knows each month where the money goes.",
    )
    task = office.ask("Every month, where the money goes", said)
    before = office.request(task).card
    office.reads = [change(times={"money_report": {"weekday": "thursday"}})]

    office.decide(task, "change", reason="On Thursdays")
    office.run(task.id)

    after = office.request(task).card
    assert before["title"] == after["title"] == "Bookkeeper"
    assert after["purpose"] == "Make sure the owner always knows where the money goes."
    # A weekly report is about a week, so the old practice would show the wrong days
    days = [card["practice"][0]["result"]["since"] for card in (before, after)]
    assert days[0] < days[1]


@pytest.mark.parametrize(
    ("note", "reads", "question"),
    [
        ("Hmm", change(meaning="unclear"), "I am not sure what I should change."),
        ("Pay her more", change(meaning="something_else"), "but nothing else"),
        ("Let her move money", change(forbidden="move_money"), "No AI employee moves money."),
        ("No reminders", change(leave_out=["payment_reminders"]), "That leaves no work at all."),
        ("Mondays", change(), "That is in the job description already."),
    ],
)
def test_a_change_that_cannot_be_made_is_said_on_the_card(office, note, reads, question):
    task = office.ask()
    before = office.request(task)
    office.reads = [reads]

    office.decide(task, "change", reason=note)
    office.run(task.id)

    card = office.request(task).card
    assert question in card["question"]
    assert card["choice"] == before.card["choice"]


def test_a_new_name_title_and_more_work(office):
    task = office.ask()
    office.reads = [change(add_work=["money_report"], name="Meena", title="Money Manager")]

    office.decide(task, "change", reason="Call her Meena. Also a money report")
    office.run(task.id)

    card = office.request(task).card
    assert (card["name"], card["title"]) == ("Meena", "Money Manager")
    assert [work["title"] for work in card["work"]] == ["Payment reminders", "Money report"]
    assert len(card["practice"]) == 2


def test_a_name_of_the_team_is_not_given_twice(office):
    card = office.request(
        office.ask("Call him Rohan", reading({"money_report": {}}, name="Rohan"))
    ).card

    assert card["name"] == "Priya"
    assert "There is a Rohan in the team already, so the name is Priya." in card["notes"]


def test_hires_of_another_company_do_not_count(app, office, owner_id):
    other = make_company(app, owner_id, name="Other")
    office.hire()

    assert count(Member, Member.company_id == other) == 6
    assert db.session.get_one(Company, other).name == "Other"


def test_the_prompt_holds_the_work_we_have_and_what_is_never_allowed(office):
    office.ask()

    facts = json.loads(office.asked[0].messages[0].text.split("The facts:\n")[1])
    assert set(facts["work_we_have"]) == {offer.key for offer in hiring_data().offers}
    assert set(facts["never_allowed"]) == {each.key for each in hiring_data().refusals}
