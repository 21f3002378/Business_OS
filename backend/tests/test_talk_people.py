"""Sprint 14 (S14-04): "add these people" becomes a card, and only a press adds them."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select
from talking import Browser, ask, said

from app.core.sentences import say as sentence
from app.extensions import db
from app.models.org import Department, Member
from app.services.company import people
from conftest import make_company, make_staff, make_user
from shop import USER

SENTENCE = (
    "add new persons in the roles project manager, frontend, backend developer, "
    "scrum master, tester, code reviewer"
)
ROLES = [
    "Project manager",
    "Frontend developer",
    "Backend developer",
    "Scrum master",
    "Tester",
    "Code reviewer",
]


def rows(*titles):
    return [{"title": title, "name": "", "skills": []} for title in titles]


def humans(company_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(Member)
        .where(Member.company_id == company_id, Member.kind == "human")
    )


def post(app, email, url, body):
    return Browser(app, email).post(f"/api/v1{url}", body)


def test_the_sentence_of_mohit_gives_a_card_of_six_and_adds_nobody(money, model, user_id):
    model.wish = "add_people"
    model.people = rows(*ROLES)
    before = humans(money.company_id)
    ask(money.company_id, SENTENCE, user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    card = last.details["people_card"]
    assert [row["title"] for row in card["rows"]] == ROLES
    # An empty name takes the job title; nothing is wrong, so the card is ready
    assert [row["name"] for row in card["rows"]] == ROLES
    assert card["ready"] and not card["too_many"] and card["department_id"] is None
    assert last.text == "\n".join([sentence("people_card"), sentence("people_not_ai")])
    assert last.details["words_by"] == "code"
    assert humans(money.company_id) == before  # a sentence saves nothing (D81)
    assert len(model.asked) == 2


def test_the_card_is_in_hindi_for_a_hindi_sentence(money, model, user_id):
    model.wish, model.language = "add_people", "hi"
    model.people = rows("Tester")
    ask(money.company_id, "एक टेस्टर जोड़ दीजिए", user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text.startswith(sentence("people_card", "hi"))


def test_eleven_jobs_make_a_card_of_ten_with_a_note(money, model, user_id):
    model.wish = "add_people"
    model.people = rows(*[f"Job {number}" for number in range(11)])
    ask(money.company_id, "add eleven jobs", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert len(last.details["people_card"]["rows"]) == people.MOST_AT_ONCE
    assert last.details["people_card"]["too_many"]
    assert sentence("people_too_many", count=people.MOST_AT_ONCE) in last.text


def test_no_job_in_the_sentence_says_how_to_ask(money, model, user_id):
    model.wish = "add_people"
    model.people = []
    ask(money.company_id, "add something", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text == sentence("people_none")
    assert "people_card" not in last.details


def test_an_ai_developer_is_a_person_on_the_card(money, model, user_id):
    model.wish = "add_people"
    model.people = rows("AI developer")
    ask(money.company_id, "add an AI developer", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.details["people_card"]["rows"][0]["title"] == "AI developer"
    assert sentence("people_not_ai") in last.text


def test_a_name_of_the_owner_comes_back_in_place(money, model, user_id):
    model.wish = "add_people"
    model.people = [{"title": "Tester", "name": "Ravi", "skills": ["manual testing"]}]
    ask(money.company_id, "add Ravi as tester", user_id=user_id)
    model.work()

    row = said(money.company_id, user_id)[-1].details["people_card"]["rows"][0]
    assert (row["name"], row["skills"]) == ("Ravi", ["manual testing"])


def test_pressing_add_twice_adds_six_and_not_twelve(app, money, user_id):
    company = money.company_id
    group = str(uuid.uuid4())
    body = {"group_id": group, "people": rows(*ROLES)}
    before = humans(company)
    first = post(app, "owner@example.com", f"/companies/{company}/people/many", body)
    second = post(app, "owner@example.com", f"/companies/{company}/people/many", body)

    assert first.status_code == second.status_code == 200
    assert first.get_json()["already"] is False and second.get_json()["already"] is True
    assert [one["id"] for one in first.get_json()["people"]] == [
        one["id"] for one in second.get_json()["people"]
    ]
    assert humans(company) == before + 6
    added = first.get_json()["people"]
    assert [one["name"] for one in added] == ROLES  # an empty name took the title
    assert all(one["status"] == "invited" and not one["has_login"] for one in added)


def test_the_card_puts_the_people_in_the_chosen_department(app, money):
    company = money.company_id
    department = db.session.scalars(
        select(Department).where(Department.company_id == company)
    ).first()
    body = {
        "group_id": str(uuid.uuid4()),
        "department_id": str(department.id),
        "people": rows("Tester"),
    }
    response = post(app, "owner@example.com", f"/companies/{company}/people/many", body)

    assert response.status_code == 200
    assert response.get_json()["people"][0]["department_id"] == str(department.id)


def test_a_card_with_a_wrong_row_adds_nobody(app, money):
    company = money.company_id
    before = humans(company)
    body = {
        "group_id": str(uuid.uuid4()),
        "people": [
            {"title": "Tester", "name": "", "skills": []},
            {"title": "Writer", "name": "", "skills": [f"skill {n}" for n in range(9)]},
        ],
    }
    response = post(app, "owner@example.com", f"/companies/{company}/people/many", body)

    assert response.status_code == 422
    assert humans(company) == before  # all or nothing


def test_only_the_owner_adds_people_and_only_to_their_own_company(app, money):
    company = money.company_id
    make_staff(app, company)
    body = {"group_id": str(uuid.uuid4()), "people": rows("Tester")}
    assert (
        post(app, "staff@example.com", f"/companies/{company}/people/many", body).status_code == 403
    )

    other_owner = make_user(app, "other@example.com")
    other = make_company(app, other_owner, name="Other Co")
    mine, theirs = humans(company), humans(other)
    denied = post(app, "other@example.com", f"/companies/{company}/people/many", body)
    assert denied.status_code in (403, 404)
    assert (humans(company), humans(other)) == (mine, theirs)


def test_a_card_that_names_somebody_who_is_here_says_so(money):
    first = people.look_many(money.company_id, [{"title": "Tester", "name": "Ravi"}])
    people.add_person(
        money.company_id,
        name="Ravi",
        title="Tester",
        department_id=None,
        reports_to_id=None,
        skills=[],
        actor=__import__("shop").USER,
    )
    again = people.look_many(money.company_id, [{"title": "Tester", "name": "Ravi"}])

    assert first[0]["notes"] == []
    assert again[0]["notes"] == ["Somebody with this name and job is here already."]


@pytest.mark.parametrize("title", ["", "   "])
def test_a_row_without_a_title_is_a_problem(money, title):
    found = people.look_many(money.company_id, [{"title": title, "name": "X"}])

    assert found[0]["problems"] == ["A job title is needed."]


def test_the_talk_route_gives_the_card_to_the_page(app, money, model, user_id):
    model.wish = "add_people"
    model.people = rows("Tester")
    ask(money.company_id, "add a tester", user_id=user_id)
    model.work()

    body = Browser(app).get(f"/api/v1/companies/{money.company_id}/talk").get_json()

    card = body["messages"][-1]["people_card"]
    assert card["rows"][0]["title"] == "Tester" and card["ready"] is True


def test_a_people_card_that_was_used_says_who_was_added(app, money, model, user_id):
    model.wish = "add_people"
    model.people = rows("Tester")
    ask(money.company_id, "add a tester", user_id=user_id)
    model.work()
    url = f"/api/v1/companies/{money.company_id}/talk"
    card = Browser(app).get(url).get_json()["messages"][-1]["people_card"]
    assert card["added"] == []

    with app.app_context():
        members, _ = people.add_many(
            money.company_id,
            uuid.UUID(card["group_id"]),
            [{"title": "Tester", "name": "Meena"}],
            department_id=None,
            actor=USER,
        )
        member_id = str(members[0].id)

    card = Browser(app).get(url).get_json()["messages"][-1]["people_card"]
    assert card["added"] == [{"id": member_id, "name": "Meena"}]
