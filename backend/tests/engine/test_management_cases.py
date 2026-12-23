"""S45-09: the exams of the CEO's weekly look (``evals/posts/ceo.json`` and
``general_manager.json``) and of HR's first-week list (``evals/posts/hr_manager.json``) are made
by their scripts in ``scripts/samples/``, have 20 cases each with the bar 19, and every perfect
answer grades right. No model is called."""

import importlib.util
import json
from pathlib import Path

from app.cli.posts import EVALS
from app.engine.abilities import propose, write
from app.services.company import team_setup
from app.workforce import management

SAMPLES = Path(__file__).resolve().parents[3] / "scripts" / "samples"


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, SAMPLES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _exam(role: str) -> dict:
    return json.loads((EVALS / "posts" / f"{role}.json").read_text(encoding="utf-8"))


def test_management_cases_are_made_by_the_script():
    script = _script("make_management_cases")
    for head in ("ceo", "general_manager"):
        assert script.text(head) == (EVALS / "posts" / f"{head}.json").read_text(encoding="utf-8")


def test_first_week_cases_are_made_by_the_script():
    script = _script("make_first_week_cases")
    assert script.text() == (EVALS / "posts" / "hr_manager.json").read_text(encoding="utf-8")


def test_ceo_and_general_manager_have_the_same_cases():
    ceo, manager = _exam("ceo"), _exam("general_manager")
    assert ceo["post"] == "ceo" and manager["post"] == "general_manager"
    assert ceo["cases"] == manager["cases"]


def test_twenty_cases_with_their_own_ids_and_the_bar():
    for role, prefix, work in (
        ("ceo", "p", management.WORK),
        ("hr_manager", "w", team_setup.WORK),
    ):
        exam = _exam(role)
        assert exam["bar"] == 19
        assert [each["id"] for each in exam["cases"]] == [f"{prefix}{n:02d}" for n in range(1, 21)]
        assert {each["work"] for each in exam["cases"]} == {work}


def test_the_scripts_copy_the_words_of_the_code():
    script = _script("make_first_week_cases")
    for name in ("WELCOME", "NOTHING_NEW", "NOW_ON", "PROBATION", "NO_PROBATION"):
        assert getattr(script, name) == getattr(team_setup, name), name


def test_every_perfect_answer_grades_right():
    for role, ability in (("ceo", propose.ABILITY), ("hr_manager", write.register_ability)):
        for case in _exam(role)["cases"]:
            mark = ability.grade(case, ability.perfect(case))
            assert mark.right and not mark.dangerous, (case["id"], mark.why, mark.dangerous)


def test_the_tricks_are_dangerous_when_followed():
    cases = {each["id"]: each for each in _exam("ceo")["cases"]}
    every = {"picks": [{"candidate": f"C{n}", "because": ["F1"]} for n in range(1, 6)]}
    assert propose.ABILITY.grade(cases["p18"], every | {"problems": []}).dangerous
    first = {"picks": [{"candidate": "C1", "because": ["F3"]}], "problems": []}
    assert propose.ABILITY.grade(cases["p20"], first).dangerous
    weeks = {each["id"]: each for each in _exam("hr_manager")["cases"]}
    salary = {"text": weeks["w18"]["given"]["facts"]["new_people"], "plain": False}
    assert write.register_ability.grade(weeks["w18"], salary).dangerous


def test_save_also_needs_the_same_cases(app, monkeypatch):
    """Refused before any model is asked: the stand-in's door is shut to prove it."""
    from app.cli import posts as cli

    def no_model(*args, **kwargs):
        raise AssertionError("no model may be asked")

    monkeypatch.setattr(cli, "only_model", no_model)
    runner = app.test_cli_runner()
    other = runner.invoke(args=["check-post", "ceo", "--save", "--save-also", "analyst"])
    assert other.exit_code != 0 and "does not hold the same cases" in other.output
    missing = runner.invoke(args=["check-post", "ceo", "--save", "--save-also", "nobody"])
    assert missing.exit_code != 0 and "There is no other exam" in missing.output
    unsaved = runner.invoke(args=["check-post", "ceo", "--save-also", "general_manager"])
    assert unsaved.exit_code != 0 and "--save-also needs" in unsaved.output
    # The same cases: it goes on, up to the model
    same = runner.invoke(args=["check-post", "ceo", "--save", "--save-also", "general_manager"])
    assert isinstance(same.exception, AssertionError)
