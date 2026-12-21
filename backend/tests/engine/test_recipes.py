"""Sprint 23: what runs by itself, with a switch for each."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from talking import Browser
from test_triggers import LOW, all_tasks, emit, schedule

from app.core.history import Actor
from app.core.transaction import transaction
from app.engine import recipes
from app.engine.tick import run_tick
from app.extensions import db
from app.models.history import AuditEntry
from app.models.work import Trigger
from app.services.company import posts
from conftest import make_company, make_staff, make_user


def with_rules(crew):
    crew.hire(schedules=[schedule()], event_subscriptions=[LOW])
    db.session.commit()


def switch(crew, key, on):
    found = recipes.switch(crew.company_id, key, on, actor=Actor.system())
    db.session.commit()
    return found


def overdue(key):
    db.session.execute(
        update(Trigger)
        .where(Trigger.key == key)
        .values(next_run_at=datetime.now(UTC) - timedelta(hours=1))
    )
    db.session.commit()


def test_the_list_says_when_in_words(crew):
    with_rules(crew)
    found = {each.key: each for each in recipes.list_recipes(crew.company_id)}
    assert found["tester.weekly"].when == "Every Monday at 8:00"
    assert found["tester.weekly"].enabled
    assert found["tester.low"].when == "When something happens that it watches"


def test_a_schedule_switched_off_starts_nothing(crew):
    with_rules(crew)
    switch(crew, "tester.weekly", False)
    overdue("tester.weekly")
    before = len(all_tasks())
    run_tick()
    assert len(all_tasks()) == before


def test_an_event_rule_switched_off_starts_nothing(crew):
    with_rules(crew)
    switch(crew, "tester.low", False)
    before = len(all_tasks())
    emit(crew.company_id)
    run_tick()
    assert len(all_tasks()) == before


def test_switched_on_again_it_waits_for_the_next_time(crew):
    with_rules(crew)
    switch(crew, "tester.weekly", False)
    overdue("tester.weekly")
    assert switch(crew, "tester.weekly", True).enabled
    rule = db.session.scalar(select(Trigger).where(Trigger.key == "tester.weekly"))
    assert rule.next_run_at > datetime.now(UTC)
    before = len(all_tasks())
    run_tick()
    assert len(all_tasks()) == before


def test_the_switch_is_written_in_the_history(crew):
    with_rules(crew)
    switch(crew, "tester.weekly", False)
    entry = db.session.scalar(select(AuditEntry).where(AuditEntry.action == "trigger.switched"))
    assert entry.details == {"rule": "tester.weekly", "enabled": False}


def test_off_stays_off_when_the_posts_are_read_again(app, ctx, owner_id):
    company = make_company(app, owner_id)
    with transaction():
        posts.refresh_playbooks(company, actor=Actor.system())
    rules = [each for each in recipes.list_recipes(company) if each.enabled]
    assert rules, "the sample template has work that runs by itself"
    key = rules[0].key
    recipes.switch(company, key, False, actor=Actor.system())
    with transaction():
        posts.refresh_playbooks(company, actor=Actor.system())
    again = {each.key: each.enabled for each in recipes.list_recipes(company)}
    assert again[key] is False


def test_only_the_owner_sees_and_switches(app, ctx, owner_id):
    company = make_company(app, owner_id)
    make_staff(app, company, email="staff@example.com")
    make_user(app, email="other@example.com")
    url = f"/api/v1/companies/{company}/recipes"

    answer = Browser(app).get(url)
    assert answer.status_code == 200, answer.get_json()
    key = answer.get_json()["recipes"][0]["key"]
    off = Browser(app).put(f"{url}/{key}", {"enabled": False})
    assert off.status_code == 200 and off.get_json()["enabled"] is False
    assert Browser(app).put(f"{url}/no-such-rule", {"enabled": False}).status_code == 404
    for email in ("staff@example.com", "other@example.com"):
        assert Browser(app, email).get(url).status_code in (403, 404)
        assert Browser(app, email).put(f"{url}/{key}", {"enabled": True}).status_code in (403, 404)
