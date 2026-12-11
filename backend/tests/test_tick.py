"""S1-08: the tick stub counts undispatched events; the Celery job runs it."""

from sqlalchemy import func, update

from app.extensions import db
from app.models.history import Event
from app.services.tick import run_tick
from app.worker.tasks import tick
from conftest import make_company, make_user


def test_the_tick_counts_undispatched_events(app, ctx):
    owner = make_user(app)
    make_company(app, owner, name="First")
    make_company(app, owner, name="Second")

    assert run_tick().undispatched_events == 2

    db.session.execute(
        update(Event)
        .where(Event.seq == db.session.scalar(func.min(Event.seq)))
        .values(dispatched_at=func.now())
    )
    db.session.commit()
    assert run_tick().undispatched_events == 1


def test_the_celery_job_runs_the_tick_inside_the_app(app, clean_db):
    owner = make_user(app)
    make_company(app, owner)

    # apply() runs the job in this process, through the same Flask-aware task class
    result = tick.apply()

    assert result.successful()
    assert result.get() == 1


def test_the_tick_job_has_the_beat_name_and_queue(app):
    celery = app.extensions["celery"]

    assert tick.name == "businessos.tick"
    assert celery.conf.task_routes["businessos.tick"] == {"queue": "background"}
    assert celery.conf.task_ignore_result is True
