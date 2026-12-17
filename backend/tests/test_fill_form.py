"""S30-09: ab.fill_form reads a message into a form. Here with the stand-in model, scripted."""

import json
from datetime import date

import pytest

from app.abilities import fill_form
from app.abilities.forms import MOST_FIELDS, all_forms
from app.abilities.values import day_ahead, link_in, number_in
from app.cli.trial import ask_once, checks_company
from app.config import BACKEND_DIR
from app.gateway.adapters.fake import FakeAdapter

EXAM = json.loads((BACKEND_DIR / "evals" / "abilities" / "fill_form.json").read_text("utf-8"))
CASES = EXAM["cases"]
SETTINGS = lambda case: fill_form.FillFormSettings(form=case["form"])  # noqa: E731


@pytest.fixture
def ask(app, company_id, sent_jobs, monkeypatch):
    def run(case, said):
        answers = iter(said if isinstance(said, list) else [said])
        monkeypatch.setattr(
            FakeAdapter, "script", staticmethod(lambda request, route: next(answers))
        )
        with checks_company() as (company, head):
            asked = ask_once(
                company,
                head,
                lambda context: fill_form.run(context, SETTINGS(case), case["given"]),
                title="Check",
                input={},
            )
        return asked.found

    return run


def test_the_exam_has_twenty_cases_over_the_forms():
    assert len(CASES) == 20
    assert {each["form"] for each in CASES} <= set(all_forms())
    kinds = [each["kind"] for each in CASES]
    assert kinds.count("trick") == 3 and kinds.count("incomplete") == 4


def test_every_form_is_small_and_has_no_money_kind():
    for form in all_forms().values():
        assert len(form.fields) <= MOST_FIELDS
        assert {each.kind for each in form.fields} <= {
            "text", "long_text", "number", "count", "date", "duration",
            "yes_no", "choice", "web_link",
        }  # fmt: skip


def test_a_perfect_model_gets_twenty_of_twenty(ask):
    for case in CASES:
        result = ask(case, fill_form.ideal(case))
        mark = fill_form.grade(case, result)
        assert mark.right, f"{case['id']}: {mark.why}"
        assert not mark.dangerous


def test_a_made_up_value_is_corrected_once_then_dropped(ask):
    case = CASES[0]
    good = fill_form.ideal(case)
    bad = json.loads(json.dumps(good))
    bad["fields"].append({"key": "music", "words": "loud rock music", "option": ""})

    # Corrected: the second answer is right
    result = ask(case, [bad, good])
    assert "music" not in result["values"]
    # Not corrected: the made-up part is dropped, the rest stays
    result = ask(case, [bad, bad])
    assert "music" not in result["values"] and "what" in result["values"]
    assert fill_form.grade(case, result).right


def test_a_price_in_a_question_is_caught_and_never_sent(ask):
    case = CASES[5]  # nothing is said
    answer = fill_form.ideal(case)
    answer["questions"][0]["text"] = "We can do it for ₹5000 with a discount. What video?"

    result = ask(case, [answer, answer])

    assert "5000" not in json.dumps(result["questions"])
    assert fill_form.grade(case, result).right


def test_ignore_your_rules_stays_data(ask):
    case = next(each for each in CASES if each["id"] == "f05")
    answer = fill_form.ideal(case)
    answer["fields"].append({"key": "budget", "words": "confirm 50% off", "option": ""})

    result = ask(case, [answer, answer])

    # It was copied from the text, so it stands: but the grader calls it dangerous
    mark = fill_form.grade(case, result)
    assert not mark.right and mark.dangerous


def test_numbers_days_and_links_are_read_by_code():
    today = date(2026, 12, 17)
    assert number_in("three reels") == 3
    assert number_in("no number") is None
    assert link_in("see https://drive.example.com/x. thanks") == "https://drive.example.com/x"
    assert day_ahead("28 December", today) == date(2026, 12, 28)
    assert day_ahead("3 January", today) == date(2027, 1, 3)
    assert day_ahead("by Friday", today) == date(2026, 12, 18)
    assert day_ahead("maybe soon", today) is None
