"""S16-06: the owner chooses who holds each post when the company is made (D124)."""

import pytest
from plans import Aditi
from sqlalchemy import select

from app.core.errors import ValidationFailedError
from app.extensions import db
from app.models.org import Member
from app.models.work import Workflow
from conftest import make_user


@pytest.fixture
def aditi(app, ctx, monkeypatch) -> Aditi:
    return Aditi(make_user(app), monkeypatch)


def real(aditi):
    seen = aditi.read(by_hand=True, is_sample=False)
    return aditi.answer(seen, "line:makes")


def members(company) -> dict[str, Member]:
    rows = db.session.scalars(select(Member).where(Member.company_id == company.id))
    return {row.role_key or row.display_name: row for row in rows}


def test_no_choice_gives_the_same_team_as_before(aditi):
    company = aditi.create(real(aditi))
    kinds = {row.kind for row in members(company).values()}

    assert "ai" in kinds
    assert "ceo" in members(company)


def test_a_company_with_the_ceo_only(aditi):
    seen = real(aditi)
    others = {m.key: "none" for m in seen.proposal.members if m.key != "ceo"}
    company = aditi.create(seen, posts=others)

    ai = [row for row in members(company).values() if row.kind == "ai"]
    assert [row.role_key for row in ai] == ["ceo"]
    enabled = db.session.scalars(
        select(Workflow).where(Workflow.company_id == company.id, Workflow.enabled.is_(True))
    ).all()
    # Only the weekly look, which the CEO leads alone (S45-02)
    assert [row.key for row in enabled] == ["management"]


def test_a_person_can_hold_a_post(aditi):
    seen = real(aditi)
    key = "finance_manager"
    assert key in {m.key for m in seen.proposal.members}
    company = aditi.create(seen, posts={key: "person"}, post_people={key: "Ravi"})

    found = [row for row in members(company).values() if row.display_name == "Ravi"]
    assert len(found) == 1
    assert found[0].kind == "human"


def test_the_ceo_cannot_be_left_out(aditi):
    seen = real(aditi)
    with pytest.raises(ValidationFailedError):
        aditi.create(seen, posts={"ceo": "none"})


def test_an_unknown_post_is_refused(aditi):
    with pytest.raises(ValidationFailedError):
        aditi.create(real(aditi), posts={"astronaut": "ai"})


# --- S18-02, S18-03: a software firm and posts for people only ------------------------------


DEVELOPERS = {"frontend_developer", "backend_developer", "tester", "code_reviewer"}


def software(aditi):
    seen = aditi.read(by_hand=True, is_sample=False)
    return aditi.answer(seen, "line:software")


def test_without_the_tick_there_are_no_software_posts(aditi):
    seen = aditi.read(by_hand=True, is_sample=False)
    seen = aditi.answer(seen, "line:projects")

    assert not DEVELOPERS & {m.key for m in seen.proposal.members}
    company = aditi.create(seen)
    assert company.template_key == "service_firm"


def test_the_tick_gives_the_software_posts_for_people_only(aditi):
    seen = software(aditi)
    shown = {m.key: m for m in seen.proposal.members}

    assert set(shown) >= DEVELOPERS
    assert all(shown[key].person_only for key in DEVELOPERS)
    assert not shown["sales_manager"].person_only


def test_a_software_firm_is_made_with_the_people_it_names(aditi):
    seen = software(aditi)
    company = aditi.create(
        seen,
        posts={"backend_developer": "person", "tester": "person"},
        post_people={"backend_developer": "Nisha"},
    )

    assert company.template_key == "software_firm"
    team = members(company)
    assert team["backend_developer"].kind == "human"
    assert team["backend_developer"].display_name == "Nisha"
    assert team["tester"].display_name == "Tester"
    # Nobody was named for the others, so they are not there, and nothing breaks
    assert "frontend_developer" not in team
    assert team["sales_manager"].kind == "ai"


def test_an_ai_employee_cannot_hold_a_developer_post(aditi):
    seen = software(aditi)

    with pytest.raises(ValidationFailedError) as error:
        aditi.create(seen, posts={"tester": "ai"})
    assert error.value.code == "post_person_only"
