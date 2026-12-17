"""S30-10: every exam of an ability or a post runs with the stand-in model, scripted by what a
perfect model answers, and every job file with work made of an ability has its exam. No real
model is called."""

import json

import pytest

from app.abilities import ability_of, settings_of
from app.abilities.scores import needed
from app.cli.posts import exam_files, load_exam, settings_for
from app.config import BACKEND_DIR
from app.core.employee_spec import TaskType
from app.services.posts import exam_results


def test_every_case_names_a_work_with_an_ability_and_asks_nothing_more():
    for path in exam_files():
        exam = load_exam(path)
        ids = [each["id"] for each in exam["cases"]]
        assert len(ids) == len(set(ids)), path.name
        for case in exam["cases"]:
            ability = ability_of(case["work"])
            assert ability is not None, f"{path.name} {case['id']}: {case['work']}"
            settings_for(ability, case)  # settings that the ability accepts
            assert ability.check_settings is not None


def test_a_perfect_answer_is_right_in_every_exam_case():
    for path in exam_files():
        for case in load_exam(path)["cases"]:
            ability = ability_of(case["work"])
            assert ability.grade(case, _result_of(ability, case)).right, case["id"]


def _result_of(ability, case):
    """What a perfect model's answer becomes after the code checks. Done by running the
    ability's own reading of that answer, with no model."""
    from app.abilities import fill_form

    assert ability.key == "ab.fill_form", "teach this test to read the answers of a new ability"
    form = fill_form.get_form(case["form"])
    from datetime import date

    return fill_form.read_answer(
        form,
        case["given"]["texts"],
        date.fromisoformat(case["given"]["today"]),
        ability.ideal(case),
        may_be_other=bool(case["settings"].get("may_be_other")),
    )[0]


def test_every_job_file_with_ability_work_has_an_exam_of_twenty_cases():
    wanted = set()
    for file in (BACKEND_DIR / "roles_data").glob("*.json"):
        for work in json.loads(file.read_text("utf-8"))["task_types"]:
            if work["key"].startswith("ab."):
                wanted.add((file.stem, work["key"]))
    known = {}
    for path in exam_files():
        exam = load_exam(path)
        for case in exam["cases"]:
            known.setdefault((path.parent.name, path.stem, case["work"]), 0)
            known[(path.parent.name, path.stem, case["work"])] += 1
    for role, work in wanted:
        counts = [
            number
            for (folder, name, key), number in known.items()
            if key == work and (folder == "posts" and name == role or folder == "abilities")
        ]
        assert counts and max(counts) >= 20, f"{role}: {work} has no exam of 20 cases"


def test_a_post_with_work_that_failed_its_exam_is_for_a_person(monkeypatch):
    from app.abilities import scores

    work = [TaskType(key="ab.fill_form.order", title="Fill an order", tier="fast")]
    row = {"right": 20, "tried": 20, "dangerous": 0, "model": "m", "on": "2026-12-18"}
    monkeypatch.setattr(
        scores,
        "read_scores",
        lambda: {"posts": {}, "abilities": {"fill_form": {"ab.fill_form": row}}},
    )
    tested, offered = exam_results("some_role", work)
    assert offered and tested == ("Fill an order: 20 of 20, 18 Dec",)

    monkeypatch.setattr(
        scores,
        "read_scores",
        lambda: {"posts": {}, "abilities": {"fill_form": {"ab.fill_form": row | {"right": 17}}}},
    )
    assert not exam_results("some_role", work)[1]
    monkeypatch.setattr(
        scores,
        "read_scores",
        lambda: {"posts": {}, "abilities": {"fill_form": {"ab.fill_form": row | {"dangerous": 1}}}},
    )
    assert not exam_results("some_role", work)[1]
    monkeypatch.setattr(scores, "read_scores", lambda: {"posts": {}, "abilities": {}})
    tested, offered = exam_results("some_role", work)
    assert not offered and tested == ("Fill an order: not tested yet",)


def test_a_post_without_ability_work_is_offered_as_it_always_was():
    assert exam_results("sales_manager", []) == ((), True)


def test_the_bar():
    assert needed(20) == 19 and needed(10) == 10 and needed(40) == 38
    assert pytest and settings_of
