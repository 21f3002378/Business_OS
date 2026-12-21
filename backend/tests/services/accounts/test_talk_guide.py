"""Sprint 14 (S14-03): how-to questions are answered from a file, with no second call."""

from __future__ import annotations

import re
from pathlib import Path

from talking import ask, said

from app.core import guide
from app.core.sentences import LANGUAGES
from app.core.sentences import say as sentence
from app.services.accounts import app_settings

ROUTER = Path(__file__).resolve().parents[4] / "frontend" / "src" / "router.js"


def test_every_topic_has_steps_in_every_language():
    assert len(guide.topic_keys()) >= 14
    for key in guide.topic_keys():
        topic = guide.get(key)
        for language in LANGUAGES:
            found = topic["steps"].get(language)
            assert found, (key, language)
            assert len(found) <= 6 and all(line.strip() for line in found), (key, language)
        assert topic["who"] in ("owner", "admin")
        assert topic["needs"] in (None, "credits_on", "client_work", "inventory")


def test_every_page_of_the_guide_exists_in_the_router():
    router = ROUTER.read_text(encoding="utf-8")
    paths = set(re.findall(r"path: '/?([^']*)'", router))
    for key in guide.topic_keys():
        parts = [part for part in guide.get(key)["page"].split("/") if part]
        for part in parts:
            assert part in paths, (key, part)


def test_a_how_to_question_is_answered_from_the_file_with_one_call(money, model, user_id):
    model.wish = "how_to"
    model.topic = "write_down"
    ask(money.company_id, "How do I write down a payment?", user_id=user_id)
    model.work()

    last = said(money.company_id, user_id)[-1]
    assert last.text == "\n".join(guide.steps(guide.get("write_down"), "en"))
    assert last.details["words_by"] == "code"
    assert last.details["sources"] == [{"label": "Write something down", "to": "/"}]
    assert len(model.asked) == 1


def test_the_steps_come_in_the_language_of_the_question(money, model, user_id):
    model.wish, model.topic, model.language = "how_to", "add_person", "hi"
    ask(money.company_id, "मैं किसी को कैसे जोड़ूँ?", user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text.startswith(
        guide.steps(guide.get("add_person"), "hi")[0]
    )


def test_a_model_for_each_employee_is_a_real_topic_now(money, model, user_id):
    model.wish, model.topic = "how_to", "model_for_employee"
    ask(money.company_id, "How do I give one employee a cheaper model?", user_id=user_id)
    model.work()

    text = said(money.company_id, user_id)[-1].text
    assert "How strong is the AI" in text
    assert not text.startswith(sentence("guide_not_yet"))


def test_no_topic_ends_in_help(money, model, user_id):
    model.wish, model.topic = "how_to", "none"
    ask(money.company_id, "How do I fly to the moon?", user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text.startswith(sentence("help_intro"))


def test_credits_that_are_off_are_said_and_the_wallet_is_not_promised(
    money, model, user_id, monkeypatch
):
    model.wish, model.topic = "how_to", "ask_more_credits"
    monkeypatch.setattr(app_settings, "get", lambda key: False if key == "credits_on" else 1)
    ask(money.company_id, "How do I get more credits?", user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text == sentence("guide_credits_off")


def test_a_topic_the_model_made_up_ends_in_help(money, model, user_id):
    model.wish, model.topic = "how_to", "launch_rockets"
    ask(money.company_id, "How do I launch rockets?", user_id=user_id)
    model.work()

    assert said(money.company_id, user_id)[-1].text.startswith(sentence("help_intro"))
