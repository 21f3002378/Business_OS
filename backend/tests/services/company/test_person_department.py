"""S30-06: a person on the team always has a department, chosen by the words of the job."""

import uuid

from sqlalchemy import select
from talking import Browser

from app.extensions import db
from app.models.org import Department, Member
from app.services.company import people, team_plan
from app.services.talk.person_words import department_key_for


def test_the_words_of_a_job_choose_a_department():
    assert department_key_for("Receptionist") == "sales"
    assert department_key_for("Video editor") == "service"
    assert department_key_for("Customer care executive") == "customer_support"
    assert department_key_for("Helper") is None
    # Only among those that are allowed
    assert department_key_for("Video editor", {"sales"}) is None
    # Whole words only
    assert department_key_for("Stockholm tourist") is None


def test_a_free_row_on_the_card_has_a_department_or_needs_one(money):
    card = team_plan.card_of(money.company_id, [], ["Receptionist", "Helper"])
    rows = {row["title"]: row for row in card["rows"]}
    assert rows["Receptionist"]["department"]["key"] == "sales"
    assert not rows["Receptionist"]["needs_department"]
    assert rows["Helper"]["department"] is None and rows["Helper"]["needs_department"]


def test_a_person_without_a_department_is_refused(app, money):
    url = f"/api/v1/companies/{money.company_id}/team-plan"
    body = {
        "group_id": str(uuid.uuid4()),
        "rows": [{"key": None, "kind": "person", "title": "Helper", "name": "Sam"}],
    }
    answer = Browser(app).post(url, body)
    assert answer.status_code == 422
    assert "Choose a department for Helper" in answer.get_json()["error"]["message"]


def test_a_fixed_department_is_added_with_its_person(app, money):
    url = f"/api/v1/companies/{money.company_id}/team-plan"
    found = people.department_for(money.company_id, "Receptionist")
    body = {
        "group_id": str(uuid.uuid4()),
        "rows": [
            {
                "key": None,
                "kind": "person",
                "title": "Receptionist",
                "name": "Meera",
                "department_key": found["key"],
            }
        ],
    }
    assert Browser(app).post(url, body).status_code == 200

    db.session.expire_all()
    member = db.session.scalar(select(Member).where(Member.display_name == "Meera"))
    department = db.session.get(Department, member.department_id)
    assert department.key == "sales"
