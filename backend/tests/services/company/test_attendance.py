"""S18-07: present and absent. A person sets their own day; the one above corrects it."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.errors import ForbiddenError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models.history import AuditEntry
from app.services.company import attendance, people
from app.services.company.companies import get_company, today_in
from conftest import make_company, make_user

OWNER = Actor(kind="user", id="1")


@pytest.fixture
def team(app, ctx, owner_id):
    company_id = make_company(app, owner_id, name="Team")
    boss = people.add_person(
        company_id, name="Meera", title="Lead", department_id=None, reports_to_id=None,
        skills=[], actor=OWNER,
    )  # fmt: skip
    dev = people.add_person(
        company_id, name="Dev", title="Developer", department_id=None, reports_to_id=boss.id,
        skills=[], actor=OWNER,
    )  # fmt: skip
    other = people.add_person(
        company_id, name="Tess", title="Tester", department_id=None, reports_to_id=None,
        skills=[], actor=OWNER,
    )  # fmt: skip
    users = {}
    for member, email in (
        (boss, "meera@example.com"),
        (dev, "dev@example.com"),
        (other, "tess@example.com"),
    ):
        users[member.display_name] = make_user(app, email)
        member.user_id = users[member.display_name]
    db.session.commit()
    today = today_in(get_company(company_id))
    return company_id, {"Meera": boss, "Dev": dev, "Tess": other}, users, today


def test_a_person_sets_their_own_day(team):
    company_id, who, users, today = team

    row = attendance.set_day(
        company_id, who["Dev"].id, today, "present", None, user_id=users["Dev"]
    )

    assert (row.kind, row.by_user_id) == ("present", users["Dev"])
    again = attendance.set_day(
        company_id, who["Dev"].id, today, "half_day", "Doctor", user_id=users["Dev"]
    )
    assert again.id == row.id and again.note == "Doctor"


def test_a_person_cannot_set_the_day_of_another(team):
    company_id, who, users, today = team
    with pytest.raises(ForbiddenError):
        attendance.set_day(company_id, who["Tess"].id, today, "absent", None, user_id=users["Dev"])


def test_the_boss_corrects_a_day_and_the_trace_has_before_and_after(team):
    company_id, who, users, today = team
    attendance.set_day(company_id, who["Dev"].id, today, "present", None, user_id=users["Dev"])

    attendance.set_day(
        company_id, who["Dev"].id, today, "absent", "Called in sick", user_id=users["Meera"]
    )

    [trace] = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "attendance.corrected")
    ).all()
    assert trace.details["before"] == {"kind": "present", "note": ""}
    assert trace.details["after"] == {"kind": "absent", "note": "Called in sick"}


def test_eight_days_back_and_the_future_are_refused(team):
    company_id, who, users, today = team
    attendance.set_day(
        company_id, who["Dev"].id, today - timedelta(days=7), "absent", None, user_id=users["Dev"]
    )
    for day in (today - timedelta(days=8), today + timedelta(days=1)):
        with pytest.raises(ValidationFailedError):
            attendance.set_day(company_id, who["Dev"].id, day, "absent", None, user_id=users["Dev"])


def test_the_list_of_a_day_names_who_is_away(team):
    company_id, who, users, today = team
    attendance.set_day(company_id, who["Dev"].id, today, "leave", None, user_id=users["Dev"])
    attendance.set_day(company_id, who["Tess"].id, today, "half_day", None, user_id=users["Tess"])

    assert [each.person.display_name for each in attendance.away_on(company_id, today)] == ["Dev"]
    kinds = {each.person.display_name: each.kind for each in attendance.days_of(company_id, today)}
    assert kinds["Meera"] is None
    assert (kinds["Dev"], kinds["Tess"]) == ("leave", "half_day")


def test_somebody_of_another_company_cannot_use_the_route(app, team):
    company_id, who, users, today = team
    other = make_user(app, "outsider@example.com")
    from talking import Browser

    outsider = Browser(app, "outsider@example.com")
    url = f"/api/v1/companies/{company_id}/attendance"
    assert outsider.get(url).status_code == 404
    assert other
