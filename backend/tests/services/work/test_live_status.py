"""S6-15: what each AI employee does now, read from the tasks."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.core.task_kinds import HandOut, NeedsHelp, Part
from app.engine.execution import execute_task
from app.extensions import db
from app.models.org import Member
from app.models.work import Task, Trigger
from app.services.work.live_status import OPEN, live_status
from app.services.work.tasks import now_utc
from conftest import OWNER_EMAIL, login, make_company, make_staff, make_user
from crew import KIND

API = "/api/v1"


@pytest.fixture
def team(crew):
    """The CEO asks two colleagues, one after the other."""
    crew.ceo = crew.hire("ceo").id
    crew.neha = crew.hire("procurement_manager").id
    crew.rohan = crew.hire("finance_manager").id
    crew.problem = None

    def work(context):
        if crew.problem and context.input.get("part") == "prices":
            raise crew.problem
        if "part" in context.input or context.parts:
            return {"headline": "Found."}
        raise HandOut(
            [
                Part("prices", crew.neha, KIND, "Restock plan"),
                Part("money", crew.rohan, KIND, "Money check", after=("prices",)),
            ],
            {},
        )

    crew.work = work
    return crew


def now(team) -> dict:
    db.session.expire_all()
    status = live_status(team.company_id, with_money=True)
    team.status = status
    return {member.member_id: member for member in status.members}


def test_everybody_is_free_when_there_is_no_work(team):
    members = now(team)
    assert {members[each].state for each in (team.ceo, team.neha, team.rohan)} == {"free"}
    # "Free" would promise something that an employee without a job description cannot do
    jobless = db.session.scalars(
        select(Member.id).where(
            Member.company_id == team.company_id,
            Member.kind == "ai",
            Member.current_spec_id.is_(None),
        )
    ).all()
    assert jobless and {members[each].state for each in jobless} == {"no_job"}
    assert (team.status.handovers, team.status.processes) == ([], [])
    assert (team.status.recent, team.status.worked_together) == ([], [])


def test_people_have_no_status(team):
    human = Member(
        company_id=team.company_id,
        kind="human",
        display_name="Ravi",
        title="Helper",
        data_origin="system",
    )
    db.session.add(human)
    db.session.commit()
    assert human.id not in now(team)


def test_a_process_can_be_followed_from_the_first_part_to_the_end(team):
    task_id = team.task(team.member("ceo"))
    assert now(team)[team.ceo].state == "working"
    execute_task(task_id)

    members = now(team)
    assert members[team.ceo].state == "with_colleagues"
    assert members[team.ceo].waits_for_ids == [team.neha, team.rohan]
    assert (members[team.neha].state, members[team.neha].given_by_id) == ("working", team.ceo)
    assert members[team.neha].task.title == "Restock plan"
    assert members[team.rohan].state == "comes_next"
    assert [(each.from_id, each.to_id) for each in team.status.handovers] == [
        (team.ceo, team.neha),
        (team.ceo, team.rohan),
    ]
    (process,) = team.status.processes
    assert (process.task.id, process.name) == (task_id, "Test work")
    assert [(step.title, step.status) for step in process.steps] == [
        ("Restock plan", "ready"),
        ("Money check", "pending"),
    ]

    while team.sent:
        execute_task(team.sent.pop(0)[0])
    members = now(team)
    assert {members[each].state for each in (team.ceo, team.neha, team.rohan)} == {"free"}
    assert (team.status.handovers, team.status.processes) == ([], [])


def test_what_was_done_stays_to_be_seen(team):
    """The last finished work, who worked together and what just went from desk to desk."""
    task_id = team.task(team.member("ceo"))
    execute_task(task_id)
    while team.sent:
        execute_task(team.sent.pop(0)[0])

    members = now(team)

    assert members[team.neha].last.task.title == "Restock plan"
    assert members[team.ceo].last.task.id == task_id
    assert members[team.ceo].last.finished_at >= members[team.neha].last.finished_at
    pairs = {(pair.a_id, pair.b_id): pair.times for pair in team.status.worked_together}
    assert pairs == {tuple(sorted((team.ceo, other))): 1 for other in (team.neha, team.rohan)}
    moved = sorted((each.what, each.from_id, each.to_id) for each in team.status.recent)
    assert moved == sorted(
        [
            ("asked", team.ceo, team.neha),
            ("asked", team.ceo, team.rohan),
            ("answered", team.neha, team.ceo),
            ("answered", team.rohan, team.ceo),
        ]
    )


def test_the_next_planned_work_comes_from_the_rules(team):
    later = now_utc() + timedelta(days=3)
    db.session.add(
        Trigger(
            company_id=team.company_id,
            key="monday",
            kind="schedule",
            cron="0 8 * * 1",
            next_run_at=later,
            action="create_task",
            target={"member_id": str(team.neha), "label": "Stock report on Monday"},
            data_origin="system",
        )
    )
    db.session.commit()

    members = now(team)

    assert (members[team.neha].next.label, members[team.neha].next.starts_at) == (
        "Stock report on Monday",
        later,
    )
    assert members[team.rohan].next is None


def test_a_colleague_who_is_stuck_is_seen(team):
    team.problem = NeedsHelp("The price list is missing.")
    execute_task(team.task(team.member("ceo")))
    while team.sent:
        execute_task(team.sent.pop(0)[0])

    members = now(team)
    assert members[team.neha].state == "needs_help"
    assert members[team.ceo].state == "with_colleagues"


@pytest.mark.parametrize(
    ("status", "state"),
    [
        ("ready", "working"),
        ("running", "working"),
        ("pending", "comes_next"),
        ("waiting_children", "with_colleagues"),
        ("waiting_approval", "waits_for_you"),
        ("retry_scheduled", "waiting"),
        ("needs_help", "needs_help"),
        ("done", "free"),
        ("failed", "free"),
        ("cancelled", "free"),
    ],
)
def test_every_state_of_a_task_has_its_meaning(team, status, state):
    team.task(team.member("ceo"))
    db.session.execute(update(Task).values(status=status))
    db.session.commit()
    assert now(team)[team.ceo].state == state


def test_the_most_important_work_is_shown_and_the_rest_is_counted(team):
    ids = [team.task(team.member("ceo"), idempotency_key=status) for status in OPEN]
    for task_id, status in zip(ids, reversed(OPEN), strict=True):
        db.session.execute(update(Task).where(Task.id == task_id).values(status=status))
    db.session.commit()

    ceo = now(team)[team.ceo]
    assert (ceo.state, ceo.task.status, ceo.more) == ("working", "running", len(OPEN) - 1)

    db.session.execute(update(Member).where(Member.id == team.ceo).values(status="paused"))
    db.session.commit()
    assert now(team)[team.ceo].state == "paused"


def test_staff_see_who_works_but_no_reasons_or_amounts(app, client, owner_id):
    company_id = make_company(app, owner_id)
    make_staff(app, company_id)
    with app.app_context():
        member = db.session.scalars(
            db.select(Member).where(Member.company_id == company_id, Member.role_key == "ceo")
        ).one()
        db.session.add(
            Task(
                company_id=company_id,
                type="inv.restock",
                title="Restock",
                assignee_id=member.id,
                created_by_kind="user",
                status="waiting_approval",
                status_reason="Approve ₹404.50?",
                input={},
                data_origin="system",
            )
        )
        db.session.commit()
        db.session.remove()
    login(client, "staff@example.com")

    response = client.get(f"{API}/companies/{company_id}/org/live")

    assert response.status_code == 200
    states = {each["state"] for each in response.get_json()["members"]}
    # The yes is the owner's: staff read whom it waits for, not "Needs you" (review 3)
    assert "waits_for_owner" in states
    assert "waits_for_you" not in states
    # Nor the numbers of the business on the rooms
    assert response.get_json()["rooms"] == []
    # With the point: "404" alone is sometimes part of a random id
    assert "404.50" not in response.get_data(as_text=True)


@pytest.mark.parametrize("path", ["org/live", "stream"])
def test_another_company_is_not_there(app, client, owner_id, path):
    other = make_company(app, make_user(app, "other@example.com"))
    login(client, OWNER_EMAIL)
    for company_id in (other, uuid.uuid4()):
        assert client.get(f"{API}/companies/{company_id}/{path}").status_code == 404


def test_the_company_page_knows_the_lines_and_the_limits(app, owner_client, company_id):
    """A company from a ready-made template has neither."""
    graph = owner_client.get(f"{API}/companies/{company_id}/org/graph").get_json()
    assert (graph["lines"], graph["limits"]) == ([], [])
