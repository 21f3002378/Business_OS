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
