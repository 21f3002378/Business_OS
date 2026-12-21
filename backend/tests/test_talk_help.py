"""Sprint 14 (S14-02): when the CEO does not understand, she says what she can do."""

from __future__ import annotations

import pytest
from talking import ask, said

from app.core.sentences import ready_questions
from app.core.sentences import say as sentence
from app.engine.gateway.adapters.fake import FakeAdapter


@pytest.fixture
def garbage(monkeypatch):
    """A model that answers with something the schema cannot use."""
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda request, route: {"nonsense": 1}))


@pytest.mark.parametrize("language", ["en", "hi", "hinglish"])
def test_a_lost_question_gets_what_she_can_do_in_each_language(money, model, user_id, language):
    model.language = language
    model.answers = [["Your cash is ₹950."]]  # a wrong number, so the check refuses it twice
    ask(money.company_id, "add new persons in the roles tester, reviewer", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text.startswith(sentence("help_intro", language))
    # The ready questions of this language are named, one line says how to add people
    words = ready_questions(language)
    for key in ("what_next", "free_money", "who_owes", "best_sellers"):
        assert words[key] in last.text
    # The questions of another kind of business are not named
    assert words["open_quotes"] not in last.text
    assert sentence("help_can_people", language) in last.text
    assert sentence("help_try", language) in last.text
    # At least three pages to go to, and nothing written by a model
    assert len(last.details["sources"]) >= 3
    assert last.details["words_by"] == "code"
    assert "not_sure" not in last.text


def test_garbage_from_the_model_is_help_not_a_failure(money, user_id, garbage, sent_jobs):
    from app.services.execution import execute_task

    ask(money.company_id, "do something strange", user_id=user_id)
    while sent_jobs:
        execute_task(sent_jobs.pop(0)[0])

    last = said(money.company_id, user_id)[-1]
    assert last.text.startswith(sentence("help_intro"))
    assert {"label": "Office", "to": "/office"} in last.details["sources"]


def test_the_help_offers_only_buttons_this_company_has(money, model, user_id):
    model.answers = [["Your cash is ₹950."]]
    ask(money.company_id, "something I want", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    keys = {offer["key"] for offer in last.details["offers"]}
    assert "hire" not in keys
    assert len(last.details["offers"]) <= 2


def test_a_wish_for_work_without_a_button_still_shows_where_to_go(money, model, user_id):
    model.wish = "work"
    model.offers = []
    model.answers = [["I cannot build a website for you."]]
    ask(money.company_id, "build me a website", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text.startswith("I cannot build a website for you.")
    assert sentence("help_try") in last.text
    assert len(last.details["sources"]) >= 3
