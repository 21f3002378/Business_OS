"""S46-06: the month's plan. The run keeps a proposed plan and changes nothing else; only the
owner's **Use this plan** moves posts. The stand-in model only."""

from __future__ import annotations

import json
import uuid
from datetime import date

import pytest
from social_data import final_cut, finished, media, pack, video_order, words_on
from sqlalchemy import func, select
from studio import USER

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import UserText
from app.engine.workflows import start_workflow
from app.extensions import db
from app.models.history import AuditEntry, Event
from app.models.work import Task
from app.packs.social import material, plans
from app.packs.social import settings as social_settings
from app.packs.social.models import SocialPlan, SocialPost
from app.services.company import posts, team_setup

SETTINGS = {
    "platforms": {"youtube": 2, "instagram": 4, "linkedin": 2},
    "goal": "show_work",
    "tags": ["#studio"],
    "contact_line": "Write to us on our website.",
}
TITLES = ("A talk about light", "A walk through the studio", "The new logo film")


class Zoya:
    """The stand-in planner: reads the slots and material she is given and fills them as the test
    says, by platform name and title."""

    def __init__(self, monkeypatch, plan=None) -> None:
        self.asked: list[dict] = []
        self.plan = plan or self.month
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self.answer))

    @staticmethod
    def month(given):
        """YouTube and LinkedIn get the films as they are; Instagram two new clips of the talk."""
        talk, *films = [
            next(each["id"] for each in given["material"] if title in each["line"])
            for title in TITLES
        ]
        posts_ = []
        used = {}
        clips = 0
        for slot in given["slots"]:
            if slot["platform"] == "Instagram":
                if clips < 2:
                    clips += 1
                    posts_.append(
                        {"slot": slot["id"], "material": talk, "as": "new_clip", "because": ["G1"]}
                    )
                continue
            done = used.setdefault(slot["platform"], [])
            choice = next(each for each in [talk, *films] if each not in done)
            done.append(choice)
            posts_.append(
                {"slot": slot["id"], "material": choice, "as": "as_is", "because": ["G1"]}
            )
        return {"posts": posts_}

    def answer(self, request, route):
        first = next(each for each in request.messages if isinstance(each, UserText))
        given = json.loads(first.text.split("The facts:\n", 1)[1])
        self.asked.append(given)
        return self.plan(given)


@pytest.fixture
def ready(studio, monkeypatch):
    """A studio with Zoya, the video pack, three finished films allowed to be posted (the first one
    a talk with its words) and the owner's settings."""
    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    team_setup.apply(
        studio.company_id, "social_media", uuid.uuid4(), [{"key": "social_manager"}], actor=USER
    )
    pack(studio.company_id, "video")
    db.session.commit()
    for number, title in enumerate(TITLES):
        enquiry_id = finished(studio, days_ago=10 - number)
        video_order(studio.company_id, enquiry_id)
        main = media(studio.company_id, enquiry_id, role="main")
        if number == 0:
            words_on(studio.company_id, main)
        final_cut(studio.company_id, enquiry_id, title=title)
        material.set_may_post(studio.company_id, enquiry_id, True, actor=USER)
    social_settings.save_settings(studio.company_id, SETTINGS, actor=USER)
    db.session.commit()
    studio.work()
    return studio


def run(studio, month: str | None = None) -> Task:
    lead, _ = plans.start(studio.company_id, actor=USER, month=month)
    db.session.commit()
    while studio.sent_jobs:
        execute_task(studio.sent_jobs.pop(0)[0])
    return db.session.scalars(
        select(Task).where(Task.id == lead.id).execution_options(populate_existing=True)
    ).one()


def counts(company_id) -> dict[str, int]:
    found = {}
    for table in db.metadata.sorted_tables:
        if "company_id" in table.columns:
            found[table.name] = db.session.scalar(
                select(func.count()).select_from(table).where(table.c.company_id == company_id)
            )
    return found


WORK_RECORDS = {
    "tasks",
    "task_dependencies",
    "playbook_runs",
    "runs",
    "run_steps",
    "credit_entries",
    "events",
    "audit_log",
    "social_plans",
    "social_posts",
}


