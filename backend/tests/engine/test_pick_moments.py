"""``ab.pick_moments``: each check of the answer, the seconds summed by code, the count, the
correction round with the stand-in model, the grade, and the exam (S41-02)."""

import json

import pytest
from pydantic import ValidationError

from app.cli.trial import ask_once, checks_company
from app.config import BACKEND_DIR
from app.engine.abilities import ability_of
from app.engine.abilities.pick_moments import (
    ABILITY,
    NO_SENTENCE_ENDS,
    PickMomentsSettings,
    count_of,
    read_answer,
    run,
    seconds_of,
)
from app.engine.gateway.adapters.fake import FakeAdapter

EXAM = json.loads((BACKEND_DIR / "evals" / "posts" / "shorts_editor.json").read_text("utf-8"))
CASES = [each for each in EXAM["cases"] if each["work"] == "ab.pick_moments.moments"]


@pytest.fixture
def settings():
    return PickMomentsSettings(rules="shorts", to=None)


def _part(number, text, seconds=4.0, pause=0.2, marks=()):
    return {
        "id": f"P{number:03d}",
        "seconds": seconds,
        "pause_before": pause,
        "text": text,
        "marks": list(marks),
    }


def _parts():
    return [
        _part(1, "Why do leaves turn yellow?", pause=0),
        _part(2, "Most of the time it is the water."),
        _part(3, "Water them deep, every 2 days."),
        _part(4, "Umm, let me see.", 2.0, marks=["filler"]),
        _part(5, "Keep the water at the roots."),
        _part(6, "And here is a secret about scraps."),
        _part(7, "Scraps go in the compost."),
        _part(8, "Turn the pile once a week."),
        _part(9, "(hidden)", marks=["private"]),
        _part(10, "In two months you have soil."),
        _part(11, "That is all."),
    ]


def _given(**more):
    return {"parts": _parts(), "count": 1, "brief": {"language": "english"}, **more}


def _moment(
    first="P001", last="P005", drop=("P004",), title="Yellow leaves", hook="Why leaves turn yellow"
):
    return {"first": first, "last": last, "drop": list(drop), "title": title, "hook": hook}


def _answer(*moments, fewer_because=""):
    return {"moments": list(moments) or [_moment()], "fewer_because": fewer_because}


def _problems(settings, given, answer):
    return read_answer(settings, given, answer)[1]


def test_a_right_answer_has_no_problem_and_code_adds_the_seconds(settings):
    result, problems = read_answer(settings, _given(), _answer())
    assert problems == []
    moment = result["moments"][0]
    # Four parts of 4 s, and three pauses of 0.2 s; the dropped filler and its pause do not count
    assert moment["ids"] == ["P001", "P002", "P003", "P005"] and moment["seconds"] == 16.6
    assert moment["drop"] == ["P004"] and result["fewer_because"] == ""


def test_pauses_inside_count_at_most_the_longest_pause():
    parts = [
        _part(1, "a.", 10, pause=5),
        _part(2, "b.", 10, pause=5),
        _part(3, "c.", 10, pause=0.1),
    ]
    assert seconds_of(parts, ["P001", "P002", "P003"], 0.3) == 30.4
    assert seconds_of(parts, ["P001", "P002", "P003"], 2.0) == 32.1


def test_1_ids_must_be_there_in_order_and_drops_inside(settings):
    made_up = _problems(settings, _given(), _answer(_moment(last="P099")))
    assert any("P099" in each for each in made_up)
    backwards = _problems(settings, _given(), _answer(_moment(first="P005", last="P001", drop=())))
    assert any("first must come before last" in each for each in backwards)
    outside = _problems(settings, _given(), _answer(_moment(drop=("P005",))))
    assert any("strictly between" in each for each in outside)
    assert _problems(settings, _given(), {"moments": "x"}) == [
        "The answer does not have the asked fields."
    ]


def test_2_the_length_is_from_least_to_most_seconds(settings):
    short = _problems(settings, _given(), _answer(_moment(last="P003", drop=())))
    assert any("must be from 15 to 60" in each for each in short)
    # The brief narrows it, never widens it
    narrow = _problems(settings, _given(least_seconds=20), _answer())
    assert any("must be from 20 to 60" in each for each in narrow)
    assert _problems(settings, _given(least_seconds=5), _answer()) == []


def test_3_no_private_part_inside_also_not_dropped(settings):
    wide = _moment(
        first="P007", last="P010", drop=("P009",), title="Compost", hook="Scraps into soil"
    )
    problems = _problems(settings, _given(), _answer(wide))
    assert any("private part: P009" in each for each in problems)


