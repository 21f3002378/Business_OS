"""S1-08, S3-07: the tick handles events, and the Celery job runs it."""

import logging

from sqlalchemy import func, select

from app.extensions import db
from app.models.history import Event
from app.services import tick as tick_service
from app.services.tick import run_tick
from app.worker.tasks import tick
from conftest import make_company, make_user
from crew import reload


def waiting_events() -> int:
    query = select(func.count()).select_from(Event).where(Event.dispatched_at.is_(None))
    return db.session.scalar(query)


def test_the_tick_handles_every_new_event_once(app, ctx):
    owner = make_user(app)
    make_company(app, owner, name="First")
    make_company(app, owner, name="Second")
    new = waiting_events()
    assert new >= 2

    assert run_tick().events == new
    assert waiting_events() == 0
    assert run_tick().events == 0


def test_the_celery_job_runs_the_tick_inside_the_app(app, clean_db, caplog):
    owner = make_user(app)
    make_company(app, owner)

    # apply() runs the job in this process, through the same Flask-aware task class
    with caplog.at_level(logging.INFO):
        result = tick.apply()

    assert result.successful()
    # CI looks for these words in the worker's log
    assert "events handled" in caplog.text


def test_the_tick_job_has_the_beat_name_and_queue(app):
    celery = app.extensions["celery"]

    assert tick.name == "businessos.tick"
    assert celery.conf.task_routes["businessos.tick"] == {"queue": "background"}
    assert celery.conf.task_ignore_result is True


def test_a_broken_part_does_not_stop_the_recovery_of_tasks(crew, monkeypatch, caplog):
    task_id = crew.task(crew.hire())
    crew.sent.clear()

    def broken(now):
        raise ValueError("broken")

    monkeypatch.setattr(tick_service.triggers, "dispatch_events", broken)
    from datetime import UTC, datetime, timedelta

    result = run_tick(datetime.now(UTC) + timedelta(minutes=3))

    assert result.resent == 1
    assert crew.sent == [(task_id, "background")]
    assert reload(task_id).status == "ready"
    assert "tick: broken failed" in caplog.text


def test_tests_never_reach_the_developers_queue(app):
    assert app.extensions["celery"].conf.broker_url == "memory://"
