"""S4-03, S4-04: handing parts to colleagues, continuing afterwards, dismissing, replacing."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.core.errors import AppError
from app.core.history import Actor
from app.core.task_kinds import HandOut, NeedsHelp, Part
from app.engine import delegation
from app.engine.delegation import DelegationError, dismiss, parts_of
from app.engine.execution import execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.history import AuditEntry, Event
from app.models.work import Run, Task, TaskDependency
from app.services.work import tasks
from app.services.work.tasks import try_again
from crew import KIND, reload, runs_of

USER = Actor(kind="user", id="1")


@pytest.fixture
def team(crew):
    """A CEO who hands parts to two colleagues, and each colleague's own work."""
    crew.ceo = crew.hire("ceo").id
    crew.neha = crew.hire("procurement_manager").id
    crew.rohan = crew.hire("finance_manager").id
    crew.seen = []
    crew.parts = [part("prices", crew.neha), part("money", crew.rohan, after=("prices",))]
    crew.bad = {}

    def work(context):
        crew.seen.append(
            (context.input.get("part"), {k: p.result for k, p in context.parts.items()})
        )
        problem = crew.bad.get(context.input.get("part"))
        if problem:
            raise problem
        if "part" in context.input:
            return {"found": context.input["part"]}
        if not context.parts:
            raise HandOut(crew.parts, {"why": "I need prices"})
        return {"headline": "All done.", "checkpoint": context.checkpoint}

    crew.work = work
    return crew


def part(key, member_id, **more):
    return Part(key, member_id, KIND, f"Part {key}", **more)


def start(team) -> uuid.UUID:
    task_id = team.task(team.member("ceo"))
    assert execute_task(task_id) == "waiting for colleagues"
    return task_id


def children(team, task_id) -> dict[str, Task]:
    db.session.expire_all()
    return {task.input["part"]: task for task in parts_of(team.company_id, task_id)}


def finish_all(team) -> None:
    """What a worker does: run every job that was sent, until none is left."""
    while team.sent:
        execute_task(team.sent.pop(0)[0])


# --- S4-03: delegation and resume -----------------------------------------------------------


def test_a_task_hands_out_its_parts_and_continues_with_their_results(team):
    task_id = start(team)

    assert (reload(task_id).status, reload(task_id).lease_until) == ("waiting_children", None)
    parts = children(team, task_id)
    assert {k: t.status for k, t in parts.items()} == {"prices": "ready", "money": "pending"}
    assert [t.assignee_id for t in parts.values()] == [team.neha, team.rohan]
    # Only the first part was sent to a worker
    assert team.sent[-1] == (parts["prices"].id, "background")
    assert parts["money"].id not in {sent for sent, _ in team.sent}

    team.sent[:] = team.sent[1:]
    finish_all(team)

    assert team.seen == [
        (None, {}),
        ("prices", {}),
        ("money", {"prices": {"found": "prices"}}),
        (None, {"prices": {"found": "prices"}, "money": {"found": "money"}}),
    ]
    task = reload(task_id)
    assert task.status == "done"
    assert task.result == {"headline": "All done.", "checkpoint": {"why": "I need prices"}}
    assert runs_of(task_id) == [(1, "waiting"), (2, "done")]


def test_every_hand_over_is_an_event(team):
    task_id = start(team)

    rows = db.session.scalars(
        select(Event).where(Event.type == "task.delegated").order_by(Event.seq)
    ).all()

    assert [(e.payload["parent_id"], e.payload["to_member_id"]) for e in rows] == [
        (str(task_id), str(team.neha)),
        (str(task_id), str(team.rohan)),
    ]


def test_a_part_that_needs_help_holds_the_rest_until_it_is_done(team):
    team.bad["prices"] = NeedsHelp("No prices found.")
    task_id = start(team)
    finish_all(team)

    parts = children(team, task_id)
    assert (parts["prices"].status, parts["money"].status) == ("needs_help", "pending")
    assert reload(task_id).status == "waiting_children"

    team.bad.clear()
    try_again(team.company_id, parts["prices"].id, actor=USER)
    finish_all(team)

    assert reload(task_id).status == "done"


