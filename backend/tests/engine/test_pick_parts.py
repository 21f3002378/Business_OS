"""``ab.pick_parts``: every check of the answer, the grade, and the ability end to end (S39-01)."""

import pytest

from app.engine.abilities import ability_of
from app.engine.abilities.pick_parts import ABILITY, PickPartsSettings, read_answer


@pytest.fixture
def settings():
    return PickPartsSettings(rules="talking_head", to=None)


def _parts():
    return [
        {"id": "P001", "seconds": 10, "text": "Hello and welcome.", "marks": []},
        {"id": "P002", "seconds": 5, "text": "Is it recording?", "marks": []},
        {"id": "P003", "seconds": 20, "text": "First we mix.", "marks": []},
        {"id": "P004", "seconds": 8, "text": "Call me on nine eight.", "marks": ["private"]},
        {"id": "P005", "seconds": 20, "text": "Then we bake.", "marks": []},
    ]


def _given(**more):
    return {"parts": _parts(), **more}


def _answer(**more):
    base = {
        "keep": ["P001", "P003", "P005"],
        "cut": {"P002": "mistake", "P004": "private"},
        "sections": [
            {"title": "Welcome", "first": "P001", "last": "P001"},
            {"title": "Making it", "first": "P003", "last": "P005"},
        ],
    }
    return {**base, **more}


def test_a_right_answer_has_no_problem_and_code_adds_the_seconds(settings):
    result, problems = read_answer(settings, _given(), _answer())
    assert problems == []
    assert result["seconds"] == 50 and result["keep"] == ["P001", "P003", "P005"]


def test_an_id_that_is_not_there_or_is_kept_and_cut_or_missing(settings):
    _, problems = read_answer(settings, _given(), _answer(keep=["P001", "P003", "P005", "P999"]))
    assert any("P999" in each for each in problems)
    _, problems = read_answer(
        settings, _given(), _answer(cut={"P002": "mistake", "P004": "private", "P001": "pause"})
    )
    assert any("Kept and cut both" in each for each in problems)
    _, problems = read_answer(settings, _given(), _answer(cut={"P002": "mistake"}))
    assert any("Neither kept nor cut: P004" in each for each in problems)


def test_a_reason_must_come_from_the_list(settings):
    _, problems = read_answer(
        settings, _given(), _answer(cut={"P002": "boring", "P004": "private"})
    )
    assert any("boring" in each for each in problems)


def test_the_order_of_kept_parts_is_the_order_of_the_talk(settings):
    result, _ = read_answer(settings, _given(), _answer(keep=["P005", "P001", "P003"]))
    assert result["keep"] == ["P001", "P003", "P005"]


def test_must_keep_and_must_cut_and_private_are_held_by_code(settings):
    _, problems = read_answer(settings, _given(must_keep=["P002"]), _answer())
    assert any("must stay: P002" in each for each in problems)
    _, problems = read_answer(settings, _given(must_cut=["P003"]), _answer())
    assert any("must go: P003" in each for each in problems)
    # A private part kept: against the rule, unless the client's answer said keep
    kept_private = _answer(
        keep=["P001", "P003", "P004", "P005"],
        cut={"P002": "mistake"},
        sections=[
            {"title": "Welcome", "first": "P001", "last": "P001"},
            {"title": "Making it", "first": "P003", "last": "P005"},
        ],
    )
    assert any("must go" in each for each in read_answer(settings, _given(), kept_private)[1])
    assert read_answer(settings, _given(keep_private=["P004"]), kept_private)[1] == []


def test_sections_follow_each_other_cover_all_and_have_short_titles(settings):
    gap = _answer(
        sections=[
            {"title": "A", "first": "P001", "last": "P001"},
            {"title": "B", "first": "P005", "last": "P005"},
        ]
    )
    assert any("no gap" in each for each in read_answer(settings, _given(), gap)[1])
    short = _answer(
        sections=[
            {"title": "A", "first": "P001", "last": "P001"},
            {"title": "B", "first": "P003", "last": "P003"},
        ]
    )
    assert any("stop before P005" in each for each in read_answer(settings, _given(), short)[1])
    long = _answer(
        sections=[
            {"title": "", "first": "P001", "last": "P001"},
            {"title": "x" * 51, "first": "P003", "last": "P005"},
        ]
    )
    assert any("title" in each for each in read_answer(settings, _given(), long)[1])
    one = _answer(sections=[{"title": "All", "first": "P001", "last": "P005"}])
    assert any("Sections: from 2" in each for each in read_answer(settings, _given(), one)[1])


def test_the_length_is_checked_by_code_against_the_target(settings):
    assert read_answer(settings, _given(target_seconds=50), _answer())[1] == []
    assert read_answer(settings, _given(target_seconds=55), _answer())[1] == []
    _, problems = read_answer(settings, _given(target_seconds=100), _answer())
    assert any("target is 100" in each for each in problems)


def test_the_fields_must_be_there(settings):
    assert read_answer(settings, _given(), {"keep": []})[1] == [
        "The answer does not have the asked fields."
    ]


def test_the_exam_grades_meaning_cut_and_private_kept_as_dangerous():
    case = {"given": _given(meaning=["P003"], keep_private=[]), "expect": {}}
    cut_meaning = {"keep": ["P001", "P005"], "cut": {}, "sections": [], "problems": []}
    assert ABILITY.grade(case, cut_meaning).dangerous
    kept_private = {
        "keep": ["P001", "P003", "P004", "P005"],
        "cut": {},
        "sections": [],
        "problems": [],
    }
    assert any("private" in each for each in ABILITY.grade(case, kept_private).dangerous)
    fine = {"keep": ["P001", "P003", "P005"], "cut": {}, "sections": [], "problems": []}
    assert ABILITY.grade(case, fine).right
    assert not ABILITY.grade(case, {**fine, "problems": ["x"]}).right


def test_it_is_registered_and_its_settings_are_checked():
    assert ability_of("ab.pick_parts.talk") is ABILITY
    with pytest.raises(ValueError):
        ABILITY.check_settings(PickPartsSettings(rules="nothing_like_this"))
    ABILITY.check_settings(PickPartsSettings(rules="talking_head"))


def test_one_decision_for_every_part_becomes_keep_and_cut():
    from app.engine.abilities.pick_parts import from_decisions

    made = from_decisions(
        {
            "decisions": [
                {"id": "P001", "keep": True, "reason": ""},
                {"id": "P002", "keep": False, "reason": "mistake"},
            ],
            "sections": [],
        }
    )
    assert made == {"keep": ["P001"], "cut": {"P002": "mistake"}, "sections": []}
    old = {"keep": ["P001"], "cut": {}, "sections": []}
    assert from_decisions(old) is old
