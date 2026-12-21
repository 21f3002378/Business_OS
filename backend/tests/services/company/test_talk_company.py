"""S30-05: Aditi knows what the company is and does."""

from __future__ import annotations

import pytest
from talking import ask, said

from app.models.company import Company, CompanyPlan
from app.services.company import company_profile
from conftest import make_company

TEXT = (
    "We are a small video editing company in Pune. Clients send us raw footage on Google Drive "
    "and we edit reels. Two editors work with me. Call me on 98765 43210."
)


@pytest.fixture
def studio(app, ctx, owner_id):
    company_id = make_company(app, owner_id, is_sample=True)
    from app.extensions import db

    company = db.session.get(Company, company_id)
    company.settings = company.settings | {
        "business": {
            "lines": [{"key": "studio", "label": "Does digital work to order"}],
            "goods": [],
        }
    }
    db.session.add(
        CompanyPlan(company_id=company_id, description=TEXT, by_hand=False, data_origin="entered")
    )
    db.session.commit()
    return company_id


def test_the_profile_holds_the_description_without_the_phone_number(studio):
    found = company_profile.profile_of(studio)

    assert "video editing company in Pune" in found["what_it_does"]
    assert "98765" not in found["what_it_does"]
    assert found["kinds_of_business"] == ["Does digital work to order"]
    assert {each["name"] for each in found["team"]} >= {"Aditi"}


def test_a_company_without_a_description_says_nothing_about_it(app, ctx, owner_id):
    found = company_profile.profile_of(make_company(app, owner_id, is_sample=True))

    assert "what_it_does" not in found


def test_the_model_is_given_the_company(studio, owner_id, model):
    ask(studio, "what does my company do?", user_id=owner_id)
    model.work()

    seen = model.read()
    assert "your_company" in seen
    assert "video editing company in Pune" in seen
    assert "98765" not in seen


@pytest.fixture
def no_ai(monkeypatch):
    monkeypatch.setattr("app.engine.agent.gateway.some_model_may_read", lambda *_: False)


@pytest.mark.parametrize(
    "words",
    [
        "what does my company do?",
        "who works here?",
        "which departments do I have?",
        "meri company kya karti hai?",
        "hamare yahan kaun kaun kaam karta hai?",
        "मेरी कंपनी क्या करती है?",
    ],
)
def test_without_the_ai_code_answers_from_the_profile(studio, owner_id, model, no_ai, words):
    ask(studio, words, user_id=owner_id)
    model.work()

    assert model.asked == []
    reply = said(studio, owner_id)[-1].text
    assert "video editing company in Pune" in reply
    assert "Aditi" in reply
