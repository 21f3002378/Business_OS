"""S47-02: a run keeps the version it started with; every change is a version (D301)."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import select
from studio import USER

from app.engine import workflows
from app.engine.execution import execute_task
from app.extensions import db
from app.models.definitions import Definition
from app.models.history import AuditEntry, Event
from app.models.management import ManagementProposal
from app.models.work import Workflow, WorkflowRun
from app.services.company import management, own_workflows


def _valid_days(studio, days: int) -> None:
    own_workflows.save_version(
        studio.company_id, "quote", {"settings": {"valid_days": days}}, actor=USER
    )
    db.session.commit()


def _run_of(task) -> WorkflowRun:
    return db.session.get(WorkflowRun, task.workflow_run_id)


def _row(studio) -> Workflow:
    return db.session.scalars(
        select(Workflow)
        .where(Workflow.company_id == studio.company_id, Workflow.key == "quote")
        .execution_options(populate_existing=True)
    ).one()


def test_a_run_started_before_a_change_keeps_its_version_to_the_end(studio):
    task = studio.prepare(studio.enquiry())
    # The leader hands out its first steps, then the owner changes the workflow
    execute_task(studio.sent_jobs.pop(0)[0])
    _valid_days(studio, 20)
    studio.work()
    studio.decide(task=task)

    assert _run_of(task).version == 1
    # Version 1 says a quote is valid for 15 days (14 Dec + 15)
    assert studio.quotes()[-1].valid_until == date(2026, 12, 29)
    assert workflows.run_doc(studio.company_id, task.workflow_run_id).settings["valid_days"] == 15


def test_a_run_started_after_a_change_runs_the_new_version(studio):
    _valid_days(studio, 20)
    task = studio.prepare(studio.enquiry())
    studio.work()
    studio.decide(task=task)

    assert _run_of(task).version == 2
    assert studio.quotes()[-1].valid_until == date(2027, 1, 3)


def test_set_setting_writes_a_new_version_and_the_old_event(studio):
    workflows.set_setting(studio.company_id, "quote", "follow_up_after_days", 5, actor=USER)
    db.session.commit()

    versions = db.session.scalars(
        select(Definition.version).where(Definition.company_id == studio.company_id)
    ).all()
    assert sorted(versions) == [1, 2]
    assert (_row(studio).version, _row(studio).definition["settings"]["follow_up_after_days"]) == (
        2,
        5,
    )
    entry = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "workflow.setting_changed")
    ).one()
    assert (entry.details["before"], entry.details["after"], entry.details["version"]) == (7, 5, 2)
    assert db.session.scalars(select(Event).where(Event.type == "workflow.setting_changed")).one()

    # The same value again makes no version
    workflows.set_setting(studio.company_id, "quote", "follow_up_after_days", 5, actor=USER)
    assert _row(studio).version == 2


def test_the_ceos_change_setting_card_makes_a_version(studio):
    card = ManagementProposal(
        id=uuid.uuid4(),
        company_id=studio.company_id,
        week_of=date(2026, 12, 14),
        kind="change_setting",
        target="quote.follow_up_after_days",
        value={"before": 7, "after": 10},
        title="Follow up after 10 days",
        reasons=["A reason with 3 in it."],
        state="open",
        data_origin="generated",
    )
    db.session.add(card)
    db.session.commit()

    management.do(studio.company_id, card.id, actor=USER)

    row = _row(studio)
    assert (row.version, row.definition["settings"]["follow_up_after_days"]) == (2, 10)
    newest = db.session.scalars(
        select(Definition).where(
            Definition.company_id == studio.company_id, Definition.version == 2
        )
    ).one()
    assert newest.state == "active" and newest.made_by == int(USER.id)


def test_old_runs_without_a_version_row_read_the_workflow_row(studio):
    task = studio.prepare(studio.enquiry())
    run = _run_of(task)
    assert db.session.scalars(select(Definition)).all() == []
    assert workflows.run_doc(studio.company_id, run.id).model_dump(mode="json") == (
        workflows.WorkflowDoc.model_validate(_row(studio).definition).model_dump(mode="json")
    )
    # A run of a version that has no row (from before sprint 47) reads the row too
    run.version = 9
    db.session.commit()
    assert workflows.run_doc(studio.company_id, run.id).key == "quote"
