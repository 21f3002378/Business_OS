"""Sprint 26: the desk of an employee, from saved rows only."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from talking import Browser

from app.extensions import db
from app.models.auth import User
from app.models.control import Approval
from app.models.org import Member
from app.models.work import Task
from conftest import OWNER_EMAIL, make_company, make_staff, make_user


@pytest.fixture
def firm(app, ctx, owner_id):
    company = make_company(app, owner_id)
    team = {
        m.role_key: m
        for m in db.session.scalars(select(Member).where(Member.company_id == company))
    }
    return company, team["ceo"], team["finance_manager"]


def task(company, member, title, parent=None, status="done", headline=None):
    row = Task(
        company_id=company,
        type="test.work",
        title=title,
        assignee_id=member.id,
        created_by_kind="system",
        created_by_id="test",
        parent_id=parent,
        status=status,
        status_reason="The records are empty." if status == "needs_help" else None,
        result={"headline": headline} if headline else None,
        data_origin="system",
    )
    db.session.add(row)
    db.session.commit()
    return row


def desk(app, company, member, email=None):
    browser = Browser(app, email) if email else Browser(app)
    return browser.get(f"/api/v1/companies/{company}/members/{member.id}/desk")


def test_up_is_what_was_given_and_what_came_of_it(app, firm):
    company, ceo, finance = firm
    lead = task(company, ceo, "Look at the month")
    done = task(company, finance, "Count the money", parent=lead.id, headline="All is paid.")
    stuck = task(company, finance, "Find the bills", status="needs_help")

    found = desk(app, company, finance).get_json()

    said = {(line["kind"], line["text"]) for line in found["up"]}
    assert said == {
        ("given", "Count the money"),
        ("reported", "All is paid."),
        ("given", "Find the bills"),
        ("stuck", "The records are empty."),
    }
    assert {line["task_id"] for line in found["up"]} == {str(done.id), str(stuck.id)}
    giver = next(
        line for line in found["up"] if (line["kind"], line["task_id"]) == ("given", str(done.id))
    )
    assert found["boss"] == ceo.display_name
    assert giver["who"] == ceo.display_name


def test_down_is_what_it_passed_on_and_the_answers(app, firm):
    company, ceo, finance = firm
    lead = task(company, ceo, "Look at the month", status="waiting_children")
    part = task(company, finance, "Count the money", parent=lead.id, headline="All is paid.")

    found = desk(app, company, ceo).get_json()

    assert {(line["kind"], line["who"], line["task_id"]) for line in found["down"]} == {
        ("passed", finance.display_name, str(part.id)),
        ("answered", finance.display_name, str(part.id)),
    }


def test_a_request_to_the_owner_is_a_line(app, firm):
    company, _, finance = firm
    row = task(company, finance, "Order jars", status="waiting_approval")
    db.session.add(
        Approval(
            company_id=company,
            task_id=row.id,
            requested_by_id=finance.id,
            round=1,
            action={},
            summary="Order 100 jars",
            expires_at=datetime.now(UTC) + timedelta(days=1),
            data_origin="system",
        )
    )
    db.session.commit()
    found = desk(app, company, finance).get_json()
    assert "Order 100 jars" in [line["text"] for line in found["up"] if line["kind"] == "asked"]


def test_an_empty_desk_has_no_lines(app, firm):
    company, _, finance = firm
    found = desk(app, company, finance).get_json()
    assert found["up"] == [] and found["down"] == []


def person(company, app, email, boss):
    make_staff(app, company, email=email)
    user = db.session.scalar(select(User).where(User.email == email))
    member = Member(
        id=uuid.uuid4(),
        company_id=company,
        kind="human",
        display_name=email.split("@")[0],
        title="Helper",
        user_id=user.id,
        reports_to_id=boss.id,
        status="active",
        data_origin="system",
    )
    db.session.add(member)
    db.session.commit()
    return member


def test_staff_open_their_own_desk_and_those_below_and_no_other(app, firm):
    company, ceo, finance = firm
    lead = person(company, app, "lead@example.com", ceo)
    helper = person(company, app, "helper@example.com", lead)

    assert desk(app, company, lead, "lead@example.com").status_code == 200
    assert desk(app, company, helper, "lead@example.com").status_code == 200
    # A desk of this company that is not theirs: not allowed (it was "not found" before S29-07)
    assert desk(app, company, lead, "helper@example.com").status_code == 403
    assert desk(app, company, finance, "helper@example.com").status_code == 403
    refused = desk(app, company, ceo, "lead@example.com")
    assert refused.status_code == 403
    assert refused.get_json()["error"]["code"] == "desk_not_yours"


def test_the_office_says_which_desks_a_login_may_open(app, firm):
    company, ceo, finance = firm
    lead = person(company, app, "lead@example.com", ceo)
    helper = person(company, app, "helper@example.com", lead)

    def may(email):
        graph = Browser(app, email).get(f"/api/v1/companies/{company}/org/graph").get_json()
        return {m["id"] for m in graph["members"] if m["may_open_desk"]}

    assert may("lead@example.com") == {str(lead.id), str(helper.id)}
    assert may("helper@example.com") == {str(helper.id)}
    assert str(finance.id) in may(OWNER_EMAIL) and str(ceo.id) in may(OWNER_EMAIL)


def test_staff_get_no_use_and_no_requests(app, firm):
    company, ceo, _ = firm
    lead = person(company, app, "lead@example.com", ceo)
    found = desk(app, company, lead, "lead@example.com").get_json()
    assert found["use"] is None


def test_another_owner_gets_404(app, firm):
    company, _, finance = firm
    make_user(app, "other@example.com")
    assert desk(app, company, finance, "other@example.com").status_code == 404


def test_finished_work_is_found_by_a_word_of_its_title(app, firm):
    company, _, finance = firm
    task(company, finance, "Count the money")
    task(company, finance, "Find the bills")
    url = f"/api/v1/companies/{company}/tasks?member_id={finance.id}&q=bills"
    found = Browser(app).get(url).get_json()
    assert [each["title"] for each in found["tasks"]] == ["Find the bills"]
