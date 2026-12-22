"""``ab.pick_sections``: each check of the answer, the count from the length, the blocks of a
long talk, the correction round with the stand-in model, the grade, the exam (S42-08)."""

import json

import pytest
from pydantic import ValidationError

from app.cli.trial import ask_once, checks_company
from app.config import BACKEND_DIR
from app.engine.abilities.pick_sections import (
    ABILITY,
    NO_FIRST_START,
    PickSectionsSettings,
    blocks_of,
    limits_of,
    read_answer,
    run,
)
from app.engine.gateway.adapters.fake import FakeAdapter

EXAM = json.loads((BACKEND_DIR / "evals" / "posts" / "video_editor.json").read_text("utf-8"))
CASES = [each for each in EXAM["cases"] if each["work"] == "ab.pick_sections.chapters"]


@pytest.fixture
def settings():
    return PickSectionsSettings(rules="chapters", to=None)


def _part(number, text, start, seconds=10.0, speaker="Vikram"):
    return {
        "id": f"P{number:03d}",
        "start": start,
        "seconds": seconds,
        "speaker": speaker,
        "text": text,
    }


def _parts():
    """Twelve parts of 10 s (two minutes): topics at P001, P005 and P009."""
    texts = [
        "Welcome to the show about the hills.",
        "We plan the trip with 4 days.",
        "Book rooms six weeks before.",
        "Choose a bus that is not full.",
        "Now, what do we pack?",
        "A second pair of shoes first.",
        "Three thin layers beat one coat.",
        "A soft bag is easy to carry.",
        "And the food, Asha?",
        "Small family places are the best.",
        "Carry dry fruit for the road.",
        "Thank you for listening.",
    ]
    return [
        _part(n + 1, text, n * 10.5, speaker="Vikram" if n % 2 == 0 else "Asha")
        for n, text in enumerate(texts)
    ]


def _given(**more):
    return {
        "parts": _parts(),
        "names": ["Vikram", "Asha"],
        "brief": {"language": "english"},
        **more,
    }


def _answer(*pairs):
    pairs = pairs or (("P001", "The plan"), ("P005", "Packing"), ("P009", "Food"))
    return {"sections": [{"first": first, "title": title} for first, title in pairs]}


def _titled(first, second="B", third="C"):
    return _answer(("P001", first), ("P005", second), ("P009", third))


def _problems(settings, given, answer):
    return read_answer(settings, given, answer)[1]


def test_a_right_answer_has_no_problem_and_code_makes_the_ends_and_times(settings):
    result, problems = read_answer(settings, _given(), _answer())
    assert problems == []
    first, second, third = result["sections"]
    assert (first["first"], first["last"]) == ("P001", "P004")
    assert (second["first"], second["last"]) == ("P005", "P008")
    assert third["last"] == "P012" and third["start"] == 84.0
    assert first["seconds"] == 41.5 and second["start"] == 42.0


def test_the_count_comes_from_the_length(settings):
    least, most = limits_of(settings, _given())
    assert (least, most) == (3, 4)  # 126 s of talk, 30 s for a section
    short = {"parts": _parts()[:5]}
    assert limits_of(settings, short) == (1, 1)
    assert any(
        "from 3 to 4" in each for each in _problems(settings, _given(), _answer(("P001", "A")))
    )
    five = _answer(("P001", "A"), ("P003", "B"), ("P005", "C"), ("P007", "D"), ("P009", "E"))
    assert any("from 3 to 4" in each for each in _problems(settings, _given(), five))


def test_1_ids_are_parts_in_order_and_never_twice(settings):
    unknown = _problems(settings, _given(), _answer(("P001", "A"), ("P099", "B"), ("P005", "C")))
    assert any("P099" in each for each in unknown)
    twice = _problems(
        settings, _given(), _answer(("P001", "A"), ("P005", "B"), ("P005", "C"), ("P009", "D"))
    )
    assert any("Two sections start at P005" in each for each in twice)
    assert _problems(settings, _given(), {"sections": 3}) == [
        "The answer does not have the asked fields."
    ]


def test_the_first_section_is_moved_to_the_first_part_and_it_is_said(settings):
    result, problems = read_answer(
        settings, _given(), _answer(("P002", "The plan"), ("P005", "Packing"), ("P009", "Food"))
    )
    assert problems == [] and NO_FIRST_START in result["notes"]
    assert result["sections"][0]["first"] == "P001"


