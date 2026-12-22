"""S3-03, S3-04, S3-06, S3-07: jobs after commit, claims, retries and recovery."""

import re
import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from app.config import BACKEND_DIR
from app.core import jobs
from app.core.errors import AppError
from app.core.history import Actor
from app.core.task_kinds import NeedsHelp, TryAgainLater, WaitUntil
from app.core.transaction import after_commit, transaction
from app.engine.execution import UNEXPECTED, execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.history import AuditEntry, Event
from app.models.work import Run, Task
from app.services.work import tasks
from app.worker.tasks import execute
from crew import KIND, reload, runs_of

USER = Actor(kind="user", id="1")


def later(**delta) -> datetime:
    return datetime.now(UTC) + timedelta(**delta)


def raise_(error: Exception):
    raise error


# --- S3-03: enqueue after commit ------------------------------------------------------------


def test_a_job_is_sent_only_after_the_outermost_commit(crew):
    member = crew.hire()
    with transaction():
        task_id = crew.task(member)
        assert crew.sent == []

    assert crew.sent == [(task_id, "background")]


def test_a_rolled_back_change_sends_nothing(crew):
    member = crew.hire()
    with pytest.raises(ZeroDivisionError), transaction():
        crew.task(member)
        _ = 1 / 0

    assert crew.sent == []
    assert db.session.scalar(select(func.count()).select_from(Task)) == 0


def test_work_a_person_asked_for_uses_the_interactive_queue(crew):
    task_id = crew.task(crew.hire(), actor=USER)

    assert crew.sent == [(task_id, "interactive")]


def test_after_commit_outside_a_transaction_is_a_mistake(ctx):
    with pytest.raises(RuntimeError, match="surrounding"):
        after_commit(lambda: None)


def test_with_redis_down_the_change_is_saved_and_the_job_sent_later(crew, monkeypatch):
    member = crew.hire()
    tries = []

    def redis_is_down(task_id, queue):
        tries.append(task_id)
        raise ConnectionError("redis is down")

    with monkeypatch.context() as broken:
        broken.setattr(jobs, "_send", redis_is_down)
        with transaction():
            first, second = crew.task(member), crew.task(member)

    assert (reload(first).status, reload(second).status) == ("ready", "ready")
    # One failed try is enough to know; nobody waits for a second timeout
    assert tries == [first]
    assert run_tick(later(minutes=1)).resent == 0
    assert run_tick(later(minutes=3)).resent == 2
    assert {task_id for task_id, _ in crew.sent} == {first, second}


def test_the_message_carries_only_the_task_id(app, crew, monkeypatch, real_send):
    messages = []
    monkeypatch.setattr(
        app.extensions["celery"], "send_task", lambda *a, **k: messages.append((a, k))
    )
    task_id = uuid.uuid4()
    real_send(task_id, "background")

    assert messages == [
        (
            ("businessos.execute_task",),
            {"args": [str(task_id)], "queue": "background", "retry": False},
        )
    ]


def test_no_job_waits_inside_celery():
    """Long waits live in tasks.next_attempt_at, never in Redis (design-v3 section 8)."""
    waits = re.compile(r"\b(eta|countdown)\s*=|\.retry\(")
    found = [
        path.name
        for path in (BACKEND_DIR / "app").rglob("*.py")
        if waits.search(path.read_text(encoding="utf-8"))
    ]
    assert found == []


# --- S3-04: claim and lease -----------------------------------------------------------------


def test_a_job_delivered_twice_runs_once(crew):
    task_id = crew.task(crew.hire())

    assert [execute_task(task_id), execute_task(task_id)] == ["done", "skipped"]
    assert crew.runs == [1]
    assert runs_of(task_id) == [(1, "done")]
    task = reload(task_id)
    assert (task.status, task.result, task.lease_until) == ("done", {"answer": "done"}, None)
    finished = select(func.count()).select_from(Event).where(Event.type == "task.done")
    assert db.session.scalar(finished) == 1


def test_the_celery_job_may_be_delivered_twice(app, crew):
    # Another test may have made an app of its own, which took the place of the default
    # Celery app; the job must run in the app of this test (its own schema)
    celery = app.extensions["celery"]
    celery.set_default()
    celery.set_current()
    task_id = crew.task(crew.hire())

    # The task of this app's own Celery app, so that it runs in this app (its own schema)
    job = celery.tasks[execute.name]
    outcomes = [job.apply(args=[str(task_id)]).get() for _ in range(2)]

    assert outcomes == ["done", "skipped"]


