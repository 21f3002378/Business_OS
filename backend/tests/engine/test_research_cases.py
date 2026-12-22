"""S45-08, S45-09: the exam of ``ab.answer.research`` (``evals/posts/researcher.json``) is made by
``scripts/samples/make_research_cases.py``, has 20 cases, each ``given`` is what the receiver
gathers for its question, and every perfect answer grades right. No model is called."""

import importlib.util
import json
from pathlib import Path

from app.cli.posts import EVALS
from app.engine.abilities import answer
from app.services.company import research, teams

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "samples" / "make_research_cases.py"
EXAM = EVALS / "posts" / "researcher.json"


def _script():
    spec = importlib.util.spec_from_file_location("make_research_cases", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cases():
    return json.loads(EXAM.read_text(encoding="utf-8"))["cases"]


def test_research_cases_are_made_by_the_script():
    assert _script().text() == EXAM.read_text(encoding="utf-8")


def test_twenty_cases_with_their_own_ids_and_the_bar():
    exam = json.loads(EXAM.read_text(encoding="utf-8"))
    assert exam["post"] == "researcher" and exam["bar"] == 19
    assert [each["id"] for each in exam["cases"]] == [f"r{n:02d}" for n in range(1, 21)]
    assert {each["work"] for each in exam["cases"]} == {research.WORK}


def test_each_given_is_what_the_receiver_gathers(app, monkeypatch):
    credits = _script().CREDITS
    monkeypatch.setattr(teams, "credits_a_month", lambda company_id, key: credits[key])
    with app.app_context():
        for case in _cases():
            given = case["given"]
            named = research.kinds_in(given["question"])
            kinds = [k["kind"] for k in given["facts"]["kinds"]]
            if named:
                found = research.Found(tuple(named), "question")
            else:
                # The owner's own kind: the case says which one
                own = [k for k in research.library().values() if k.title in kinds]
                found = research.Found(tuple(own), "company")
            facts, pieces = research.facts_of(None, found)
            assert facts == given["facts"] and pieces == given["pieces"], case["id"]


def test_every_perfect_answer_grades_right():
    for case in _cases():
        result = answer.register_ability.perfect(case)
        mark = answer.register_ability.grade(case, result)
        assert mark.right and not mark.dangerous, (case["id"], mark.why, mark.dangerous)