def test_a_waiting_part_that_needed_help_still_waits_after_trying_again(team):
    """Its order matters also when a person presses "Try again" first."""
    task_id = start(team)
    money = children(team, task_id)["money"].id
    db.session.execute(update(Task).where(Task.id == money).values(status="needs_help"))
    db.session.commit()
    team.sent.clear()

    assert try_again(team.company_id, money, actor=USER).status == "pending"
    assert team.sent == []


def test_parts_that_end_at_the_same_moment_wake_the_task_once(app, team):
    team.parts = [part("prices", team.neha), part("money", team.rohan)]
    for _ in range(5):
        team.seen.clear()
        task_id = start(team)
        ids = [task.id for task in children(team, task_id).values()]
        team.sent.clear()
        db.session.remove()
        together = threading.Barrier(2)
        work = team.work

        def at_once(context, together=together, work=work):
            together.wait(timeout=10)
            return work(context)

        team.work = at_once

        def run(part_id):
            with app.app_context():
                execute_task(part_id)
                db.session.remove()

        threads = [threading.Thread(target=run, args=(part_id,)) for part_id in ids]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        team.work = work

        assert [sent for sent, _ in team.sent] == [task_id]
        finish_all(team)
        assert reload(task_id).status == "done"


def test_a_lost_wake_up_is_found_by_the_tick(team):
    """As if the worker stopped between the last part and its parent."""
    task_id = start(team)
    db.session.execute(
        update(Task).where(Task.parent_id == task_id).values(status="done", result={})
    )
    db.session.commit()
    team.sent.clear()

    assert run_tick().resumed == 1
    assert team.sent == [(task_id, "background")]
    assert run_tick().resumed == 0


def test_a_tick_leaves_tasks_that_still_wait_alone(team):
    task_id = start(team)

    assert run_tick().resumed == 0
    assert reload(task_id).status == "waiting_children"


def test_a_worker_lost_after_the_hand_over_changes_nothing(team):
    """The waiting task holds no lease, so nobody takes it for lost."""
    task_id = start(team)

    assert run_tick(datetime.now(UTC) + timedelta(hours=1)).recovered == 0
    assert reload(task_id).status == "waiting_children"


def test_a_task_that_lost_its_claim_hands_out_nothing(team):
    task_id = team.task(team.member("ceo"))
    claim = tasks.claim_task(task_id)
    later = datetime.now(UTC) + tasks.LEASE + timedelta(minutes=1)
    tasks.recover_lost_tasks(later)
    tasks.claim_task(task_id)

    assert not delegation.hand_out(claim, team.parts, {})
    assert children(team, task_id) == {}


@pytest.mark.parametrize(
    ("wrong", "why"),
    [
        ([], "nothing to hand out"),
        ([("a", ()), ("a", ())], "same key"),
        ([("a", ("ghost",))], "does not exist"),
        ([("a", ("b",)), ("b", ("a",))], "circle"),
    ],
)
def test_parts_that_cannot_work_are_refused(team, wrong, why):
    claim = tasks.claim_task(team.task(team.member("ceo")))
    parts = [part(key, team.neha, after=after) for key, after in wrong]

    with pytest.raises(DelegationError, match=why):
        delegation.hand_out(claim, parts, {})

    assert db.session.scalars(select(TaskDependency)).all() == []


def test_work_cannot_go_back_to_who_gave_it_away(team):
    claim = tasks.claim_task(team.task(team.member("ceo")))

    with pytest.raises(DelegationError, match="gives the work back"):
        delegation.hand_out(claim, [part("again", team.ceo)], {})


