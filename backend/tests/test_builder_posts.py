"""S16-06: the owner chooses who holds each post when the company is made (D124)."""

import pytest
from plans import Aditi
from sqlalchemy import select

from app.core.errors import ValidationFailedError
from app.extensions import db
from app.models.org import Member
from app.models.work import Playbook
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
        select(Playbook).where(Playbook.company_id == company.id, Playbook.enabled.is_(True))
    ).all()
    assert enabled == []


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
