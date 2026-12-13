"""S5-09 and S5-10: probation, pause, going on, letting go, and what the profile tells."""

from datetime import timedelta

import pytest
from office import USER, Office
from sqlalchemy import func, select
from till import TODAY, Till

from app.core.errors import AppError, NotFoundError, ValidationFailedError
from app.extensions import db
from app.models.control import Approval
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import Run, RunStep, Task, Trigger
from app.models.workforce import EmployeeSpec
from app.services import receivables
from app.services.asking import requests_to
from app.services.employees import evidence, mark_work, possible_steps, take_step
from app.services.org import get_org_graph
from app.services.policies import set_rule
from app.services.tasks import ask_for_work, now_utc
from app.services.tick import run_tick
from app.workforce.reminders import PAYMENT_REMINDERS


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(receivables, "today_in", lambda company: TODAY)


@pytest.fixture
def office(company_id, sent_jobs, monkeypatch) -> Office:
    office = Office(company_id, sent_jobs, monkeypatch)
    Till(company_id).owes("Joseph Fernandes", 419_400, days_ago=20)
    return office


@pytest.fixture
def priya(office) -> Member:
    """Hired for payment reminders. Her first work is not done yet."""
    return office.hire()


def step(member, name):
    return take_step(member.company_id, member.id, name, actor=USER)


def first_request(office, priya) -> Approval:
    office.work()
    return db.session.scalars(select(Approval).where(Approval.requested_by_id == priya.id)).one()


@pytest.mark.parametrize("rule", ["allow", "report"])
def test_on_probation_every_change_is_asked_for(office, priya, rule):
    set_rule(office.company_id, tool_key="fin_note_reminders", rule=rule, actor=USER)

    assert first_request(office, priya).status == "pending"


def test_after_probation_the_owners_rules_count(office, priya):
    set_rule(office.company_id, tool_key="fin_note_reminders", rule="report", actor=USER)
    step(priya, "end_probation")

    assert first_request(office, priya).status == "by_rule"


def test_on_probation_a_rule_that_forbids_still_forbids(office, priya):
    set_rule(office.company_id, tool_key="fin_note_reminders", rule="refuse", actor=USER)
    office.work()

    task = db.session.scalars(select(Task).where(Task.assignee_id == priya.id)).one()
    assert task.status == "needs_help"


def test_the_end_of_probation_is_written_down_with_the_evidence(office, priya):
    office.work()
    step(priya, "end_probation")
    step(priya, "end_probation")

    assert priya.status == "active"
    row = db.session.get_one(EmployeeSpec, priya.current_spec_id)
    assert row.status == "active"
    assert row.probation_report["evidence"]["waiting"] == 1
    assert {"started_on", "practice", "ended_on", "ended_by"} <= set(row.probation_report)
    ended = select(func.count()).where(AuditEntry.action == "employee.probation_ended")
    assert db.session.scalar(ended) == 1


def schedule_is_due(priya):
    mine = Trigger.target["member_id"].astext == str(priya.id)
    trigger = db.session.scalars(select(Trigger).where(mine)).one()
    trigger.next_run_at = now_utc() - timedelta(minutes=1)
    db.session.commit()


def tasks_of(member) -> int:
    return db.session.scalar(select(func.count()).where(Task.assignee_id == member.id))


def test_who_is_on_probation_works_by_schedule_and_who_is_paused_does_not(office, priya):
    schedule_is_due(priya)
    run_tick()
    assert tasks_of(priya) == 2

    step(priya, "pause")
    schedule_is_due(priya)
    run_tick()
    assert tasks_of(priya) == 2
    with pytest.raises(AppError, match="Priya is paused"):
        ask_for_work(office.company_id, priya.id, PAYMENT_REMINDERS, actor=USER)

    step(priya, "go_on")
    # A pause does not end the probation
    assert priya.status == "probation"
    step(priya, "end_probation")
    step(priya, "pause")
    step(priya, "go_on")
    assert priya.status == "active"


def test_the_ceo_offers_the_new_work_while_somebody_does_it(office, priya):
    def offered():
        return [each.work.key for each in requests_to(office.member("ceo"))]

    assert PAYMENT_REMINDERS in offered()
    step(priya, "pause")
    assert PAYMENT_REMINDERS not in offered()