def test_a_job_delivered_to_ten_workers_at_once_runs_once(app, crew):
    """Every worker starts before the first one finishes."""
    task_id = crew.task(crew.hire())
    db.session.commit()
    workers = 10
    together, started = threading.Barrier(workers), threading.Event()
    outcomes = []

    def slow(context):
        started.set()
        # Until every other delivery has been turned away
        for _ in range(200):
            if len(outcomes) == workers - 1:
                break
            threading.Event().wait(0.05)
        return {"answer": "once"}

    crew.work = slow

    def worker():
        with app.app_context():
            together.wait()
            outcomes.append(execute_task(task_id))
            db.session.remove()

    threads = [threading.Thread(target=worker) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert started.is_set()
    assert sorted(outcomes) == ["done"] + ["skipped"] * (workers - 1)
    assert crew.runs == [1]
    assert runs_of(task_id) == [(1, "done")]


def test_a_worker_that_comes_back_too_late_changes_nothing(crew):
    task_id = crew.task(crew.hire())
    late = tasks.claim_task(task_id)

    # Its lease runs out, another worker does the work
    assert run_tick(later(minutes=11)).recovered == 1
    crew.work = lambda context: {"answer": "from the second worker"}
    assert execute_task(task_id) == "done"

    assert tasks.finish(late, {"answer": "from the late worker"}) is False
    assert tasks.escalate(late, "late") is False
    assert tasks.fail_for_now(late, "late") is False
    task = reload(task_id)
    assert (task.status, task.result) == ("done", {"answer": "from the second worker"})
    assert runs_of(task_id) == [(1, "abandoned"), (2, "done")]


def test_the_late_worker_is_also_refused_while_the_new_one_still_works(crew):
    task_id = crew.task(crew.hire())
    late = tasks.claim_task(task_id)
    run_tick(later(minutes=11))
    current = tasks.claim_task(task_id)

    assert tasks.finish(late, {"answer": "late"}) is False
    assert reload(task_id).status == "running"
    assert tasks.finish(current, {"answer": "current"}) is True


def test_a_task_keeps_the_job_description_it_started_with(crew):
    member = crew.hire(mission="First version.")
    task_id = crew.task(member)
    seen = []
    crew.work = lambda context: seen.append(context.spec.mission) or {}
    # A newer version becomes active before the task runs
    from app.models.workforce import EmployeeSpec

    old = db.session.get_one(EmployeeSpec, member.current_spec_id)
    newer = EmployeeSpec(
        id=uuid.uuid4(),
        company_id=crew.company_id,
        member_id=member.id,
        version=2,
        spec=old.spec | {"mission": "Second version."},
        status="active",
        created_by="test",
    )
    db.session.add(newer)
    member.current_spec_id = newer.id
    db.session.commit()

    execute_task(task_id)
    execute_task(crew.task(member))

    assert seen == ["First version.", "Second version."]


# --- S3-06: retries -------------------------------------------------------------------------


def test_a_temporary_failure_waits_1_5_and_15_minutes_then_asks_for_help(crew):
    task_id = crew.task(crew.hire())
    crew.work = lambda context: raise_(TryAgainLater("The AI service is busy."))

    waits = []
    for _ in range(3):
        before = datetime.now(UTC)
        assert execute_task(task_id) == "failed for now"
        task = reload(task_id)
        assert (task.status, task.status_reason) == ("retry_scheduled", "The AI service is busy.")
        waits.append(round((task.next_attempt_at - before).total_seconds() / 60))
        assert execute_task(task_id) == "skipped"  # not before its time
        assert run_tick(task.next_attempt_at - timedelta(seconds=1)).retried == 0
        assert run_tick(task.next_attempt_at).retried == 1
    assert waits == [1, 5, 15]

    execute_task(task_id)
    task = reload(task_id)
    assert (task.status, task.status_reason) == ("needs_help", "The AI service is busy.")
    assert runs_of(task_id) == [(n, "failed") for n in (1, 2, 3, 4)]
    assert len(crew.sent) == 4


def test_an_unexpected_error_is_tried_again_without_showing_its_text(crew):
    task_id = crew.task(crew.hire())
    crew.work = lambda context: raise_(KeyError("internal detail"))

    execute_task(task_id)

    task = reload(task_id)
    assert (task.status, task.status_reason) == ("retry_scheduled", UNEXPECTED)


@pytest.mark.parametrize("error", [NeedsHelp("The key is wrong."), AppError("The key is wrong.")])
def test_an_error_that_cannot_improve_asks_for_help_at_once(crew, error):
    task_id = crew.task(crew.hire())
    crew.work = lambda context: raise_(error)

    assert execute_task(task_id) == "needs help"

    task = reload(task_id)
    assert (task.status, task.status_reason) == ("needs_help", "The key is wrong.")


def test_waiting_for_a_limit_does_not_use_up_retries(crew):
    task_id = crew.task(crew.hire())
    tomorrow = later(days=1)
    crew.work = lambda context: raise_(WaitUntil(tomorrow, "Today's limit is reached."))

    assert execute_task(task_id) == "waiting"

    task = reload(task_id)
    assert (task.status, task.next_attempt_at, task.failures) == ("retry_scheduled", tomorrow, 0)
    assert runs_of(task_id) == [(1, "waiting")]


def test_work_half_done_before_a_failure_is_not_saved(crew):
    task_id = crew.task(crew.hire())

    def half(context):
        db.session.add(Event(company_id=context.company_id, type="test.half", data_origin="system"))
        db.session.flush()
        raise TryAgainLater("no")

    crew.work = half
    execute_task(task_id)

    half_events = select(func.count()).select_from(Event).where(Event.type == "test.half")
    assert db.session.scalar(half_events) == 0


def test_a_person_can_ask_to_try_again(crew):
    task_id = crew.task(crew.hire())
    crew.work = lambda context: raise_(NeedsHelp("no"))
    execute_task(task_id)

    task = tasks.try_again(crew.company_id, task_id, actor=USER)
    assert (task.status, task.status_reason, task.failures) == ("ready", None, 0)
    assert crew.sent[-1] == (task_id, "interactive")
    with pytest.raises(AppError) as refused:
        tasks.try_again(crew.company_id, task_id, actor=USER)
    assert refused.value.code == "task_not_waiting"

    crew.work = lambda context: {"answer": "better"}
    execute_task(task_id)
    assert reload(task_id).status == "done"


# --- S3-07: reconciler ----------------------------------------------------------------------


def test_after_losing_every_message_all_tasks_still_finish(crew):
    member = crew.hire()
    waiting = [crew.task(member) for _ in range(3)]
    crew.sent.clear()  # Redis was emptied

    run_tick(later(minutes=3))
    for task_id, _ in crew.sent:
        execute_task(task_id)

    assert {reload(task_id).status for task_id in waiting} == {"done"}
    assert run_tick(later(minutes=30)).resent == 0


def test_a_waiting_task_is_sent_again_every_two_minutes_not_every_tick(crew):
    crew.task(crew.hire())

    sent = [run_tick(later(minutes=n)).resent for n in (1, 3, 4, 5.5)]

    assert sent == [0, 1, 0, 1]


def test_a_task_whose_worker_keeps_dying_asks_for_help(crew):
    task_id = crew.task(crew.hire())
    for n in range(1, 5):
        assert tasks.claim_task(task_id) is not None
        assert run_tick(later(minutes=6)).recovered == 0
        assert run_tick(later(minutes=8)).recovered == 1
        assert reload(task_id).status == ("ready" if n < 4 else "needs_help")

    assert reload(task_id).status_reason == tasks.WORKER_LOST
    assert runs_of(task_id) == [(n, "abandoned") for n in (1, 2, 3, 4)]


# --- Who can do what --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("role", "type", "reason"),
    [
        ("production_lead", KIND, "This is for Ravi to do."),
        ("ceo", KIND, "This is not part of Aditi's job."),
        ("sales_manager", "test.unknown", "Kabir cannot do this kind of work yet."),
    ],
)
def test_work_nobody_can_do_yet_asks_for_a_person(crew, role, type, reason):
    crew.hire()
    task_id = crew.task(crew.member(role), type=type)

    task = reload(task_id)
    assert (task.status, task.status_reason) == ("needs_help", reason)
    assert crew.sent == []
    with pytest.raises(AppError):
        tasks.try_again(crew.company_id, task_id, actor=USER)


def test_the_same_key_gives_the_same_task(crew):
    member = crew.hire()
    first = crew.task(member, idempotency_key="once")
    second = crew.task(member, idempotency_key="once")

    assert first == second
    assert len(crew.sent) == 1


def test_every_step_of_a_task_is_in_the_audit_log(crew):
    task_id = crew.task(crew.hire())
    crew.work = lambda context: raise_(TryAgainLater("busy"))
    execute_task(task_id)
    run_tick(later(minutes=2))
    crew.work = lambda context: {}
    execute_task(task_id)

    actions = db.session.scalars(
        select(AuditEntry.action)
        .where(AuditEntry.target_id == str(task_id))
        .order_by(AuditEntry.created_at)
    ).all()
    assert actions == ["task.created", "task.retry_scheduled", "task.done"]


def test_one_run_per_attempt_is_also_a_rule_of_the_database(crew):
    task_id = crew.task(crew.hire())
    tasks.claim_task(task_id)
    db.session.execute(update(Task).where(Task.id == task_id).values(status="ready", attempts=0))
    db.session.commit()

    with pytest.raises(Exception, match="uq_runs_task_id_attempt"):
        tasks.claim_task(task_id)
    assert db.session.scalar(select(func.count()).select_from(Run)) == 1
