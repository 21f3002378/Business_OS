"""S5-19: an archived company is hidden and its employees rest; nothing is deleted."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.core.history import Actor, emit_event
from app.core.transaction import transaction
from app.engine.execution import execute_task
from app.engine.tick import run_tick
from app.extensions import db
from app.models.company import Company
from app.models.history import AuditEntry, Event
from app.models.work import Task, Trigger
from app.services.company.companies import set_archived
from app.services.work.tasks import STALE_READY, now_utc
from conftest import OWNER_EMAIL, csrf_headers, login, make_company, make_staff, make_user
from crew import KIND, reload, runs_of

USER = Actor(kind="user", id="1")
DAILY = {"key": "daily", "label": "Every day at 8:00", "cron": "0 8 * * *", "task_type": KIND}
LOW = {"key": "low", "label": "When stock runs low", "event_type": "test.low", "task_type": KIND}


def count(model) -> int:
    return db.session.scalar(select(func.count()).select_from(model))


def test_its_schedules_and_events_start_nothing(crew):
    crew.hire(schedules=[DAILY], event_subscriptions=[LOW])
    set_archived(crew.company_id, True, actor=USER)
    long_ago = now_utc() - timedelta(days=3)
    db.session.execute(
        update(Trigger).where(Trigger.kind == "schedule").values(next_run_at=long_ago)
    )
    with transaction():
        emit_event(crew.company_id, "test.low", {})

    result = run_tick()

    assert (result.schedules, result.created, count(Task)) == (0, 0, 0)
    # Handled, so that it does not stand in front of the events of other companies
    assert count(Event) == db.session.scalar(
        select(func.count()).select_from(Event).where(Event.dispatched_at.is_not(None))
    )


def test_brought_back_it_goes_on_from_now_without_catching_up(crew):
    crew.hire(schedules=[DAILY])
    set_archived(crew.company_id, True, actor=USER)
    db.session.execute(update(Trigger).values(next_run_at=now_utc() - timedelta(days=3)))
    db.session.commit()

    set_archived(crew.company_id, False, actor=USER)

    assert run_tick().created == 0
    due = db.session.scalar(select(Trigger.next_run_at))
    assert now_utc() < due <= now_utc() + timedelta(days=1)
    assert run_tick(due).created == 1


def test_its_open_work_waits_until_it_is_back(crew):
    ready, retry = crew.task(crew.hire()), crew.task(crew.member("sales_manager"))
    later = now_utc() + STALE_READY * 2
    db.session.execute(
        update(Task).where(Task.id == retry).values(status="retry_scheduled", next_attempt_at=later)
    )
    db.session.commit()
    set_archived(crew.company_id, True, actor=USER)
    crew.sent.clear()

    result = run_tick(later)
    execute_task(ready)

    assert (result.retried, result.resent, crew.sent, crew.runs) == (0, 0, [], [])
    assert (reload(ready).status, reload(retry).status) == ("ready", "retry_scheduled")

    set_archived(crew.company_id, False, actor=USER)
    result = run_tick(later)

    assert (result.retried, result.resent) == (1, 1)
    execute_task(ready)
    assert runs_of(ready) == [(1, "done")]


def test_nothing_is_deleted_and_twice_is_once(crew):
    crew.hire(schedules=[DAILY])
    tables = [table for table in db.metadata.sorted_tables if "company_id" in table.c]
    before = {table.name: count(table) for table in tables}

    for archived in (True, True, False, False):
        set_archived(crew.company_id, archived, actor=USER)

    after = {table.name: count(table) for table in tables}
    assert {name for name in after if after[name] != before[name]} == {"audit_log", "events"}
    assert all(after[name] >= before[name] for name in after)
    said = select(AuditEntry.action).where(AuditEntry.target_type == "company")
    assert sorted(db.session.scalars(said)) == [
        "company.archived",
        "company.created",
        "company.restored",
    ]


# --- Through the API ------------------------------------------------------------------------


@pytest.fixture
def two(app, clean_db):
    owner = make_user(app, OWNER_EMAIL)
    return make_company(app, owner, name="Old"), make_company(app, owner, name="New")


def test_the_owner_archives_and_brings_back(app, client, two):
    old, _ = two
    login(client, OWNER_EMAIL)

    def send(path, **body):
        return client.post(
            f"/api/v1/companies/{old}{path}", json=body or None, headers=csrf_headers(client)
        )

    def shown():
        me = client.get("/api/v1/me").get_json()
        return {m["company_name"]: m["archived"] for m in me["memberships"]}

    assert shown() == {"Old": False, "New": False}

    assert send("/archive").get_json()["archived_at"]
    assert shown() == {"Old": True, "New": False}
    # It can still be read, but an old browser tab cannot change anything in it
    assert client.get(f"/api/v1/companies/{old}/overview").status_code == 200
    refused = send("/hires", wish="I need someone who reminds customers to pay")
    assert refused.status_code == 409
    error = refused.get_json()["error"]
    assert error["code"] == "company_archived"
    assert error["message"] == "This company is archived. Bring it back first."

    assert send("/restore").get_json()["archived_at"] is None
    assert shown() == {"Old": False, "New": False}


@pytest.mark.parametrize("path", ["archive", "restore"])
@pytest.mark.parametrize(("who", "status"), [("staff", 403), ("stranger", 404)])
def test_only_its_owner_may_do_this(app, client, two, path, who, status):
    old, _ = two
    email = f"{who}@example.com"
    if who == "staff":
        make_staff(app, old)
    else:
        make_user(app, email)
    login(client, email)

    answer = client.post(f"/api/v1/companies/{old}/{path}", headers=csrf_headers(client))

    assert answer.status_code == status
    with app.app_context():
        assert db.session.get_one(Company, old).archived_at is None
