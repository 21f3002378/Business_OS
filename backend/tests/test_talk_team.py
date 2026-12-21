"""Sprint 25: a goal becomes a team card, and only a press adds anybody."""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import func, select
from talking import Browser, ask, said

from app.core.sentences import say as sentence
from app.extensions import db
from app.models.org import Member
from app.services.company import team_plan
from conftest import make_staff


def team(company_id) -> int:
    db.session.expire_all()
    return db.session.scalar(
        select(func.count())
        .select_from(Member)
        .where(Member.company_id == company_id, Member.status != "retired")
    )


def body(group=None):
    return {
        "group_id": group or str(uuid.uuid4()),
        "rows": [
            {"key": "analyst", "kind": "ai"},
            {"key": "marketing_lead", "kind": "person", "name": "Sam"},
        ],
    }


@pytest.mark.parametrize(
    ("language", "words"),
    [
        ("en", "I want to sell online"),
        ("hi", "मुझे ऑनलाइन बेचना है"),
        ("hinglish", "mujhe online bechna hai"),
    ],
)
def test_a_goal_gives_a_card_and_adds_nobody(money, model, user_id, language, words):
    model.wish, model.language = "plan_team", language
    model.posts = ["marketing_lead", "analyst"]
    before = team(money.company_id)
    ask(money.company_id, words, user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert [row["key"] for row in last.details["team_card"]["rows"]] == model.posts
    assert last.text == sentence("team_card", language)
    assert team(money.company_id) == before


def test_a_post_that_is_not_in_the_catalog_is_dropped(money):
    card = team_plan.card_of(money.company_id, ["analyst", "weapons", "ceo"], [])
    assert [row["key"] for row in card["rows"]] == ["analyst"]


def test_nothing_chosen_gives_no_card(money):
    assert team_plan.card_of(money.company_id, ["weapons"], []) is None


def test_a_persons_post_is_a_person_on_the_card(money):
    card = team_plan.card_of(money.company_id, ["marketing_lead"], [])
    assert card["rows"][0]["kind"] == "person" and card["rows"][0]["person_only"]


def test_pressed_twice_the_team_is_added_once(app, money):
    url = f"/api/v1/companies/{money.company_id}/team-plan"
    before = team(money.company_id)
    group = str(uuid.uuid4())
    first = Browser(app).post(url, body(group))
    second = Browser(app).post(url, body(group))

    assert first.status_code == second.status_code == 200, first.get_json()
    assert first.get_json() == second.get_json()
    assert team(money.company_id) == before + 2


def test_one_row_that_cannot_be_added_adds_nobody(app, money):
    url = f"/api/v1/companies/{money.company_id}/team-plan"
    before = team(money.company_id)
    wanted = body()
    wanted["rows"][1]["kind"] = "ai"
    assert Browser(app).post(url, wanted).status_code == 422
    assert team(money.company_id) == before


def test_staff_cannot_add_a_team(app, money):
    make_staff(app, money.company_id, email="staff@example.com")
    url = f"/api/v1/companies/{money.company_id}/team-plan"
    assert Browser(app, "staff@example.com").post(url, body()).status_code == 403
