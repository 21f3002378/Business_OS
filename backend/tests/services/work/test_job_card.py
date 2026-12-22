"""S16-10: the owner changes the job card; a new version, undo, the first job again."""

import pytest
from office import USER
from sqlalchemy import func, select

from app.core.errors import NotFoundError, ValidationFailedError
from app.engine.agent import system_prompt
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.extensions import db
from app.models.history import AuditEntry
from app.models.org import Member
from app.models.work import Trigger
from app.models.workforce import EmployeeSpec
from app.services.work import job_card
from app.services.work.tasks import spec_doc
from conftest import csrf_headers, login, make_company, make_staff, make_user


def member(company_id, role="finance_manager") -> Member:
    return db.session.scalar(
        select(Member).where(Member.company_id == company_id, Member.role_key == role)
    )


def triggers(company_id) -> int:
    return db.session.scalar(
        select(func.count()).select_from(Trigger).where(Trigger.company_id == company_id)
    )


def change(company_id, who, **more):
    card = job_card.card_of(company_id, who.id)
    values = {
        "mission": card.mission,
        "duties": card.duties,
        "own_limits": card.own_limits,
    } | more
    return job_card.change_card(company_id, who.id, actor=USER, **values)


def test_a_change_is_a_new_version_the_next_prompt_has(company_id):
    who = member(company_id)
    before = triggers(company_id)
    card = change(
        company_id, who, duties=[*job_card.card_of(company_id, who.id).duties, "Tell me on Mondays"]
    )

    assert card.changed_by_owner and card.can_undo
    assert "Tell me on Mondays" in system_prompt(spec_doc(who))
    assert triggers(company_id) == before
    assert (
        db.session.scalar(
            select(func.count())
            .select_from(AuditEntry)
            .where(AuditEntry.action == "employee.job_card_changed")
        )
        == 1
    )


def test_undo_and_the_first_job(company_id):
    who = member(company_id)
    first = job_card.card_of(company_id, who.id)
    change(company_id, who, mission="Only look at the bills.")

    undone = job_card.undo(company_id, who.id, actor=USER)
    assert undone.mission == first.mission and not undone.can_undo
    with pytest.raises(ValidationFailedError):
        job_card.undo(company_id, who.id, actor=USER)

    change(company_id, who, mission="Another.")
    assert job_card.back_to_default(company_id, who.id, actor=USER).mission == first.mission


@pytest.mark.parametrize("duties", [[], [f"Duty {i}" for i in range(16)]])
def test_the_number_of_duties_is_checked(company_id, duties):
    with pytest.raises(ValidationFailedError):
        change(company_id, member(company_id), duties=duties)


def test_a_locked_line_comes_back(company_id):
    who = member(company_id)
    locked = job_card.card_of(company_id, who.id).locked_limits
    assert locked

    change(company_id, who, own_limits=["Never talk about prices"])
    doc = EmployeeSpecDoc.model_validate(db.session.get(EmployeeSpec, who.current_spec_id).spec)
    assert set(locked) <= set(doc.out_of_scope)
    assert "Never talk about prices" in doc.out_of_scope


def test_a_line_about_paying_is_a_warning_and_gives_no_tool(company_id):
    who = member(company_id)
    tools = spec_doc(who).tools
    card = change(company_id, who, duties=["You may pay the seller"])

    assert card.warnings == [job_card.WARNING]
    assert spec_doc(who).tools == tools


def test_a_person_has_no_job_card(company_id):
    ceo = member(company_id, "ceo")
    ceo.kind = "human"
    with pytest.raises(NotFoundError):
        job_card.card_of(company_id, ceo.id)


def test_only_the_owner_and_only_this_company(app, client, owner_id):
    company_id = make_company(app, owner_id)
    with app.app_context():
        who = member(company_id).id
    url = f"/api/v1/companies/{company_id}/members/{who}/job-card"
    make_staff(app, company_id)
    login(client, "staff@example.com")
    assert client.get(url).status_code == 403

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    assert client.get(url).status_code == 404

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    login(client)
    assert client.get(url).status_code == 200
