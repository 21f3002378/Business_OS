"""S45-02: a workflow may run by the clock. Each schedule becomes a rule that starts a run."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.core.history import Actor, emit_event
from app.core.transaction import transaction
from app.engine import recipes
from app.engine.catalog.employee_spec import SCHEDULE_DUE
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.catalog.workflow_files import _cached_workflows, install_workflow
from app.engine.tick import run_tick
from app.extensions import db
from app.models.company import Company
from app.models.work import Task, Trigger, Workflow
from app.services.company import posts
from app.services.work.tasks import now_utc

KEY = "management.weekly"


def weekly_look(app, company_id):
    """The weekly look's rule. A new company has it from the start (S45-02); one without it gets
    it installed here."""
    there = db.session.scalar(
        select(Workflow).where(Workflow.company_id == company_id, Workflow.key == "management")
    )
    if there is None:
        doc = _cached_workflows(app.config["WORKFLOWS_DATA_DIR"])["management"]
        company = db.session.get(Company, company_id)
        install_workflow(company, doc, actor=Actor.system(), data_origin="generated")
        db.session.commit()
    return db.session.scalar(
        select(Trigger).where(Trigger.company_id == company_id, Trigger.key == KEY)
    )


def due(at):
    db.session.execute(update(Trigger).where(Trigger.key == KEY).values(next_run_at=at))
    db.session.commit()


def leads():
    return list(
        db.session.scalars(
            select(Task).where(Task.type == "org.manage").execution_options(populate_existing=True)
        )
    )


def test_a_workflow_schedule_becomes_a_rule_that_starts_a_run(app, company_id):
    rule = weekly_look(app, company_id)
    assert (rule.kind, rule.action, rule.cron) == ("schedule", "start_playbook", "0 10 * * 1")
    assert rule.target["workflow"] == "management" and rule.enabled
    # Monday 10:00 where the business is
    assert rule.next_run_at > now_utc() and rule.next_run_at.weekday() in (0, 1)

    now = now_utc()
    due(now - timedelta(minutes=1))
    ticked = run_tick(now)
    assert ticked.schedules >= 1
    [lead] = leads()
    assert lead.workflow_run_id is not None and lead.input["because"] == "Every Monday at 10:00"
    moved = db.session.scalar(select(Trigger.next_run_at).where(Trigger.key == KEY))
    assert moved > now


def test_a_schedule_with_about_is_refused():
    with pytest.raises(ValueError, match="a run by the clock is about nothing"):
        WorkflowDoc.model_validate(
            {
                "key": "x",
                "version": 1,
                "title": "X",
                "lead": {"role": "ceo", "task_type": "org.manage"},
                "about": "enquiry_id",
                "schedules": [{"key": "weekly", "label": "Every Monday", "cron": "0 10 * * 1"}],
                "steps": [{"kind": "job", "key": "numbers", "job": "management.numbers"}],
            }
        )
    with pytest.raises(ValueError, match="five parts"):
        WorkflowDoc.model_validate(
            {
                "key": "x",
                "version": 1,
                "title": "X",
                "lead": {"role": "ceo", "task_type": "org.manage"},
                "schedules": [{"key": "weekly", "label": "Every Monday", "cron": "0 10 *"}],
                "steps": [{"kind": "job", "key": "numbers", "job": "management.numbers"}],
            }
        )


def test_the_rule_shows_under_what_runs_by_itself_and_can_be_switched_off(app, company_id):
    weekly_look(app, company_id)
    found = {each.key: each for each in recipes.list_recipes(company_id)}
    assert found[KEY].when == "Every Monday at 10:00"
    assert found[KEY].what == "The weekly look at the company" and found[KEY].enabled

    recipes.switch(company_id, KEY, False, actor=Actor.system())
    db.session.commit()
    # A refresh of the workflows keeps what the owner switched off
    posts.refresh_workflows(company_id, actor=Actor.system())
    db.session.commit()
    assert not db.session.scalar(select(Trigger.enabled).where(Trigger.key == KEY))
    due(now_utc() - timedelta(minutes=1))
    run_tick(now_utc())
    assert leads() == []


def test_two_ticks_start_one_run_a_week(app, company_id):
    weekly_look(app, company_id)
    now = now_utc()
    due(now - timedelta(minutes=1))
    first = run_tick(now)
    second = run_tick(now + timedelta(seconds=20))
    assert first.schedules >= 1 and second.schedules == 0
    assert len(leads()) == 1

    # The same occasion again (a second event for the same due time) starts nothing new
    rule = db.session.scalar(select(Trigger).where(Trigger.key == KEY))
    with transaction():
        emit_event(
            company_id, SCHEDULE_DUE, {"trigger_id": rule.id, "due_at": now - timedelta(minutes=1)}
        )
    run_tick(now + timedelta(seconds=40))
    assert len(leads()) == 1


def test_a_workflow_without_its_posts_waits_and_its_rule_too(app, company_id):
    """Without its lead: off, as every workflow that waits for a post."""
    from app.models.org import Member

    db.session.execute(
        update(Member)
        .where(Member.company_id == company_id, Member.role_key == "ceo")
        .values(status="retired")
    )
    db.session.commit()
    posts.refresh_workflows(company_id, actor=Actor.system())
    db.session.commit()
    rule = weekly_look(app, company_id)
    db.session.refresh(rule)
    assert not rule.enabled
    assert not db.session.scalar(select(Workflow.enabled).where(Workflow.key == "management"))


def test_new_companies_and_demo_fresh_have_the_weekly_look(app, ctx, owner_id):
    """Every template installs the weekly look, and every head's job file has the work (D281)."""
    from app.cli.demo import demo_fresh_command
    from app.models.company import Company, Membership
    from app.models.org import Member
    from app.services.company.templates import list_templates
    from app.services.work import tasks
    from app.workforce import management
    from conftest import OWNER_EMAIL, make_company

    def has_it(company_id) -> bool:
        head = db.session.scalars(
            select(Member).where(Member.company_id == company_id, Member.reports_to_id.is_(None))
        ).one()
        rule = db.session.scalar(
            select(Trigger).where(Trigger.company_id == company_id, Trigger.key == KEY)
        )
        return (
            management.has_weekly_look(company_id)
            and tasks.spec_doc(head).task_type(management.WORK) is not None
            and rule is not None
            and rule.enabled
        )

    for template in list_templates():
        company_id = make_company(
            app, owner_id, name=f"New {template.key}", template_key=template.key
        )
        assert has_it(company_id), template.key

    result = app.test_cli_runner().invoke(demo_fresh_command, [OWNER_EMAIL])
    assert result.exit_code == 0, result.output
    db.session.expire_all()
    samples = db.session.scalars(
        select(Company.id)
        .join(Membership, Membership.company_id == Company.id)
        .where(Company.is_sample, Company.archived_at.is_(None), Company.name.notlike("New %"))
    ).all()
    assert len(samples) == 3
    assert all(has_it(company_id) for company_id in samples)