def _plans(company_id) -> list[SocialPlan]:
    return list(
        db.session.scalars(
            select(SocialPlan)
            .where(SocialPlan.company_id == company_id)
            .order_by(SocialPlan.seq)
            .execution_options(populate_existing=True)
        )
    )


def _posts(plan) -> list[SocialPost]:
    return list(
        db.session.scalars(
            select(SocialPost)
            .where(SocialPost.plan_id == plan.id)
            .order_by(SocialPost.day, SocialPost.seq)
            .execution_options(populate_existing=True)
        )
    )


def test_the_month_run_keeps_a_proposed_plan_and_changes_nothing_else(ready, monkeypatch):
    zoya = Zoya(monkeypatch)
    before = counts(ready.company_id)
    lead = run(ready)
    assert lead.status == "done", lead.status_reason
    after = counts(ready.company_id)
    changed = {name for name in after if after[name] != before[name]}
    assert changed <= WORK_RECORDS, changed - WORK_RECORDS

    (plan,) = _plans(ready.company_id)
    assert (plan.state, plan.month, plan.by_code) == ("proposed", date(2026, 12, 1), False)
    assert plan.task_id is not None
    rows = _posts(plan)
    # The plan of the rest of December: slots from the 16th on (today is the 14th)
    assert rows and all(each.day >= date(2026, 12, 16) for each in rows)
    assert all(each.state == "proposed" for each in rows)
    assert {each.platform for each in rows} == {"youtube", "instagram", "linkedin"}
    clips = [each for each in rows if each.new_clip]
    assert len(clips) == 2 and all(each.format == "clip" for each in clips)
    assert all(each.because == ["Show finished work"] for each in rows)
    assert all("Green Leaf" not in json.dumps(each.material) for each in rows)
    assert lead.result["headline"] == (
        f"Zoya planned {len(rows)} posts for December. They wait for your OK."
    )
    assert len(zoya.asked) == 1
    # Nothing was posted, ordered or asked: no post is past "proposed", no other work started
    events = db.session.scalars(
        select(Event.type).where(Event.company_id == ready.company_id, Event.type.like("social.%"))
    ).all()
    assert "social.plan_accepted" not in events and "social.post_due" not in events


def test_accept_moves_ticked_posts_and_skips_the_rest_in_one_transaction(ready, monkeypatch):
    Zoya(monkeypatch)
    run(ready)
    (plan,) = _plans(ready.company_id)
    rows = _posts(plan)
    ticked = [each.id for each in rows[:-1]]
    plans.accept(ready.company_id, plan.id, ticked, actor=USER)
    db.session.commit()

    plan, *_ = _plans(ready.company_id)
    assert plan.state == "accepted" and plan.decided_by == 1 and plan.decided_at
    states = {each.id: each.state for each in _posts(plan)}
    assert states[rows[-1].id] == "skipped"
    for each in rows[:-1]:
        assert states[each.id] == ("waiting_for_clip" if each.new_clip else "planned")
    entry = db.session.scalars(
        select(AuditEntry).where(
            AuditEntry.company_id == ready.company_id, AuditEntry.action == plans.ACCEPTED
        )
    ).one()
    assert len(entry.details["planned"]) == len(rows) - 1
    event = db.session.scalars(
        select(Event).where(Event.company_id == ready.company_id, Event.type == plans.ACCEPTED)
    ).one()
    assert event.payload == {"plan_id": str(plan.id), "clips": True}


def test_a_foreign_or_empty_tick_changes_nothing(ready, monkeypatch):
    Zoya(monkeypatch)
    run(ready)
    (plan,) = _plans(ready.company_id)
    for ticked in ([], [uuid.uuid4()]):
        with pytest.raises(ValidationFailedError):
            plans.accept(ready.company_id, plan.id, ticked, actor=USER)
        db.session.rollback()
    assert {each.state for each in _posts(plan)} == {"proposed"}
    assert _plans(ready.company_id)[0].state == "proposed"


