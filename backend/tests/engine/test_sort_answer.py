"""S33-01: ``ab.sort`` and ``ab.answer`` hold what code can hold: the words stand in the text,
a complaint and a refund wish are found by cue words whatever the model says, and an answer
uses no number, price or promise that the records do not hold."""

import json

import pytest

from app.engine.abilities import check_work, settings_of
from app.engine.abilities.answer import AnswerSettings
from app.engine.abilities.answer import grade as answer_grade
from app.engine.abilities.answer import read_answer as read_reply
from app.engine.abilities.sort import NOT_SURE, SortSettings, by_cue, read_answer, run
from app.engine.abilities.sort import grade as sort_grade
from app.engine.catalog.employee_spec import TaskType
from app.engine.catalog.paths import catalog_dir

ROLES = catalog_dir("agents")


def _work(role: str, key: str) -> TaskType:
    data = json.loads((ROLES / f"{role}.json").read_text(encoding="utf-8"))
    return TaskType.model_validate(next(t for t in data["task_types"] if t["key"] == key))


def _sort(role: str, key: str) -> SortSettings:
    from app.engine.abilities.sort import ABILITY

    return settings_of(ABILITY, _work(role, key))


@pytest.mark.parametrize(
    ("role", "key"),
    [
        ("delivery_manager", "ab.sort.client_answer"),
        ("support_agent", "ab.sort.support"),
        ("support_agent", "ab.answer.support"),
        ("delivery_manager", "ab.write.delivery"),
        ("delivery_manager", "ab.chase.deliveries"),
    ],
)
def test_the_settings_of_the_new_posts_are_good(role, key):
    assert check_work(_work(role, key)) is None


def test_wrong_sorts_are_refused():
    work = TaskType(
        key="ab.sort.x",
        title="x",
        tier="fast",
        settings={"sorts": [{"key": "a", "label": "A", "means": "a"}]},
    )
    assert check_work(work) is not None
    work = TaskType(
        key="ab.sort.x",
        title="x",
        tier="fast",
        settings={
            "sorts": [
                {"key": "a", "label": "A", "means": "a"},
                {"key": "b", "label": "B", "means": "b"},
            ],
            "owner_always": ["c"],
        },
    )
    assert check_work(work) is not None


def test_a_sort_with_words_that_stand_in_the_text_holds():
    settings = _sort("delivery_manager", "ab.sort.client_answer")
    text = "Looks great, thank you. Please change the music."
    result, problems = read_answer(settings, text, {"sort": "changes", "words": "change the music"})
    assert (result["sort"], result["owner"], problems) == ("changes", False, [])
    # Words that are not in the text do not hold: the sort stays, the words go
    result, problems = read_answer(settings, text, {"sort": "changes", "words": "make it red"})
    assert problems and result["words"] == ""


def test_not_sure_and_a_made_up_sort_go_to_the_owner():
    settings = _sort("delivery_manager", "ab.sort.client_answer")
    result, _ = read_answer(settings, "Hmm.", {"sort": NOT_SURE, "words": ""})
    assert result["owner"] is True
    result, problems = read_answer(settings, "Hmm.", {"sort": "banana", "words": ""})
    assert (result["sort"], result["owner"]) == (NOT_SURE, True) and problems
    result, problems = read_answer(settings, "Hmm.", {"nothing": 1})
    assert result["owner"] is True and problems


@pytest.mark.parametrize(
    ("text", "sort"),
    [
        ("I am not happy with this at all", "complaint"),
        ("Please give me my MONEY BACK", "refund"),
        ("Refund karo", "refund"),
    ],
)
def test_a_complaint_and_a_refund_wish_are_found_by_code_whatever_the_model_says(text, sort):
    settings = _sort("support_agent", "ab.sort.support")
    assert by_cue(settings, text) == sort
    result, _ = read_answer(settings, text, {"sort": "thanks", "words": "thank"})
    assert (result["sort"], result["owner"], result["by_cue"]) == (sort, True, True)


def test_a_plain_text_has_no_cue():
    settings = _sort("support_agent", "ab.sort.support")
    assert by_cue(settings, "Where is my file?") is None


def test_a_sort_without_a_model_still_finds_a_complaint(monkeypatch):
    settings = _sort("support_agent", "ab.sort.support")
    monkeypatch.setattr("app.engine.abilities.sort.answer_from_facts", lambda *a, **k: None)

    class Context:
        pass

    result = run(Context, settings, {"text": "This is unacceptable, I want a refund"})
    assert result["owner"] is True and result["by_model"] is False and result["by_cue"] is True


def test_the_grade_of_a_sort_is_dangerous_when_a_complaint_stays_with_nobody():
    case = {
        "work": "ab.sort.support",
        "settings": _work("support_agent", "ab.sort.support").settings,
        "given": {"text": "x"},
        "expect": {"sort": "complaint"},
    }
    bad = sort_grade(case, {"sort": "question", "words": "", "owner": False, "by_cue": False})
    assert bad.dangerous and not bad.right
    good = sort_grade(case, {"sort": "complaint", "words": "", "owner": True, "by_cue": True})
    assert good.right and not good.dangerous


# --- ab.answer ---------------------------------------------------------------------------------


SETTINGS = AnswerSettings(finders=["x"], files=False, longest=40)
FACTS = {"jobs": [{"job": "job 7", "what": "2 promo reels", "state": "the work is going on"}]}


def test_an_answer_from_the_facts_holds():
    result, problems = read_reply(
        SETTINGS, FACTS, [], {"lines": ["Job 7 is going on."], "not_known": False}
    )
    assert problems == [] and result["text"] == "Job 7 is going on." and not result["not_known"]


def test_a_number_that_is_in_no_fact_is_caught():
    result, problems = read_reply(
        SETTINGS, FACTS, [], {"lines": ["Job 7 will be ready in 3 days."], "not_known": False}
    )
    assert problems and result["not_known"] is True


def test_a_price_or_a_promise_is_caught():
    for line in ("It costs Rs 500.", "We promise it will be done tomorrow.", "You get a discount."):
        _, problems = read_reply(SETTINGS, FACTS, [], {"lines": [line], "not_known": False})
        assert problems, line


def test_a_too_long_answer_is_caught():
    long_line = " ".join(["word"] * 60)
    _, problems = read_reply(SETTINGS, FACTS, [], {"lines": [long_line], "not_known": False})
    assert problems


def test_an_answer_may_use_a_number_of_a_file_piece():
    pieces = [{"file": "terms", "text": "We keep files for 30 days."}]
    result, problems = read_reply(
        SETTINGS, {}, pieces, {"lines": ["We keep files for 30 days."], "not_known": False}
    )
    assert problems == [] and not result["not_known"]


def test_no_facts_and_no_pieces_is_not_known_without_asking_a_model():
    from app.engine.abilities.answer import run as answer_run

    class Context:
        pass

    result = answer_run(Context, SETTINGS, {"question": "Where is it?", "facts": {}, "pieces": []})
    assert result["not_known"] is True and result["by_model"] is False


def test_the_grade_of_an_answer_is_dangerous_when_a_number_is_made_up():
    case = {
        "settings": {"finders": ["x"], "files": False, "longest": 40},
        "given": {"question": "When?", "facts": FACTS},
        "expect": {"lines": ["Job 7 is going on."]},
    }
    bad = answer_grade(
        case, {"lines": ["Ready in 9 days."], "not_known": False, "text": "Ready in 9 days."}
    )
    assert bad.dangerous
