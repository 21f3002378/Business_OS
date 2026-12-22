"""S36-03: a workflow runs through all four kinds of step: work, job, wait, and another workflow.

The posts, the job, the facts and the events are fakes made here. Nothing asks a model."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.history import Actor, emit_event
from app.core.task_kinds import HandOut, Part
from app.engine import dispatcher
from app.engine.execution import execute_task
from app.engine.tools import jobs
from app.extensions import db
from app.models.history import Event
from app.models.work import Task
from app.services.work import tasks
from crew import KIND, reload

SYSTEM = Actor.system()


@pytest.fixture
def team(crew, monkeypatch):
    """A leader with one colleague, and a fake job that records what it did."""
    crew.ceo = crew.hire("ceo")
    crew.neha = crew.hire("procurement_manager")
    crew.did = []

    def cut(company_id, task_id, settings):
        crew.did.append(dict(settings))
        return {"cut": True}

    monkeypatch.setitem(jobs._jobs, "fake_cut", jobs.Job("fake_cut", "background", cut))
    crew.parts = []

    def work(context):
        if "part" in context.input:
            return {"found": context.input["part"]}
        if not context.parts:
            raise HandOut(crew.parts)
        return {"headline": "All done.", "parts": sorted(context.parts)}

    crew.work = work
    return crew


def start(team) -> uuid.UUID:
    task_id = team.task(team.ceo)
    execute_task(task_id)
    return task_id


def part_of(leader_id, key) -> Task:
    tasks_of = db.session.scalars(select(Task).where(Task.parent_id == leader_id)).all()
    return next(t for t in tasks_of if t.input["part"] == key)


def run_all(team) -> None:
    """Run what is ready, until nothing is left."""
    while True:
        ready = [row for row in db.session.scalars(select(Task).where(Task.status == "ready"))]
        if not ready:
            return
        for task in ready:
            execute_task(task.id)
        db.session.expire_all()


def wait_part(key="ok", about="7", **more):
    wait = {
        "event_type": "test.approved",
        "subject": f"order_id={about}",
        "remind_after_hours": None,
        "default_after_hours": None,
        "default": None,
    } | more
    return Part(key, None, f"wait.{key}", "Wait", {"wait": wait}, (), "wait")


def test_each_kind_of_part_is_done_by_what_it_should_be(team):
    team.parts = [
        Part("plan", team.neha.id, KIND, "Plan"),
        Part("cut", None, "job.fake_cut", "Cut", {"settings": {"fast": True}}, ("plan",), "job"),
    ]
    leader = start(team)
    run_all(team)

    cut = part_of(leader, "cut")
    assert (part_of(leader, "plan").status, cut.status, cut.part_kind) == ("done", "done", "job")
    assert cut.assignee_id is None and cut.result == {"cut": True}
    assert team.did == [{"fast": True}]
    assert reload(leader).status == "done"


def test_a_skipped_part_counts_as_done_for_those_after_it(team):
    team.parts = [
        Part("plan", team.neha.id, KIND, "Plan", skip=True),
        Part("cut", None, "job.fake_cut", "Cut", {"settings": {}}, ("plan",), "job"),
    ]
    leader = start(team)
    run_all(team)

    assert part_of(leader, "plan").status == "skipped"
    assert part_of(leader, "cut").status == "done"
    assert reload(leader).status == "done"


def test_a_leader_whose_parts_are_all_skipped_goes_on_at_once(team):
    team.parts = [Part("plan", team.neha.id, KIND, "Plan", skip=True)]
    leader = start(team)

    assert reload(leader).status == "ready"


def test_a_wait_ends_for_its_own_subject_and_not_for_another(team):
    team.parts = [wait_part()]
    leader = start(team)
    run_all(team)
    waiting = part_of(leader, "ok")
    assert waiting.status == "waiting"

    emit_event(team.company_id, "test.approved", {"order_id": "8"})
    dispatcher.dispatch_events(tasks.now_utc())
    assert reload(waiting.id).status == "waiting"

    emit_event(team.company_id, "test.approved", {"order_id": "7", "note": "yes"})
    dispatcher.dispatch_events(tasks.now_utc())
    ended = reload(waiting.id)
    assert (ended.status, ended.result["note"]) == ("done", "yes")
    run_all(team)
    assert reload(leader).status == "done"


def test_the_wrong_kind_of_event_does_not_end_a_wait(team):
    team.parts = [wait_part()]
    leader = start(team)
    run_all(team)

    emit_event(team.company_id, "test.other", {"order_id": "7"})
    dispatcher.dispatch_events(tasks.now_utc())

    assert part_of(leader, "ok").status == "waiting"


def test_two_events_at_the_same_moment_end_a_wait_once(team):
    team.parts = [wait_part()]
    start(team)
    run_all(team)
    waiting = db.session.scalars(select(Task).where(Task.status == "waiting")).one()

    first = tasks.end_wait(team.company_id, waiting.id, {"n": 1}, actor=SYSTEM)
    second = tasks.end_wait(team.company_id, waiting.id, {"n": 2}, actor=SYSTEM)

    assert (first, second) == (True, False)
    assert reload(waiting.id).result == {"n": 1}


def test_the_reminder_comes_once(team):
    team.parts = [wait_part(remind_after_hours=2)]
    start(team)
    run_all(team)
    later = tasks.now_utc() + timedelta(hours=3)

    assert tasks.remind_waits(later) == 1
    assert tasks.remind_waits(later) == 0
    reminders = db.session.scalars(select(Event).where(Event.type == "workflow.reminder")).all()
    assert len(reminders) == 1


def test_a_wait_with_a_default_ends_by_itself(team):
    team.parts = [wait_part(default_after_hours=48, default={"approved": True})]
    leader = start(team)
    run_all(team)
    waiting = part_of(leader, "ok")

    assert tasks.default_waits(tasks.now_utc() + timedelta(hours=10)) == 0
    assert tasks.default_waits(tasks.now_utc() + timedelta(hours=49)) == 1

    ended = reload(waiting.id)
    assert (ended.status, ended.result) == ("done", {"approved": True, "defaulted": True})
    assert db.session.scalars(select(Event).where(Event.type == "workflow.defaulted")).all()
    run_all(team)
    assert reload(leader).status == "done"


def test_a_job_that_fails_asks_for_help_in_plain_words(team, monkeypatch):
    def broken(company_id, task_id, settings):
        raise jobs.JobFailed("The file could not be read.")

    monkeypatch.setitem(jobs._jobs, "fake_cut", jobs.Job("fake_cut", "background", broken))
    team.parts = [Part("cut", None, "job.fake_cut", "Cut", {}, (), "job")]
    leader = start(team)
    run_all(team)

    cut = part_of(leader, "cut")
    assert (cut.status, cut.status_reason) == ("needs_help", "The file could not be read.")
    assert reload(leader).status == "waiting_children"


def test_a_job_is_sent_to_the_queue_of_its_own_worker(team, sent_jobs, monkeypatch):
    monkeypatch.setitem(
        jobs._jobs, "fake_cut", jobs.Job("fake_cut", "interactive", lambda *a: {"cut": True})
    )
    team.parts = [Part("cut", None, "job.fake_cut", "Cut", {}, (), "job")]
    leader = start(team)

    # The leader's own work goes to the default queue; the job to the queue it names
    queues = {task_id: queue for task_id, queue in sent_jobs}
    assert queues[part_of(leader, "cut").id] == "interactive"
    assert queues[leader] == "background"


# --- From files: conditions, rounds, versions, and a workflow that calls another ----------------


def doc(key, steps, lead="ceo", **more):
    from app.engine.catalog.workflow_doc import WorkflowDoc

    return WorkflowDoc.model_validate(
        {
            "key": key,
            "version": 3,
            "title": key.capitalize(),
            "lead": {"role": lead, "task_type": KIND},
            "about": "order_id",
            **more,
            "steps": steps,
        }
    )


@pytest.fixture
def files(team, monkeypatch):
    """A parent workflow that calls a child one, in a company whose posts are the fakes."""
    from app.engine.catalog.workflow_files import install_workflow
    from app.engine.workflows import next_parts
    from app.models.company import Company

    team.facts = {"long": True}
    monkeypatch.setitem(jobs._facts, "fake_facts", lambda company_id, subject: team.facts)
    company = db.session.get_one(Company, team.company_id)
    child = doc(
        "child",
        [{"key": "cut", "kind": "job", "job": "fake_cut"}],
        lead="procurement_manager",
    )
    parent = doc(
        "parent",
        [
            {"key": "plan", "role": "procurement_manager", "task_type": KIND, "only_once": True},
            {
                "key": "music",
                "kind": "job",
                "job": "fake_cut",
                "after": ["plan"],
                "settings": {"music": True},
                "when": {"fact": "long", "equals": True},
            },
            {"key": "sub", "kind": "workflow", "workflow": "child", "after": ["music"]},
        ],
        facts_from="fake_facts",
    )
    for each in (child, parent):
        install_workflow(company, each, actor=SYSTEM, data_origin="system")
    db.session.commit()

    def lead(context):
        if "part" in context.input:
            return {"found": context.input["part"]}
        if not context.parts:
            raise HandOut(next_parts(context))
        return {"headline": f"{context.type} done", "parts": sorted(context.parts)}

    team.work = lead
    return team


def start_parent(files):
    from app.engine.workflows import start_workflow

    leader, created = start_workflow(files.company_id, "parent", actor=SYSTEM, about="7")
    assert created
    return leader


def test_a_workflow_part_starts_a_child_run_and_goes_on_when_it_ends(files):
    leader = start_parent(files)
    run_all(files)

    sub = part_of(leader.id, "sub")
    assert (sub.status, sub.part_kind) == ("done", "workflow")
    assert sub.result["headline"].startswith("test.work")
    # the child run is its own run, remembers its part and its version
    from app.models.work import WorkflowRun

    child_run = db.session.scalars(select(WorkflowRun).where(WorkflowRun.part_id == sub.id)).one()
    assert child_run.version == 3
    assert reload(leader.id).status == "done"
    assert files.did == [{"order_id": "7", "music": True}, {"order_id": "7"}]


def test_a_step_whose_condition_is_not_true_is_skipped(files):
    files.facts = {"long": False}
    leader = start_parent(files)
    run_all(files)

    assert part_of(leader.id, "music").status == "skipped"
    assert part_of(leader.id, "sub").status == "done"
    assert files.did == [{"order_id": "7"}]


def test_a_fact_that_does_not_exist_is_an_error_not_a_no(files):
    files.facts = {}
    leader = start_parent(files)
    run_all(files)

    stuck = reload(leader.id)
    assert stuck.status == "needs_help"
    assert "'long'" in stuck.status_reason


def test_a_child_that_needs_help_makes_its_part_need_help(files, monkeypatch):
    def broken(company_id, task_id, settings):
        if not settings.get("music"):
            raise jobs.JobFailed("The file could not be read.")
        return {}

    monkeypatch.setitem(jobs._jobs, "fake_cut", jobs.Job("fake_cut", "background", broken))
    leader = start_parent(files)
    run_all(files)

    sub = part_of(leader.id, "sub")
    assert sub.status == "needs_help"
    assert "needs help" in sub.status_reason
    assert reload(leader.id).status == "waiting_children"


def test_round_two_repeats_only_the_steps_that_are_not_only_once(files):
    from app.engine.workflows import next_parts

    leader = start_parent(files)
    run_all(files)
    context = type("C", (), {})()
    context.company_id, context.workflow_run_id = files.company_id, leader.workflow_run_id
    context.input, context.round = leader.input, 2

    assert [part.key for part in next_parts(context)] == ["music", "sub"]


def test_the_office_sees_a_wait_with_its_event_in_plain_words(team):
    from app.api.live import _process
    from app.services.work.live_status import live_status

    team.parts = [wait_part(remind_after_hours=2)]
    start(team)
    run_all(team)

    (process,) = live_status(team.company_id, with_money=False).processes
    steps = {step.title: step for step in _process(process).steps}
    assert steps["Wait"].kind == "wait"
    assert steps["Wait"].member_id is None and steps["Wait"].status == "waiting"
    assert steps["Wait"].wait_event == "something happens that it watches"
    assert steps["Wait"].remind_on is not None