def test_accept_twice_is_refused(ready, monkeypatch):
    Zoya(monkeypatch)
    run(ready)
    (plan,) = _plans(ready.company_id)
    ticked = [each.id for each in _posts(plan)]
    plans.accept(ready.company_id, plan.id, ticked, actor=USER)
    db.session.commit()
    with pytest.raises(AppError, match="This plan was answered already.") as raised:
        plans.accept(ready.company_id, plan.id, ticked, actor=USER)
    assert raised.value.status == 409


def test_a_newer_accepted_plan_makes_the_older_outdated(ready, monkeypatch):
    Zoya(monkeypatch)
    run(ready)
    first = _plans(ready.company_id)[0]
    plans.accept(ready.company_id, first.id, [each.id for each in _posts(first)], actor=USER)
    db.session.commit()
    # The next day the owner plans the same month again
    ready.days_later(1)
    run(ready)
    second = _plans(ready.company_id)[-1]
    assert second.id != first.id and second.state == "proposed"
    assert _plans(ready.company_id)[0].state == "accepted"
    plans.accept(ready.company_id, second.id, [_posts(second)[0].id], actor=USER)
    db.session.commit()
    older, newer = _plans(ready.company_id)
    assert (older.state, newer.state) == ("outdated", "accepted")
    assert {each.state for each in _posts(older)} == {"outdated"}


def test_a_newer_proposed_plan_makes_the_older_proposed_outdated(ready, monkeypatch):
    Zoya(monkeypatch)
    run(ready)
    ready.days_later(1)
    run(ready)
    older, newer = _plans(ready.company_id)
    assert (older.state, newer.state) == ("outdated", "proposed")
    assert {each.state for each in _posts(older)} == {"outdated"}


def test_plan_the_month_starts_once_a_day(ready, monkeypatch):
    Zoya(monkeypatch)
    first, created = plans.start(ready.company_id, actor=USER)
    db.session.commit()
    again, created_again = plans.start(ready.company_id, actor=USER)
    assert created and not created_again and again.id == first.id
    # The next month is a plan of its own; an earlier one is refused
    with pytest.raises(ValidationFailedError):
        plans.start(ready.company_id, actor=USER, month="2026-11")
    while ready.sent_jobs:
        execute_task(ready.sent_jobs.pop(0)[0])
    later, created_later = plans.start(ready.company_id, actor=USER, month="2027-01")
    assert created_later and later.id != first.id


def test_no_settings_or_no_zoya_is_refused(studio, monkeypatch):
    pack(studio.company_id, "social")
    db.session.commit()
    with pytest.raises(AppError, match="Choose where you post first.") as raised:
        plans.start(studio.company_id, actor=USER)
    assert raised.value.status == 409
    social_settings.save_settings(studio.company_id, SETTINGS, actor=USER)
    db.session.commit()
    with pytest.raises(AppError) as raised:
        plans.start(studio.company_id, actor=USER)
    assert raised.value.status == 409


def test_the_clock_plans_the_next_month(ready, monkeypatch):
    Zoya(monkeypatch)
    lead, _ = start_workflow(ready.company_id, plans.WORKFLOW, actor=Actor.system())
    db.session.commit()
    while ready.sent_jobs:
        execute_task(ready.sent_jobs.pop(0)[0])
    (plan,) = _plans(ready.company_id)
    assert plan.month == date(2027, 1, 1)
    assert min(each.day for each in _posts(plan)) >= date(2027, 1, 1)


def test_the_leader_says_where_things_stand_for_each_workflow(ready, monkeypatch):
    # Nothing fits: the model leaves every slot empty
    Zoya(monkeypatch, plan=lambda given: {"posts": []})
    lead = run(ready)
    assert lead.result["headline"] == (
        "Nothing fits this month: allow some finished work to be posted."
    )
    # Zoya could not plan: the AI said wrong things twice, so code planned and says so too
    ready.days_later(1)
    Zoya(monkeypatch, plan=lambda given: {"posts": [{"slot": "S99", "material": "M1"}]})
    lead = run(ready)
    plan = _plans(ready.company_id)[-1]
    assert plan.by_code and lead.result["by_code"]
    assert lead.result["headline"].startswith("Zoya planned")
