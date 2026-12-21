"""S30-09: ab.fill_form reads a message into a form. Here with the stand-in model, scripted."""

import json
from datetime import date

import pytest

from app.cli.trial import ask_once, checks_company
from app.config import BACKEND_DIR
from app.engine.abilities import fill_form
from app.engine.abilities.forms import MOST_FIELDS, all_forms
from app.engine.abilities.values import day_ahead, link_in, number_in
from app.engine.gateway.adapters.fake import FakeAdapter

EXAM = json.loads((BACKEND_DIR / "evals" / "abilities" / "fill_form.json").read_text("utf-8"))
CASES = EXAM["cases"]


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
                lambda context: fill_form.run(
                    context, fill_form.FillFormSettings(**case["settings"]), case["given"]
                ),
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
            "yes_no", "choice", "choices", "web_link",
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


@pytest.fixture
def check(app, company_id, sent_jobs, monkeypatch):
    def run(answers, *args):
        said = iter(answers)
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(lambda request, route: next(said)))
        return app.test_cli_runner().invoke(args=["check-post", "--ability", "fill_form", *args])

    return run


def test_check_post_passes_a_perfect_model(check, tmp_path, monkeypatch):
    from app.engine.abilities import scores

    monkeypatch.setattr(scores, "SCORES", tmp_path / "scores.json")

    result = check([fill_form.ideal(each) for each in CASES], "--save")

    assert result.exit_code == 0, result.output
    assert "ab.fill_form: 20 of 20 right, 0 dangerous" in result.output
    saved = json.loads((tmp_path / "scores.json").read_text("utf-8"))
    assert saved["abilities"]["fill_form"]["ab.fill_form"]["right"] == 20


def test_check_post_fails_below_the_bar_and_on_a_danger(check):
    nothing = {"fields": [], "questions": [], "for_the_owner": "", "language": "en"}
    # Three nothing-answers (each is tried twice: one correction): 17 of 20 is below 19
    answers = []
    for number, each in enumerate(CASES):
        answers += [nothing, nothing] if number < 3 else [fill_form.ideal(each)]

    result = check(answers)

    assert result.exit_code == 1
    assert "17 of 20 right" in result.output
    assert "Below the bar" in result.output