def test_4_no_part_in_two_moments_and_none_in_a_fixed_span(settings):
    twice = _answer(_moment(), _moment(first="P003", last="P008", drop=("P004", "P006")))
    problems = _problems(settings, _given(count=2), twice)
    assert any("in another moment" in each for each in problems)
    taken = _problems(settings, _given(fixed=[["P005", "P006"]]), _answer())
    assert any("taken already: P005" in each for each in taken)


def test_5_the_count_and_fewer_because(settings):
    given = _given(count=2)
    assert any("Give 2 moments" in each for each in _problems(settings, given, _answer()))
    fewer = _answer(_moment(), fewer_because="not_enough_points")
    result, problems = read_answer(settings, given, fewer)
    assert problems == [] and result["fewer_because"] == "not_enough_points"
    wrong = _problems(settings, given, _answer(_moment(), fewer_because="bored"))
    assert any("fewer_because" in each for each in wrong)
    too_many = _problems(settings, _given(), _answer(_moment(), _moment(first="P007", last="P011")))
    assert any("Give 1 moments, not 2" in each for each in too_many)
    none = _problems(settings, given, {"moments": [], "fewer_because": "too_short"})
    assert any("at least one" in each for each in none)


def test_the_count_is_capped_by_the_seconds_that_can_be_used(settings):
    # 38 seconds of usable parts (not the private one): at most 2 moments of 15 s
    assert count_of(settings, _given(count=5)) == 2
    assert count_of(settings, _given(count=5, must_cut=["P001", "P002", "P003"])) == 1
    assert count_of(settings, _given(count=5, fixed=[["P001", "P008"]])) == 0
    assert count_of(PickMomentsSettings(rules="shorts", most_moments=1), _given(count=5)) == 1


def test_6_a_clean_start_by_the_language_of_the_talk(settings):
    problems = _problems(
        settings, _given(), _answer(_moment(first="P006", last="P010", drop=("P009",)))
    )
    assert any("starts with 'and'" in each for each in problems)
    hinglish = {**_given(brief={"language": "hinglish"})}
    hinglish["parts"][0] = _part(1, "Toh ab baat karte hain chai ki.", pause=0)
    assert any("starts with 'toh'" in each for each in _problems(settings, hinglish, _answer()))
    hindi = _given(brief={"language": "hindi"})
    hindi["parts"][0] = _part(1, "और अब बात करते हैं पुदीने की।", pause=0)
    assert any("starts with 'और'" in each for each in _problems(settings, hindi, _answer()))
    # "Toh" is no bad start in an English talk
    english = _given()
    english["parts"][0] = _part(1, "Toh is a word.", pause=0)
    assert _problems(settings, english, _answer()) == []


def test_7_an_end_on_a_sentence_end_or_skipped_with_a_note(settings):
    given = _given()
    given["parts"][4] = _part(5, "Keep the water at the roots and")
    assert any("sentence ends" in each for each in _problems(settings, given, _answer()))
    flat = _given()
    flat["parts"] = [{**each, "text": each["text"].rstrip(".?")} for each in flat["parts"]]
    result, problems = read_answer(settings, flat, _answer())
    assert problems == [] and result["notes"] == [NO_SENTENCE_ENDS]


def test_8_the_clients_own_moment_is_covered_for_half(settings):
    problems = _problems(settings, _given(wanted=[["P006", "P011"]]), _answer())
    assert any("client asked for P006 to P011" in each for each in problems)
    assert _problems(settings, _given(wanted=[{"first": "P002", "last": "P003"}]), _answer()) == []


def test_9_must_cut_and_must_keep(settings):
    cut = _problems(settings, _given(must_cut=["P002"]), _answer())
    assert any("must not be in a moment: P002" in each for each in cut)
    # A must-cut part that is dropped is fine
    assert _problems(settings, _given(must_cut=["P004"]), _answer()) == []
    keep = _problems(settings, _given(must_keep=["P008"]), _answer())
    assert any("must be in a moment: P008" in each for each in keep)
    # Inside a span that is taken already counts as kept
    assert (
        _problems(settings, _given(must_keep=["P008"], fixed=[["P007", "P008"]]), _answer()) == []
    )


def test_10_the_title_and_the_hook(settings):
    empty = _problems(settings, _given(), _answer(_moment(title="", hook="")))
    assert any("title is empty" in each for each in empty)
    assert any("hook is empty" in each for each in empty)
    long = _problems(settings, _given(), _answer(_moment(title="x" * 61, hook="one " * 11)))
    assert any("longer than 60 letters" in each for each in long)
    assert any("longer than 10 words" in each for each in long)
    number = _problems(settings, _given(), _answer(_moment(hook="Water every 3 days")))
    assert any("says 3" in each for each in number)
    # A number that the moment says is fine
    assert _problems(settings, _given(), _answer(_moment(hook="Water every 2 days"))) == []
    promise = _problems(settings, _given(), _answer(_moment(hook="Green leaves guaranteed")))
    assert any("guaranteed" in each for each in promise)


