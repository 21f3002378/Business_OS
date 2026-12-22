"""S30-04: digital work to order is a kind of business of its own, and it makes no production."""

import pytest
from plans import Aditi
from sqlalchemy import select

from app.extensions import db
from app.models.company import CompanyPack
from app.models.org import Department, Member
from conftest import make_user


@pytest.fixture
def aditi(app, ctx, monkeypatch) -> Aditi:
    return Aditi(make_user(app), monkeypatch)


def test_a_studio_by_hand_has_a_studio_and_no_production(aditi):
    seen = aditi.read("We edit videos.", by_hand=True, is_sample=False)
    assert "department:production" not in {q.key for q in seen.questions}

    company = aditi.create(aditi.answer(seen, "line:studio"))

    departments = {
        d.key: d.name
        for d in db.session.scalars(select(Department).where(Department.company_id == company.id))
    }
    assert departments["service"] == "Studio"
    assert {"sales", "finance", "customer_support"} <= set(departments)
    assert not {"production", "inventory", "procurement", "delivery"} & set(departments)
    team = {
        m.role_key
        for m in db.session.scalars(select(Member).where(Member.company_id == company.id))
    }
    assert {"ceo", "sales_manager", "finance_manager"} <= team
    packs = set(
        db.session.scalars(select(CompanyPack.pack_key).where(CompanyPack.company_id == company.id))
    )
    assert "client_work" in packs


def test_a_service_added_later_is_called_studio(aditi):
    from app.services.company import posts

    seen = aditi.read("We edit videos.", by_hand=True, is_sample=False)
    company = aditi.create(aditi.answer(seen, "line:studio"))
    # The people of the department go with it (the Studio lead and the editor were made)
    gone = select(Department.id).where(
        Department.company_id == company.id, Department.key == "service"
    )
    db.session.execute(
        Member.__table__.update().where(Member.department_id.in_(gone)).values(department_id=None)
    )
    db.session.execute(
        Department.__table__.delete().where(
            (Department.company_id == company.id) & (Department.key == "service")
        )
    )
    posts._ensure_department(company, "service")

    name = db.session.scalar(
        select(Department.name).where(
            Department.company_id == company.id, Department.key == "service"
        )
    )
    assert name == "Studio"
