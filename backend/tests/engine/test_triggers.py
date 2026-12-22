"""S3-05: schedules and event rules become tasks, once per occasion."""

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select, update

from app.core.history import emit_event
from app.core.transaction import transaction
from app.engine import dispatcher
from app.engine.dispatcher import next_due
from app.engine.packs import Pack, register_pack
from app.engine.tick import run_tick
from app.extensions import db
from app.models.history import Event
from app.models.org import Member
from app.models.work import Task, Trigger
from conftest import make_company
from crew import KIND, Crew, make_spec

INDIA = "Asia/Kolkata"
MONDAY_8 = {"key": "weekly", "label": "Every Monday at 8:00", "cron": "0 8 * * 1"}
LOW = {"key": "low", "label": "When stock runs low", "event_type": "test.low", "task_type": KIND}


def utc(*parts: int) -> datetime:
    return datetime(*parts, tzinfo=UTC)


def schedule(**changes) -> dict:
    return MONDAY_8 | {"task_type": KIND} | changes


def due_now(key: str, at: datetime) -> None:
    db.session.execute(update(Trigger).where(Trigger.key == key).values(next_run_at=at))
    db.session.commit()


def all_tasks() -> list[Task]:
    return list(db.session.scalars(select(Task).order_by(Task.created_at)))


def emit(company_id, type="test.low", **options) -> None:
    with transaction():
        emit_event(company_id, type, options.pop("payload", {}), **options)


# --- When a schedule is due -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("cron", "timezone", "after", "expected"),
    [
        # Monday 8:00 in India is 02:30 UTC
        ("0 8 * * 1", INDIA, utc(2026, 12, 13, 12), utc(2026, 12, 14, 2, 30)),
        ("0 8 * * 1", INDIA, utc(2026, 12, 14, 2, 30), utc(2026, 12, 21, 2, 30)),
        # The 11th and the 20th
        ("0 9 11,20 * *", INDIA, utc(2026, 12, 13), utc(2026, 12, 20, 3, 30)),
        ("0 9 11,20 * *", INDIA, utc(2026, 12, 20, 4), utc(2027, 1, 11, 3, 30)),
        # Every day; at 20:00 UTC it is already tomorrow in India
        ("0 8 * * *", INDIA, utc(2026, 12, 13, 20), utc(2026, 12, 14, 2, 30)),
        # Summer time starts in Berlin on 2027-03-28: 8:00 stays 8:00 there
        ("0 8 * * *", "Europe/Berlin", utc(2027, 3, 27, 12), utc(2027, 3, 28, 6)),
        ("0 8 * * *", "Europe/Berlin", utc(2027, 3, 26, 12), utc(2027, 3, 27, 7)),
    ],
)
def test_rules_are_read_in_the_companys_time_zone(cron, timezone, after, expected):
    assert next_due(cron, timezone, after) == expected


@pytest.mark.parametrize("cron", ["", "0 8 * *", "0 25 * * *", "0 0 8 * * 1", "@daily"])
def test_a_broken_rule_is_refused_when_it_is_read(cron):
    with pytest.raises(ValidationError):
        make_spec(schedules=[schedule(cron=cron)])


def test_a_rule_for_unknown_work_is_refused():
    with pytest.raises(ValidationError, match="unknown work"):
        make_spec(schedules=[schedule(task_type="test.other")])


# --- Schedules become tasks -----------------------------------------------------------------


def test_a_due_schedule_creates_one_task_and_moves_on(crew):
    crew.hire(schedules=[schedule()])
    due_now("tester.weekly", utc(2026, 12, 14, 2, 30))

    early = run_tick(utc(2026, 12, 14, 2, 29))
    on_time = run_tick(utc(2026, 12, 14, 2, 30, 5))
    again = run_tick(utc(2026, 12, 14, 2, 31))

    assert (early.schedules, on_time.schedules, again.schedules) == (0, 1, 0)
    assert (early.created, on_time.created, again.created) == (0, 1, 0)
    [task] = all_tasks()
    assert (task.type, task.status, task.created_by_kind) == (KIND, "ready", "system")
    assert task.input["because"] == "Every Monday at 8:00"
    assert set(crew.sent) == {(task.id, "background")}
    trigger = db.session.scalars(select(Trigger)).one()
    assert trigger.next_run_at == utc(2026, 12, 21, 2, 30)


def test_both_days_of_a_monthly_rule_fire(crew):
    crew.hire(schedules=[schedule(cron="0 9 11,20 * *")])
    due_now("tester.weekly", utc(2026, 12, 11, 3, 30))

    created = [run_tick(utc(2026, 12, day, 3, 31)).created for day in (11, 12, 19, 20)]

    assert created == [1, 0, 0, 1]


def test_after_three_weeks_switched_off_it_runs_once(crew):
    crew.hire(schedules=[schedule()])
    due_now("tester.weekly", utc(2026, 12, 14, 2, 30))

    back = run_tick(utc(2027, 1, 6, 10))

    assert back.created == 1
    assert run_tick(utc(2027, 1, 6, 10, 1)).created == 0
    assert db.session.scalars(select(Trigger)).one().next_run_at == utc(2027, 1, 11, 2, 30)


