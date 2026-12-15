"""Without the owner's yes the head is never a wall (S16-02, D127). No model is asked."""

from __future__ import annotations

import pytest
from talking import ask, said

from app.core.sentences import say as sentence
from conftest import make_company


@pytest.fixture
def real_company(app, ctx, owner_id, monkeypatch):
    monkeypatch.setattr("app.runtime.agent.gateway.some_model_may_read", lambda *_: False)
    return make_company(app, owner_id, is_sample=False)


def reply(model, company_id, owner_id, words):
    ask(company_id, words, user_id=owner_id)
    model.work()
    assert model.asked == []
    return said(company_id, owner_id)[-1]


def rows(message):
    return message.details["people_card"]["rows"]


@pytest.mark.parametrize(
    ("words", "titles"),
    [
        ("hire a person employee in marketing", ["Marketing team member"]),
        ("add a tester and a code reviewer", ["Tester", "Code reviewer"]),
        (
            "hire a frontend developer, a backend developer, a tester, a code reviewer, "
            "a project manager and a scrum master",
            [
                "Frontend developer",
                "Backend developer",
                "Tester",
                "Code reviewer",
                "Project manager",
                "Scrum master",
            ],
        ),
        ("sales mein ek banda chahiye", ["Team member"]),
        ("hamein do helper chahiye", ["Helper", "Helper"]),
    ],
)
def test_people_are_added_by_code_without_the_ai(real_company, owner_id, model, words, titles):
    message = reply(model, real_company, owner_id, words)
    assert [row["title"] for row in rows(message)] == titles


def test_a_department_in_the_sentence_starts_the_card(real_company, owner_id, model):
    message = reply(model, real_company, owner_id, "hire a person in sales")
    assert message.details["people_card"]["department_id"] is not None


@pytest.mark.parametrize(
    ("words", "topic"),
    [("how do I add a person?", "add_person"), ("where is my limit", "raise_limit")],
)
def test_how_to_questions_are_answered_by_code(real_company, owner_id, model, words, topic):
    message = reply(model, real_company, owner_id, words)
    assert "people_card" not in message.details
    assert message.details["sources"]
    assert sentence("no_ai_plain", name="x") not in message.text


def test_a_ready_question_is_answered_in_words(real_company, owner_id, model):
    message = reply(model, real_company, owner_id, "what should I do next")
    assert message.details["words_by"] == "code"
    assert "Allow the AI" not in message.text


@pytest.mark.parametrize("words", ["add 5 kg flour", "Why did sales fall in March?"])
def test_everything_else_gets_help_and_the_allow_button(real_company, owner_id, model, words):
    message = reply(model, real_company, owner_id, words)
    assert message.text.startswith(sentence("no_ai_plain", name="Aditi"))
    first = message.details["offers"][0]
    assert (first["key"], first["to"]) == ("allow_ai", "/control/this-company#ai")