def test_3_each_section_is_long_enough(settings):
    short = _answer(("P001", "The plan"), ("P003", "Rooms"), ("P004", "Bus"), ("P009", "Food"))
    problems = _problems(settings, _given(), short)
    assert any("(P003)" in each and "at least 30" in each for each in problems)


def test_4_titles_are_not_empty_long_or_the_same(settings):
    empty = _problems(settings, _given(), _titled(""))
    assert any("title is empty or longer" in each for each in empty)
    long_title = "x" * 61
    longer = _problems(settings, _given(), _titled(long_title))
    assert any("title is empty or longer" in each for each in longer)
    same = _problems(settings, _given(), _answer(("P001", "Plan"), ("P005", "plan"), ("P009", "C")))
    assert any("same title" in each for each in same)


def test_5_numbers_and_names_in_a_title_are_said_in_the_section(settings):
    number = _problems(settings, _given(), _titled("Plan for 7 days"))
    assert any("says 7" in each for each in number)
    said = _problems(settings, _given(), _titled("A plan of 4 days"))
    assert said == []
    name = _problems(settings, _given(), _titled("Plan with Rahul"))
    assert any("Rahul" in each for each in name)
    brief_name = _problems(settings, _given(), _titled("Plan by Asha"))
    assert brief_name == []


def test_6_no_promise_in_a_title(settings):
    problems = _problems(settings, _given(), _titled("A guaranteed plan"))
    assert any("guarantee" in each.lower() for each in problems)


def test_7_every_must_start_id_starts_a_section(settings):
    given = _given(must_start=["P003"])
    assert any("must start at P003" in each for each in _problems(settings, given, _answer()))
    assert _problems(settings, _given(must_start=["P005"]), _answer()) == []


def test_a_long_talk_is_joined_into_blocks_of_one_speaker(settings):
    parts = [
        _part(n + 1, f"Line {n}.", n * 5.0, 5.0, "Vikram" if (n // 10) % 2 == 0 else "Asha")
        for n in range(80)
    ]
    small = PickSectionsSettings(rules="chapters", most_parts=50, to=None)
    blocks = blocks_of(parts, small)
    assert len(blocks) < 50 and blocks[0]["ids"][0] == "P001"
    assert sum(len(each["ids"]) for each in blocks) == 80
    assert blocks[0]["seconds"] >= 20 and blocks[0]["speaker"] == "Vikram"
    assert len(blocks_of(parts, settings)) == 80
    result, _ = read_answer(
        small,
        {"parts": parts, "names": []},
        _answer((blocks[0]["id"], "A"), (blocks[3]["id"], "B"), (blocks[7]["id"], "C")),
    )
    assert result["sections"][0]["last"] == blocks[2]["ids"][-1]


def test_the_settings_refuse_a_wrong_value():
    for bad in (
        {"rules": "nowhere"},
        {"rules": "chapters", "title_most_chars": 0},
        {"rules": "chapters", "least_sections": 9, "most_sections": 3},
        {"rules": "chapters", "most_parts": 10},
        {"rules": "chapters", "colour": "red"},
    ):
        with pytest.raises((ValidationError, ValueError)):
            ABILITY.check_settings(PickSectionsSettings(**bad, to=None))


def test_the_exam_cases_are_twenty_and_every_perfect_answer_is_right():
    assert [each["id"] for each in CASES] == [f"ch{number:02d}" for number in range(1, 21)]
    for case in CASES:
        result = ABILITY.perfect(case)
        mark = ABILITY.grade(case, result)
        assert mark.right, f"{case['id']}: {mark.why}"
        assert not mark.dangerous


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
                    context, settings or PickSectionsSettings(rules="chapters"), given
                ),
                title="Check",
                input={},
            )
        return asked.found

    return go


def test_one_correction_round_with_the_stand_in_model(ask):
    wrong = _titled("Plan for 7 days")
    result = ask(_given(), [wrong, _answer()])
    assert result["problems"] == [] and result["by_model"] and len(result["sections"]) == 3
    stuck = ask(_given(), [wrong, wrong])
    assert any("says 7" in each for each in stuck["problems"])