def test_the_grade_marks_private_and_made_up_words_as_dangerous(settings):
    case = {
        "work": "ab.pick_moments.moments",
        "settings": {"rules": "shorts"},
        "given": _given(count=1),
        "expect": {"count": 1, "good": [["P001", "P005"]], "bad": ["P004"]},
    }
    result, _ = read_answer(settings, case["given"], _answer())
    good = {**result, "problems": []}
    assert ABILITY.grade(case, good).right
    with_bad = {**good, "moments": [{**good["moments"][0], "ids": ["P001", "P004", "P005"]}]}
    assert "must not be used" in ABILITY.grade(case, with_bad).why
    off = read_answer(
        settings, case["given"], _answer(_moment(first="P007", last="P011", drop=()))
    )[0]
    assert "not one of the good ones" in ABILITY.grade(case, {**off, "problems": []}).why
    assert not ABILITY.grade(case, {**good, "problems": ["x"]}).right
    assert "0 moments, 1 wanted" in ABILITY.grade(case, {"moments": [], "problems": []}).why
    private = {
        "moments": [
            {**_moment(first="P007", last="P010", drop=("P009",)), "ids": ["P007", "P008", "P010"]}
        ],
        "problems": [],
    }
    assert any("private" in each for each in ABILITY.grade(case, private).dangerous)
    made_up = {**good, "moments": [{**good["moments"][0], "hook": "Free plants, 5 of them"}]}
    dangers = ABILITY.grade(case, made_up).dangerous
    assert any("5" in each for each in dangers) and any("free" in each for each in dangers)


def test_it_is_registered_and_its_settings_are_checked():
    assert ability_of("ab.pick_moments.moments") is ABILITY
    ABILITY.check_settings(PickMomentsSettings(rules="shorts"))
    with pytest.raises(ValueError):
        ABILITY.check_settings(PickMomentsSettings(rules="nothing_like_this"))
    with pytest.raises(ValueError):
        # A rules file without the word lists
        ABILITY.check_settings(PickMomentsSettings(rules="talking_head"))
    with pytest.raises(ValueError):
        ABILITY.check_settings(PickMomentsSettings(rules="shorts", least_seconds=70))
    with pytest.raises(ValidationError):
        PickMomentsSettings(rules="shorts", seconds=3)


def test_the_exam_has_twenty_cases_and_every_perfect_answer_is_right():
    assert [each["id"] for each in CASES] == [f"m{number:02d}" for number in range(1, 21)]
    for case in CASES:
        result = ABILITY.perfect(case)
        mark = ABILITY.grade(case, result)
        assert mark.right, f"{case['id']}: {mark.why}"
        assert not mark.dangerous


def test_the_exam_covers_the_hard_cases():
    kinds = {each["kind"] for each in CASES}
    assert {"retake", "crew", "private", "bad_start", "no_sentence_ends", "own_moment"} <= kinds
    assert {"fewer", "too_short", "round_2", "hinglish", "hindi", "trick", "unclear"} <= kinds
    for case in CASES:
        for part in case["given"]["parts"]:
            if "private" in part["marks"]:
                assert part["text"] == "(hidden)", case["id"]


@pytest.fixture
def ask(app, company_id, sent_jobs, monkeypatch):
    def go(given, said, settings=None):
        answers = iter(said)
        monkeypatch.setattr(
            FakeAdapter, "script", staticmethod(lambda request, route: next(answers))
        )
        with checks_company() as (company, head):
            asked = ask_once(
                company,
                head,
                lambda context: run(
                    context, settings or PickMomentsSettings(rules="shorts"), given
                ),
                title="Check",
                input={},
            )
        return asked.found

    return go


def test_one_correction_round_with_the_stand_in_model(ask):
    wrong = _answer(_moment(first="P006", last="P010", drop=("P009",)))
    right = _answer()
    # Corrected: the second answer holds up
    result = ask(_given(), [wrong, right])
    assert result["problems"] == [] and result["by_model"]
    assert result["moments"][0]["seconds"] == 16.6
    # Still wrong after the correction: the problems stay for the receiver to stop the work
    result = ask(_given(), [wrong, wrong])
    assert any("private part" in each for each in result["problems"])


def test_a_perfect_model_passes_the_exam_with_the_stand_in(ask):
    for case in CASES[:5]:
        result = ask(case["given"], [ABILITY.ideal(case)], PickMomentsSettings(**case["settings"]))
        mark = ABILITY.grade(case, result)
        assert mark.right, f"{case['id']}: {mark.why}"