def test_two_ticks_at_once_create_one_task(app, crew):
    crew.hire(schedules=[schedule()])
    due_now("tester.weekly", utc(2026, 12, 14, 2, 30))
    together = threading.Barrier(2)
    results = []

    def tick():
        with app.app_context():
            together.wait()
            results.append(run_tick(utc(2026, 12, 14, 2, 31)))
            db.session.remove()

    threads = [threading.Thread(target=tick) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(results) == 2
    assert sum(result.schedules for result in results) == 1
    run_tick(utc(2026, 12, 14, 2, 32))
    assert len(all_tasks()) == 1


def test_paused_employees_and_switched_off_rules_do_nothing(crew):
    member = crew.hire(schedules=[schedule()], event_subscriptions=[LOW])
    member.status = "paused"
    db.session.commit()
    due_now("tester.weekly", utc(2026, 12, 14, 2, 30))
    emit(crew.company_id)
    assert run_tick(utc(2026, 12, 14, 2, 31)).created == 0

    member.status = "active"
    db.session.execute(update(Trigger).values(enabled=False))
    db.session.commit()
    emit(crew.company_id)
    assert run_tick(utc(2026, 12, 21, 2, 31)).created == 0


# --- Events become tasks --------------------------------------------------------------------


def test_fifty_events_in_a_day_create_one_task(crew):
    crew.hire(event_subscriptions=[LOW | {"once_per": "day"}])
    # 23:30 and 00:30 in India are two days there, but one in UTC
    evening, after_midnight = utc(2026, 12, 14, 18), utc(2026, 12, 14, 19)
    for _ in range(50):
        emit(crew.company_id, occurred_at=evening)
    assert run_tick().created == 1

    emit(crew.company_id, occurred_at=after_midnight)
    assert run_tick().created == 1
    assert len(all_tasks()) == 2


def test_without_once_per_every_event_counts_but_only_once(crew):
    crew.hire(event_subscriptions=[LOW])
    emit(crew.company_id)
    emit(crew.company_id)

    assert run_tick().created == 2
    db.session.execute(update(Event).values(dispatched_at=None))
    db.session.commit()
    assert run_tick().created == 0


def test_an_event_of_another_company_starts_nothing(app, crew, owner_id):
    crew.hire(event_subscriptions=[LOW])
    other = make_company(app, owner_id, name="Other")

    emit(other)

    assert run_tick().created == 0


def test_a_filter_picks_the_events_that_matter(crew):
    crew.hire(event_subscriptions=[LOW | {"filter": {"kind": "material"}}])
    emit(crew.company_id, payload={"kind": "product"})
    emit(crew.company_id, payload={})
    emit(crew.company_id, payload={"kind": "material", "more": 1})

    assert run_tick().created == 1


def test_one_broken_event_does_not_hold_up_the_others(crew, monkeypatch, caplog):
    crew.hire(event_subscriptions=[LOW | {"filter": {"good": True}}])
    run_tick()
    for good in (False, True):
        emit(crew.company_id, payload={"good": good})
    react = dispatcher._react

    def sometimes(event):
        if event.payload == {"good": False}:
            raise ValueError("broken")
        return react(event)

    with monkeypatch.context() as broken:
        broken.setattr(dispatcher, "_react", sometimes)
        assert run_tick().created == 1
    assert "could not be handled" in caplog.text
    waiting = select(Event.payload).where(Event.dispatched_at.is_(None), Event.type == "test.low")
    assert db.session.scalars(waiting).all() == [{"good": False}]


def test_a_pack_can_watch_events_only_for_companies_that_use_it(app, crew, owner_id):
    seen = []
    from app.engine import packs

    register_pack(Pack("watcher", 1, event_handlers={"test.low": lambda e: seen.append(e.type)}))
    try:
        emit(crew.company_id)
        run_tick()
        assert seen == []

        from app.models.company import CompanyPack

        db.session.add(CompanyPack(company_id=crew.company_id, pack_key="watcher", version=1))
        db.session.commit()
        emit(crew.company_id)
        run_tick()
        assert seen == ["test.low"]
    finally:
        del packs._packs["watcher"]


def test_a_permit_about_to_expire_reaches_a_person_without_any_pack(app, ctx, owner_id, sent_jobs):
    """Research test 36: a truck breaks down and its e-way bill runs out in six hours."""
    company_id = make_company(app, owner_id, template_key="generic_business", name="Transport")
    crew = Crew(company_id, sent_jobs)
    person = Member(
        id=uuid.uuid4(),
        company_id=company_id,
        kind="human",
        display_name="Sunil",
        title="Accountant",
        data_origin="generated",
    )
    db.session.add(person)
    db.session.flush()
    db.session.add(
        Trigger(
            company_id=company_id,
            key="accountant.eway_bill",
            kind="event",
            event_type="trip.breakdown",
            filter={"eway_bill_at_risk": True},
            action="create_task",
            target={
                "member_id": str(person.id),
                "task_type": "trip.extend_eway_bill",
                "title": "Extend the e-way bill before it expires",
                "due_at_field": "eway_bill_expires_at",
                "priority": 10,
            },
            data_origin="generated",
        )
    )
    db.session.commit()
    expires = datetime.now(UTC).replace(microsecond=0) + timedelta(hours=6)
    emit(company_id, "trip.breakdown", payload={"eway_bill_at_risk": False})
    emit(
        company_id,
        "trip.breakdown",
        payload={"eway_bill_at_risk": True, "eway_bill_expires_at": expires},
    )

    run_tick()

    [task] = all_tasks()
    assert (task.assignee_id, task.due_at, task.priority) == (person.id, expires, 10)
    assert (task.status, task.status_reason) == ("needs_help", "This is for Sunil to do.")
    assert crew.sent == []


def test_old_events_of_a_simulated_history_start_nothing(crew):
    """The scenario loader marks its events as handled (D23)."""
    crew.hire(event_subscriptions=[LOW])
    emit(crew.company_id)
    db.session.execute(update(Event).values(dispatched_at=func.now()))
    db.session.commit()

    result = run_tick()

    assert (result.events, result.created) == (0, 0)