def test_who_is_let_go_leaves_the_team_but_not_the_history(office, priya):
    request = first_request(office, priya)
    runs = db.session.scalar(select(func.count()).where(Run.member_id == priya.id))

    step(priya, "let_go")
    step(priya, "let_go")

    assert priya.status == "retired"
    graph = get_org_graph(office.company_id)
    assert priya.id not in [m.id for m in graph.members]
    assert [m.display_name for m in graph.former] == ["Priya"]
    task = db.session.get_one(Task, request.task_id, populate_existing=True)
    assert (task.status, task.status_reason) == (
        "cancelled",
        "Priya does not work here any more.",
    )
    db.session.refresh(request)
    assert request.status == "withdrawn"
    assert db.session.scalar(select(func.count()).where(Run.member_id == priya.id)) == runs > 0
    mine = Trigger.target["member_id"].astext == str(priya.id)
    assert db.session.scalars(select(Trigger.enabled).where(mine)).all() == [False]
    with pytest.raises(AppError, match="does not work here any more"):
        step(priya, "go_on")
    # A card that is still open in another window does nothing
    with pytest.raises(AppError, match="was closed"):
        office_decide(office, request)


def office_decide(office, request):
    from app.services.approvals import decide

    return decide(office.company_id, request.id, "approve", actor=USER)


def test_the_people_below_get_the_manager_above(office, priya):
    manager = office.member("finance_manager")
    assert priya.reports_to_id == manager.id
    below = office.member("sales_manager")
    below.reports_to_id = priya.id
    db.session.commit()

    step(priya, "let_go")

    assert db.session.get_one(Member, below.id, populate_existing=True).reports_to_id == manager.id


@pytest.mark.parametrize(
    ("role", "name", "message"),
    [
        ("ceo", "pause", "You talk to your company through Aditi"),
        ("ceo", "let_go", "You talk to your company through Aditi"),
        ("finance_manager", "let_go", "has a part in a process"),
        ("finance_manager", "end_probation", None),
        ("production_lead", "pause", "has no job in the app"),
        ("sales_manager", "let_go", "has no job in the app"),
    ],
)
def test_some_steps_make_no_sense(office, role, name, message):
    if message is None:
        with pytest.raises(AppError, match="is not on probation"):
            step(office.member(role), name)
        return
    with pytest.raises(AppError, match=message):
        step(office.member(role), name)


def test_the_steps_the_owner_is_offered(office, priya):
    assert possible_steps(priya) == ["end_probation", "pause", "let_go"]
    step(priya, "pause")
    assert possible_steps(priya) == ["go_on", "let_go"]
    assert possible_steps(office.member("ceo")) == []
    assert possible_steps(office.member("finance_manager")) == ["pause"]


# --- The evidence ---------------------------------------------------------------------------------


def test_the_evidence_equals_a_count_of_the_records(office, priya):
    request = first_request(office, priya)
    office_decide(office, request)
    mark_work(office.company_id, request.task_id, "right", actor=USER)
    # The same work again: nobody is late any more, so it ends without a request
    task, _ = ask_for_work(office.company_id, priya.id, PAYMENT_REMINDERS, actor=USER)
    office.work()
    mark_work(office.company_id, task.id, "wrong", note="Meera is late too", actor=USER)
    run_id = db.session.scalars(select(Run.id).where(Run.task_id == request.task_id)).first()
    db.session.add(
        RunStep(
            company_id=office.company_id,
            run_id=run_id,
            seq=99,
            kind="code",
            name="check_answer",
            output={"problems": ["text: wrong amount"]},
            data_origin="system",
        )
    )
    db.session.commit()

    found = evidence(priya)

    assert (found.done, found.approved, found.waiting) == (2, 1, 0)
    assert (found.changed, found.rejected, found.corrected) == (0, 0, 1)
    assert (found.marked_right, found.marked_wrong) == (1, 1)


def test_wrong_needs_a_reason_and_only_finished_work_is_marked(office, priya):
    waiting = first_request(office, priya).task_id
    with pytest.raises(AppError, match="Only finished work"):
        mark_work(office.company_id, waiting, "right", actor=USER)
    with pytest.raises(ValidationFailedError, match="Say what was wrong"):
        mark_work(office.company_id, waiting, "wrong", note="  ", actor=USER)
    with pytest.raises(NotFoundError):
        mark_work(office.company_id, priya.id, "right", actor=USER)
