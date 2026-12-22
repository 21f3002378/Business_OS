"""The core that AI posts are made of (S30-08, D174): a work key "ab.<ability>.<use>" finds its
kind, its settings are checked when the job file loads, its price is the ability's price."""

import pytest

from app.core.task_kinds import ability_key, get_task_kind
from app.engine.abilities import (
    Ability,
    Grade,
    Settings,
    ability_of,
    check_work,
    register_abilities,
)
from app.engine.abilities.checks import promises, words_stand_in
from app.engine.catalog.employee_spec import TaskType
from app.services.work import credits


class _Plain(Settings):
    name: str = "x"


@pytest.fixture(autouse=True)
def _a_test_ability():
    def check(settings):
        if settings.name == "missing":
            raise ValueError("the list 'missing' is not there")

    register_abilities(
        Ability(
            key="ab.fill_form_test",
            title="Test",
            settings=_Plain,
            run=lambda context, settings, given: {"ok": True},
            grade=lambda case, result: Grade(right=True),
            ideal=lambda case: {},
            perfect=lambda case: {},
            check_settings=check,
        )
    )


def _work(key, settings=None):
    return TaskType(key=key, title="t", tier="fast", settings=settings)


def test_a_key_with_a_use_finds_the_kind_of_its_ability():
    assert ability_key("ab.fill_form.order") == "ab.fill_form"
    assert get_task_kind("ab.fill_form_test.order") is not None
    assert get_task_kind("ab.nothing.order") is None


def test_the_ability_of_a_work_key():
    assert ability_of("ab.fill_form_test.order") is not None
    assert ability_of("sm.something") is None


def test_wrong_settings_are_named():
    assert check_work(_work("ab.fill_form_test.a", {"name": "fine"})) is None
    assert "colour" in (check_work(_work("ab.fill_form_test.a", {"colour": "red"})) or "")
    assert "missing" in (check_work(_work("ab.fill_form_test.a", {"name": "missing"})) or "")


def test_the_price_is_the_ability_price(app, ctx):
    assert credits.price_of("ab.write.reply") == credits.price_of("ab.write")


def test_words_stand_in_a_text():
    assert words_stand_in("Rohan  Sharma", "Hello, rohan sharma here")
    assert not words_stand_in("rohan sharma", "rohan and sharma")
    assert not words_stand_in("", "anything")


def test_promises_are_found():
    assert promises("We can do it for ₹5000") == ["₹"]
    assert "discount" in promises("I will give a discount")
    assert promises("What length should the video be?") == []


# --- Sentence counts and fixed layouts of text plans (S39-03) ---------------------------------


def test_a_text_plan_with_a_layout_checks_every_line():
    from app.engine.abilities.lists import get_plan
    from app.engine.abilities.write import layout_of, read_text, sentences_of

    plan = get_plan("video_titles")
    good = (
        "Title: How to cook dal\nDescription: A simple dal. Wash the lentils first.\n"
        "Thumbnails: Easy dal | Wash first | Ready now"
    )
    facts = {"topic": "dal"}
    found, problems = layout_of(plan, good)
    assert problems == [] and found["Title"] == "How to cook dal"
    assert read_text(plan, facts, {"text": good})[1] == []
    long_title = good.replace("How to cook dal", "x" * 71)
    assert any("at most 70" in each for each in layout_of(plan, long_title)[1])
    assert any(
        "exactly 3 pieces" in each for each in layout_of(plan, good.replace(" | Ready now", ""))[1]
    )
    assert any(
        "at least 2 sentences" in each
        for each in layout_of(plan, good.replace(" Wash the lentils first.", ""))[1]
    )
    assert any(
        "5 words" in each or "at most 4 words" in each
        for each in layout_of(plan, good.replace("Ready now", "A very long thumbnail text"))[1]
    )
    assert any(
        "'Thumbnails:'" in each for each in layout_of(plan, "Title: a\nDescription: A. B.")[1]
    )
    assert sentences_of("One. Two! Three? चार।") == ["One", "Two", "Three", "चार"]


def test_a_text_plan_can_ask_for_four_to_eight_sentences():
    from app.engine.abilities.lists import get_plan
    from app.engine.abilities.write import read_text

    plan = get_plan("video_plan")
    facts = {"sections": "Start, Middle", "length": "about 2 minutes"}
    four = (
        "We keep the points. We cut two mistakes. Sections: Start, Middle. It is about 2 minutes."
    )
    assert read_text(plan, facts, {"text": four})[1] == []
    assert any(
        "at least 4" in each
        for each in read_text(plan, facts, {"text": "Sections: Start, Middle, about 2 minutes."})[1]
    )
    nine = " ".join(f"Sentence {n}." for n in range(1, 10)) + " Start, Middle about 2 minutes"
    assert any("at most 8" in each for each in read_text(plan, facts, {"text": nine})[1])


def _names_plan(**more):
    from app.engine.abilities.lists import TextPlan

    return TextPlan(about="Notes of a talk", longest=100, **more)


def test_names_from_facts_finds_a_made_up_name():
    from app.engine.abilities.write import names_not_in, read_text

    facts = {"speakers": "Vikram and Asha", "what_was_said": "Vikram: we went to the hills"}
    plan = _names_plan(names_from_facts=True)
    ok = "Vikram and Asha talk about the hills. Then Asha says why."
    assert read_text(plan, facts, {"text": ok})[1] == []
    made_up = "Vikram and Asha talk. They thank Rahul for the help."
    problems = read_text(plan, facts, {"text": made_up})[1]
    assert any("Rahul" in each for each in problems)
    # A label, the start of a sentence and the start of a piece are not names
    assert names_not_in("Summary: Today we talk.\nPoints: Packing | Food first", "talk") == []


def test_names_from_facts_off_by_default():
    from app.engine.abilities.write import read_text

    facts = {"speakers": "Vikram and Asha"}
    text = "Vikram and Asha thank Rahul."
    assert read_text(_names_plan(), facts, {"text": text})[1] == []


def test_names_not_checked_in_devanagari_is_said():
    from app.engine.abilities.write import read_text

    facts = {"speakers": "Vikram"}
    result, problems = read_text(
        _names_plan(names_from_facts=True), facts, {"text": "विक्रम पहाड़ों के बारे में बात करते हैं।"}
    )
    assert problems == [] and result["names_checked"] is False
