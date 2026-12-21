"""S32-04: a staff login sees the work of its own department, and no other department's."""

import pytest
from sqlalchemy import select
from studio import USER
from talking import Browser

from app.extensions import db
from app.models.org import Department, Member
from app.services.accounts.users import get_user_by_email
from app.services.company import people
from app.services.talk import desk
from app.services.work import tasks
from conftest import make_staff


@pytest.fixture
def staff(app, studio):
    """A staff login that is the editor of the Studio department, and a task in each of two
    departments."""
    make_staff(app, studio.company_id)
    user = get_user_by_email("staff@example.com")
    dep = db.session.scalar(
        select(Department).where(
            Department.company_id == studio.company_id, Department.key == "service"
        )
    )
    other = db.session.scalars(
        select(Member).where(
            Member.company_id == studio.company_id,
            Member.kind == "ai",
            Member.department_id.is_not(None),
            Member.reports_to_id.is_not(None),
            Member.department_id != dep.id,
        )
    ).first()
    head = db.session.scalars(
        select(Member).where(Member.company_id == studio.company_id, Member.reports_to_id.is_(None))
    ).first()
    mine = people.add_person(
        studio.company_id,
        name="Ravi",
        title="Editor",
        department_id=dep.id,
        reports_to_id=head.id,
        skills=[],
        actor=USER,
    )
    mine.user_id = user.id
    colleague = people.add_person(
        studio.company_id,
        name="Asha",
        title="Editor",
        department_id=dep.id,
        reports_to_id=head.id,
        skills=[],
        actor=USER,
    )
    db.session.commit()
    own, _ = tasks.create_task(
        studio.company_id, type="person.work", title="Cut the reel", member=colleague, actor=USER
    )
    foreign, _ = tasks.create_task(
        studio.company_id, type="person.work", title="Money work", member=other, actor=USER
    )
    db.session.commit()
    return {"user": user, "own": own, "foreign": foreign, "mine": mine, "other": other}


def test_a_staff_login_sees_its_department_and_leadership_only(studio, staff):
    seen = desk.staff_members(studio.company_id, staff["user"].id)
    assert staff["mine"].id in seen and staff["other"].id not in seen


def test_another_departments_task_is_not_found_and_not_listed(app, studio, staff):
    base = f"/api/v1/companies/{studio.company_id}"
    web = Browser(app, "staff@example.com")
    assert web.get(f"{base}/tasks/{staff['foreign'].id}").status_code == 404
    assert web.get(f"{base}/tasks/{staff['own'].id}").status_code == 200
    listed = {each["id"] for each in web.get(f"{base}/tasks").json["tasks"]}
    assert str(staff["own"].id) in listed and str(staff["foreign"].id) not in listed


def test_the_owner_still_sees_everything(app, studio, staff):
    base = f"/api/v1/companies/{studio.company_id}"
    owner = Browser(app)
    assert owner.get(f"{base}/tasks/{staff['foreign'].id}").status_code == 200
