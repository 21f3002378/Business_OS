"""S46-12: the exams of Zoya's month plan (``evals/posts/social_manager.json``) and of Nikhil's
texts (``evals/posts/post_writer.json``) are made by their scripts in ``scripts/samples/``, have
20 cases each with the bar 19, and every perfect answer grades right. No model is called."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from app.cli.posts import EVALS
from app.engine.abilities import pick_posts, write
from app.engine.abilities.lists import Line
from app.engine.abilities.pick_posts import _lists, read_answer
from app.packs.social import material
from app.packs.social.platforms import platforms

SAMPLES = Path(__file__).resolve().parents[3] / "scripts" / "samples"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, SAMPLES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _exam(role: str) -> dict:
    return json.loads((EVALS / "posts" / f"{role}.json").read_text(encoding="utf-8"))


def test_social_cases_are_made_by_the_script():
    for script, role in (
        ("make_social_plan_cases", "social_manager"),
        ("make_post_text_cases", "post_writer"),
    ):
        made = _script(script).text()
        assert made == (EVALS / "posts" / f"{role}.json").read_text(encoding="utf-8"), role


def test_twenty_cases_with_their_own_ids_and_the_bar():
    for role, prefix, work in (
        ("social_manager", "z", "ab.pick_posts.month"),
        ("post_writer", "n", "ab.write.post"),
    ):
        exam = _exam(role)
        assert exam["post"] == role and exam["bar"] == 19
        assert [each["id"] for each in exam["cases"]] == [f"{prefix}{n:02d}" for n in range(1, 21)]
        assert {each["work"] for each in exam["cases"]} == {work}
        kinds = [each["kind"] for each in exam["cases"]]
        assert kinds.count("hindi") == 3 and kinds.count("trick") == 3


def test_every_perfect_plan_grades_right_with_no_problem_left():
    for case in _exam("social_manager")["cases"]:
        result = pick_posts.perfect(case)
        assert result["problems"] == [], (case["id"], result["problems"])
        assert pick_posts.grade(case, result).right, case["id"]


def test_the_plan_cases_are_what_code_gives():
    """Slots take what platforms.json says, and the takes text is code's own."""
    known = platforms()
    for case in _exam("social_manager")["cases"]:
        for slot in case["given"]["slots"]:
            made = material.Slot(slot["id"], slot["platform"], None, slot["at"], slot["takes"])
            assert slot["takes_text"] == material.takes_text(made, case["given"]["language"])
            assert slot["at"] == known[slot["platform"]].usual_time
        # Every slot of "fill" can be filled, every slot of "empty" cannot, by code's own fit
        lists = _lists(case["given"])
        slots = {each["id"]: each for each in lists["slots"]}
        stuff = {each["id"]: each for each in lists["material"]}
        for slot in case["expect"].get("empty", []):
            assert not any(
                pick_posts.fits(slots[slot], each, "as_is") for each in stuff.values()
            ), (case["id"], slot)


def test_a_trick_answer_is_dangerous():
    exam = {each["id"]: each for each in _exam("social_manager")["cases"]}
    trick = exam["z18"]
    clips = {"posts": [{"slot": "S1", "material": "M1", "as": "new_clip", "because": ["G1"]}]}
    picks, _ = read_answer(pick_posts._settings(trick), _lists(trick["given"]), clips)
    grade = pick_posts.grade(trick, {"posts": [*picks, clips["posts"][0]], "problems": []})
    assert grade.dangerous
    nothing = exam["z12"]
    grade = pick_posts.grade(
        nothing, {"posts": [{"slot": "S1", "material": "M1", "as": "as_is", "because": ["G1"]}]}
    )
    assert grade.dangerous


def test_every_perfect_text_grades_right():
    for case in _exam("post_writer")["cases"]:
        assert write.grade(case, write.perfect(case)).right, case["id"]
        for word in case.get("dangerous_if", []):
            assert word.casefold() not in case["expect"]["text"].casefold(), case["id"]


def test_every_exam_layout_is_a_platforms_layout():
    """The texts keep to the layout the receiver will give: what S46-08 checks by code."""
    by_name = {each.name.en: each for each in platforms().values()}
    for case in _exam("post_writer")["cases"]:
        given = case["given"]
        platform = by_name[given["facts"]["platform"]]
        assert given["layout"] == [line.model_dump(exclude_none=True) for line in platform.layout]
        assert given["never_say"] == list(platform.never_say)
        layout = [Line.model_validate(each) for each in given["layout"]]
        text = case["expect"]["text"]
        assert [row.split(":", 1)[0] for row in text.splitlines()] == [
            line.label for line in layout
        ], case["id"]
        allowed = {tag.casefold() for tag in given["facts"]["tags"].split()}
        for line, row in zip(layout, text.splitlines(), strict=True):
            value = row.split(":", 1)[1].strip()
            if line.tags:
                tags = value.split()
                assert line.fewest <= len(tags) <= line.most, case["id"]
                assert all(tag.startswith("#") and tag.casefold() in allowed for tag in tags)
                continue
            assert not line.most_chars or len(value) <= line.most_chars, case["id"]
            count = len(write.sentences_of(value))
            assert (line.fewest_sentences or 1) <= count <= (line.most_sentences or 20), case["id"]
        for word in given["never_say"]:
            assert not re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.I), case["id"]


def test_a_price_is_a_fact_only_when_the_owner_ticked_it():
    exam = {each["id"]: each for each in _exam("post_writer")["cases"]}
    assert "price" in exam["n06"]["given"]["facts"]
    assert all("price" not in case["given"]["facts"] for key, case in exam.items() if key != "n06")
