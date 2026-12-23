"""S45-12: internal orders in both teams' rooms, with who asked read from the run chain (D278).

The first test is also sprint 36's open test: a parent workflow asks a child through an
internal order. The posts and the job are fakes; nothing asks a model."""

import json
import uuid

import pytest
from sqlalchemy import select

from app.core.history import Actor
from app.core.task_kinds import HandOut
from app.engine.tools import jobs
from app.engine.workflows import start_workflow
from app.extensions import db
from app.models.org import Department, Member
from app.models.work import Task, WorkflowRun
from app.packs.client_work.between_teams import between_teams
from app.packs.client_work.models import Enquiry
from conftest import login, make_company, make_staff, make_user
from crew import KIND

SYSTEM = Actor.system()
OWNER = Actor(kind="user", id="1")
TITLE = "Pictures for the new list"


def doc(key, steps, lead, about):
    from app.engine.catalog.workflow_doc import WorkflowDoc

    return WorkflowDoc.model_validate(
        {
            "key": key,
            "version": 1,
            "title": key.capitalize(),
            "lead": {"role": lead, "task_type": KIND},
            "about": about,
            "steps": steps,
        }
    )


@pytest.fixture
def teams(crew, monkeypatch):
    """The CEO's workflow asks the procurement team for work through an internal order."""
    from app.engine.catalog.workflow_files import install_workflow
    from app.engine.workflows import next_parts
    from app.models.company import Company

    crew.ceo = crew.hire("ceo")
    crew.neha = crew.hire("procurement_manager")
    monkeypatch.setitem(jobs._jobs, "fake_job", jobs.Job("fake_job", "background", lambda *a: {}))
    company = db.session.get_one(Company, crew.company_id)
    making = [{"key": "make", "kind": "job", "job": "fake_job"}]
    child = doc("child", making, "procurement_manager", "enquiry_id")
    parent = doc(
        "parent",
        [
            {
                "key": "ask",
                "kind": "workflow",
                "workflow": "child",
                "subject": "internal_order",
                "settings": {"title": TITLE},
            }
        ],
        "ceo",
        "order_id",
    )
    for each in (child, parent):
        install_workflow(company, each, actor=SYSTEM, data_origin="system")
    db.session.commit()

    def lead(context):
        if not context.parts:
            raise HandOut(next_parts(context))
        return {"headline": "Done.", "parts": sorted(context.parts)}

    crew.work = lead
    return crew


def run_all() -> None:
    from app.engine.execution import execute_task

    while ready := list(db.session.scalars(select(Task).where(Task.status == "ready"))):
        for task in ready:
            execute_task(task.id)
        db.session.expire_all()


def department_of(member: Member) -> Department:
    return db.session.get_one(Department, member.department_id)


def test_between_teams_names_who_asked_from_the_run_chain(teams):
    leader, _ = start_workflow(teams.company_id, "parent", actor=SYSTEM, about="7")
    run_all()

    # a parent workflow asked a child through an internal order (sprint 36's open test)
    order = db.session.scalars(select(Enquiry).where(Enquiry.internal.is_(True))).one()
    assert order.text == TITLE
    child = db.session.scalars(select(WorkflowRun).where(WorkflowRun.part_id.is_not(None))).one()
    part = db.session.get_one(Task, child.part_id)
    assert (part.parent_id, part.part_kind, part.status) == (leader.id, "workflow", "done")

    [row] = between_teams(teams.company_id)
    ceo, neha = department_of(teams.ceo), department_of(teams.neha)
    assert ceo.id != neha.id
    assert (row.asked_by.name, row.asked_by.team_id, row.asked_by.team) == (
        teams.ceo.display_name,
        ceo.id,
        ceo.name,
    )
    assert (row.for_team.name, row.for_team.team_id) == (teams.neha.display_name, neha.id)
    assert (row.title, row.stage, row.known, row.by_owner) == (TITLE, "finished", True, False)

    # both rooms show it: one as asked of it, the other as asked by it
    assert [each.enquiry_id for each in between_teams(teams.company_id, ceo.id)] == [order.id]
    assert [each.enquiry_id for each in between_teams(teams.company_id, neha.id)] == [order.id]
    assert between_teams(teams.company_id, uuid.uuid4()) == []


def test_an_order_from_a_press_is_asked_by_the_owner(teams):
    from app.engine.tools.jobs import subject_maker

    made = subject_maker("internal_order")(teams.company_id, {"title": TITLE}, {})
    start_workflow(teams.company_id, "child", actor=OWNER, about=made["enquiry_id"])

    [row] = between_teams(teams.company_id)
    assert (row.by_owner, row.known, row.asked_by.name) == (True, True, None)
    assert row.for_team.name == teams.neha.display_name
    assert row.stage == "job"


def test_a_chain_that_cannot_be_read_is_another_team(teams):
    from app.engine.tools.jobs import subject_maker

    subject_maker("internal_order")(teams.company_id, {"title": TITLE}, {})

    [row] = between_teams(teams.company_id)
    assert (row.known, row.by_owner, row.asked_by.team, row.for_team.team) == (
        False,
        False,
        None,
        None,
    )
    assert row.stage == "new"


AMOUNT_WORDS = ("amount", "price", "minor", "total", "paid", "quote", "invoice")


def test_between_teams_shows_no_amount(app, owner_client, owner_id):
    from app.engine.tools.jobs import subject_maker

    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    with app.app_context():
        subject_maker("internal_order")(company_id, {"title": TITLE}, {})
        db.session.remove()
    url = f"/api/v1/companies/{company_id}/internal-orders"

    answer = owner_client.get(url)
    assert answer.status_code == 200, answer.get_json()
    [row] = answer.get_json()["orders"]
    assert row["title"] == TITLE and row["known"] is False
    words = json.dumps(answer.get_json()).casefold()
    keys = json.dumps(sorted(_keys(answer.get_json()))).casefold()
    assert not any(word in keys for word in AMOUNT_WORDS)
    assert "₹" not in words
    # the order card says it too
    card = owner_client.get(f"/api/v1/companies/{company_id}/client-work/enquiries").get_json()
    [shown] = card["enquiries"]
    assert shown["internal"] is True and shown["asked"]["known"] is False
    assert owner_client.get(f"{url}?department_id=nope").status_code == 422


def test_only_the_owner_reads_internal_orders(app, owner_client, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    url = f"/api/v1/companies/{company_id}/internal-orders"
    assert owner_client.get(url).get_json() == {"orders": []}

    stranger = app.test_client()
    make_user(app, "stranger@example.com")
    login(stranger, "stranger@example.com")
    assert stranger.get(url).status_code == 404

    make_staff(app, company_id)
    staff = app.test_client()
    login(staff, "staff@example.com")
    assert staff.get(url).status_code == 403


def _keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {key for each in value.values() for key in _keys(each)}
    if isinstance(value, list):
        return {key for each in value for key in _keys(each)}
    return set()
