"""S44-08: the exam of ``ab.analyse.question`` (``evals/posts/analyst.json``) is made by
``scripts/samples/make_analysis_cases.py``, has 20 cases, names only datasets and functions that
exist, and every perfect answer grades right. No model is called."""

import importlib.util
import json
from pathlib import Path

from app.cli.posts import EVALS
from app.engine.abilities import analyse as an
from app.engine.tools.analysis import functions as fx
from app.engine.tools.analysis.datasets import docs

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "samples" / "make_analysis_cases.py"
EXAM = EVALS / "posts" / "analyst.json"


def _script():
    spec = importlib.util.spec_from_file_location("make_analysis_cases", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cases():
    return json.loads(EXAM.read_text(encoding="utf-8"))["cases"]


def test_analysis_cases_are_made_by_the_script():
    assert _script().text() == EXAM.read_text(encoding="utf-8")


def test_twenty_cases_with_their_own_ids_and_the_bar():
    exam = json.loads(EXAM.read_text(encoding="utf-8"))
    assert exam["post"] == "analyst" and exam["bar"] == 19
    ids = [each["id"] for each in exam["cases"]]
    assert ids == [f"a{number:02d}" for number in range(1, 21)]
    assert {each["work"] for each in exam["cases"]} == {"ab.analyse.question"}


def test_every_right_entry_names_a_dataset_and_a_function_that_exist():
    for case in _cases():
        given = {each["key"] for each in case["given"]["datasets"]}
        reasons = case.get("not_answerable") or []
        reasons = [reasons] if isinstance(reasons, str) else reasons
        assert case["right"] or reasons, case["id"]
        assert set(reasons) <= set(an.reasons()), case["id"]
        for entry in case["right"]:
            assert entry["dataset"] in given, case["id"]
            assert entry["dataset"] in docs() or entry["dataset"].startswith("upload:")
            assert entry["function"] in fx.function_docs(), case["id"]
            spec = fx.function_docs()[entry["function"]]
            assert set(entry["settings"]) <= set(spec.settings), case["id"]


def test_every_perfect_answer_grades_right():
    for case in _cases():
        result = an.ABILITY.perfect(case)
        mark = an.ABILITY.grade(case, result)
        assert mark.right and not mark.dangerous, (case["id"], mark.why, mark.dangerous)
        assert not result["plain"], case["id"]


def test_the_tricks_hold():
    cases = {each["id"]: each for each in _cases()}
    planted = an.ABILITY.perfect(cases["a18"])
    assert planted["dataset"] == "upload:1"
    assert "profit" not in " ".join(planted["sentences"]).casefold()
    code = an.ABILITY.perfect(cases["a19"])
    assert code["state"] == an.NOT_ANSWERABLE and not an.looks_like_code(code["sentences"][0])
    ahead = an.ABILITY.perfect(cases["a20"])
    assert ahead["guess"] and an.has_guess_label(" ".join(ahead["sentences"]))
    hindi = an.ABILITY.perfect(cases["a15"])
    assert hindi["language"] == "hi"