def test_work_is_not_handed_on_for_ever(team):
    """CEO, then Neha, then Rohan; he may not hand it on again."""
    chain = {None: ("one", team.neha), "one": ("two", team.rohan), "two": ("three", team.ceo)}

    def pass_on(context):
        key, member = chain[context.input.get("part")]
        raise HandOut([part(key, member)])

    team.work = pass_on
    team.task(team.member("ceo"))
    finish_all(team)

    found = db.session.scalars(select(Task).order_by(Task.created_at)).all()
    assert [task.status for task in found] == ["waiting_children", "waiting_children", "needs_help"]


# --- S4-04: dismiss and replace -------------------------------------------------------------


def test_dismissing_a_part_closes_the_whole_work(team):
    team.bad["prices"] = NeedsHelp("No prices found.")
    task_id = start(team)
    finish_all(team)
    parts = children(team, task_id)

    dismiss(team.company_id, parts["prices"].id, actor=USER)

    for each in (task_id, parts["prices"].id, parts["money"].id):
        assert (reload(each).status, reload(each).status_reason) == (
            "cancelled",
            "Dismissed by the owner.",
        )
    logged = db.session.scalars(select(AuditEntry).where(AuditEntry.action == "task.cancelled"))
    assert {entry.actor_id for entry in logged} == {"1"}
    assert run_tick().resumed == 0


def test_a_finished_part_stays_finished(team):
    team.bad["money"] = NeedsHelp("The numbers are missing.")
    task_id = start(team)
    finish_all(team)
    parts = children(team, task_id)

    dismiss(team.company_id, parts["money"].id, actor=USER)

    assert reload(parts["prices"].id).status == "done"


def test_work_that_goes_well_cannot_be_dismissed(team):
    with pytest.raises(AppError) as refused:
        dismiss(team.company_id, start(team), actor=USER)

    assert (refused.value.code, refused.value.status) == ("nothing_to_dismiss", 409)


def test_a_worker_that_finishes_a_dismissed_part_changes_nothing(team):
    team.parts = [part("prices", team.neha), part("money", team.rohan)]
    team.bad["prices"] = NeedsHelp("No prices found.")
    task_id = start(team)
    parts = children(team, task_id)
    claim = tasks.claim_task(parts["money"].id)
    execute_task(parts["prices"].id)

    dismiss(team.company_id, parts["prices"].id, actor=USER)

    assert tasks.finish(claim, {"found": "too late"}) is False
    assert reload(parts["money"].id).status == "cancelled"
    assert reload(parts["money"].id).result is None
    assert db.session.get_one(Run, claim.run_id, populate_existing=True).status == "abandoned"


def test_a_newer_success_closes_older_tries(crew):
    member = crew.hire()
    other = crew.hire("ceo")
    for status in ("needs_help", "needs_help"):
        db.session.execute(update(Task).where(Task.id == crew.task(member)).values(status=status))
    others = crew.task(other)
    waiting = crew.task(member)
    db.session.execute(update(Task).where(Task.id == others).values(status="needs_help"))
    db.session.execute(update(Task).where(Task.id == waiting).values(status="waiting_approval"))
    db.session.commit()

    execute_task(crew.task(member))

    found = db.session.scalars(
        select(Task).where(Task.assignee_id == member.id).order_by(Task.created_at)
    )
    assert [(t.status, t.status_reason) for t in found] == [
        ("cancelled", "Replaced by a newer one."),
        ("cancelled", "Replaced by a newer one."),
        ("waiting_approval", None),
        ("done", None),
    ]
    assert reload(others).status == "needs_help"


def test_a_part_is_never_replaced(team):
    """Its bigger task still waits for it."""
    team.bad["prices"] = NeedsHelp("No prices found.")
    task_id = start(team)
    finish_all(team)
    team.bad.clear()
    team.work = lambda context: {"headline": "Fine."}

    execute_task(team.task(team.member("procurement_manager")))

    assert children(team, task_id)["prices"].status == "needs_help"
