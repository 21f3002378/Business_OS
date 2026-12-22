"""S45-02: the leader of the weekly look hands out the steps, then says where things stand; the
owner's press gives an existing company the weekly look. Stand-in jobs and the stand-in model."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.core.history import Actor
from app.core.task_kinds import PartResult, TaskContext
from app.engine.catalog.employee_spec import EmployeeSpecDoc, TaskType
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.tools import receivers
from app.engine.tools.receivers import Receiver
from app.engine.workflows import start_workflow
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import Task, Trigger, Workflow
from app.services.company import team_health
from app.services.company.companies import get_company
from app.services.company.specs import install_spec
from app.services.work import tasks
from app.workforce import management

OWNER = Actor(kind="user", id="1")
WORK = TaskType(
    key=management.WORK,
    title="Look at the week",
    tier="fast",
    settings={"to": "management.proposals", "most": 3},
)


def head(company_id) -> Member:
    return db.session.scalars(
        select(Member).where(Member.company_id == company_id, Member.reports_to_id.is_(None))
    ).one()


def with_weekly_look(company_id, monkeypatch) -> dict:
    # The CEO's job files get the work in S45-05; here the test gives it
    monkeypatch.setattr(management, "head_work", lambda role: WORK)
    done = management.start_for(company_id, actor=OWNER)
    db.session.commit()
    return done


def work_all(sent_jobs) -> list[str]:
    outcomes = []
    while sent_jobs:
        outcomes.append(execute_task(sent_jobs.pop(0)[0]))
    return outcomes


def test_start_the_weekly_look_keeps_the_owners_job_card_edits_and_runs_once(
    company_id, monkeypatch
):
    ceo = head(company_id)
    row = tasks.current_spec(ceo)
    edited = EmployeeSpecDoc.model_validate(row.spec).model_copy(
        update={"mission": "Run the shop the way the owner likes it."}
    )
    install_spec(
        get_company(company_id),
        ceo,
        edited,
        actor=OWNER,
        data_origin="generated",
        created_by="owner",
        keep_triggers=True,
    )
    db.session.commit()
    rules_before = db.session.scalar(
        select(db.func.count()).select_from(Trigger).where(Trigger.company_id == company_id)
    )

    assert with_weekly_look(company_id, monkeypatch) == {"work_added": True, "installed": True}

    spec = tasks.spec_doc(head(company_id))
    assert spec.mission == "Run the shop the way the owner likes it."
    assert spec.task_type(management.WORK) is not None
    assert db.session.scalar(select(Workflow.enabled).where(Workflow.key == "management"))
    # Only the weekly rule is new: the head's own rules were not installed again
    rules_after = db.session.scalar(
        select(db.func.count()).select_from(Trigger).where(Trigger.company_id == company_id)
    )
    assert rules_after == rules_before + 1
    added = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "job.work_added")
    ).one()
    assert added.details["work"] == management.WORK

    version = tasks.current_spec(head(company_id)).version
    assert with_weekly_look(company_id, monkeypatch) == {"work_added": False, "installed": False}
    assert tasks.current_spec(head(company_id)).version == version
    assert len(db.session.scalars(select(Workflow).where(Workflow.key == "management")).all()) == 1


def test_the_lead_hands_out_then_keeps_the_cards(company_id, monkeypatch, sent_jobs):
    with_weekly_look(company_id, monkeypatch)
    seen: dict = {}

    def gather(context, settings):
        facts = team_health.facts_of_week(
            context.parts["numbers"].result["facts"], context.parts["health"].result["facts"]
        )
        seen["facts"] = facts
        return {
            "facts": [{"id": each["id"], "text": each["text"]} for each in facts],
            "candidates": [
                {"id": "C1", "title": "Add the social media team", "facts": [facts[0]["id"]]}
            ],
        }

    def keep(context, settings, result):
        seen["picks"] = result["picks"]
        return {"proposal_ids": ["p1"] if result["picks"] else []}

    # The receiver of the cards comes with S45-05; a stand-in keeps them here
    monkeypatch.setitem(
        receivers._receivers, "management.proposals", Receiver("management.proposals", gather, keep)
    )
    monkeypatch.setattr(
        FakeAdapter,
        "script",
        staticmethod(
            lambda request, route: {
                "picks": [{"candidate": "C1", "because": [seen["facts"][0]["id"]]}]
            }
        ),
    )

    lead, created = start_workflow(company_id, "management", actor=OWNER)
    db.session.commit()
    assert created and lead.type == management.KEY
    work_all(sent_jobs)

    parts = {
        each.input["part"]: each
        for each in db.session.scalars(select(Task).where(Task.parent_id == lead.id))
    }
    assert set(parts) == {"numbers", "health", "propose"}
    assert parts["numbers"].type == "job.management.numbers"
    assert all(each.status == "done" for each in parts.values()), {
        key: (each.status, each.status_reason) for key, each in parts.items()
    }
    assert seen["picks"] == [{"candidate": "C1", "because": [seen["facts"][0]["id"]]}]

    done = db.session.get(Task, lead.id)
    db.session.refresh(done)
    assert done.status == "done"
    assert done.result["headline"] == "1 proposal this week."
    assert done.result["proposal_ids"] == ["p1"] and done.result["by_code"] is False
    lines = [line for team in done.result["health"] for line in team["lines"]]
    assert seen["facts"][0]["text"] in lines + done.result["numbers"]
    assert done.result["week_of"]


def test_a_propose_step_that_needed_help_ends_with_nothing_proposed(company_id):
    ceo = head(company_id)
    context = TaskContext(
        company_id=company_id,
        task_id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        member_id=ceo.id,
        type=management.KEY,
        input={},
        attempt=1,
        spec=tasks.spec_doc(ceo),
        deadline=0,
        parts={
            "numbers": PartResult({"facts": []}, 1, uuid.uuid4(), None),
            "health": PartResult(
                {
                    "week_of": "2026-12-21",
                    "facts": [{"id": "F1", "team": "company", "text": "A fact.", "signal": "x"}],
                },
                1,
                uuid.uuid4(),
                None,
            ),
        },
    )
    result = management.run_manage(context)
    assert (
        result["headline"]
        == f"{ceo.display_name} could not choose this week; nothing was proposed."
    )
    assert result["proposal_ids"] == [] and result["health"][0]["lines"] == ["A fact."]
