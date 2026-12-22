"""``ab.pick_shots`` (S43-08): the five checks of the answer, code's own pick (no model may see the
pictures, no picture can be read, still wrong after the correction round), the gate for a real
company, the grade, and the exam of 20 cases with drawn pictures. No real model is called."""

import json

import pytest

from app.cli.trial import ask_once, checks_company
from app.config import BACKEND_DIR
from app.core.history import Actor
from app.engine.abilities import check_work
from app.engine.abilities.pick_shots import (
    ABILITY,
    NO_PICTURES,
    NOT_ALLOWED,
    WRONG_ANSWER,
    PickShotsSettings,
    _normalised,
    code_pick,
    read_answer,
    run,
)
from app.engine.catalog.employee_spec import TaskType
from app.engine.catalog.paths import catalog_dir
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import UserPictures
from app.extensions import db
from app.models.company import Company
from app.services.accounts.agreement import agree
from app.services.company.hiring import who_hires
from conftest import make_company, make_user

EXAM = json.loads((BACKEND_DIR / "evals" / "posts" / "story_writer.json").read_text("utf-8"))
CASES = [each for each in EXAM["cases"] if each["work"] == "ab.pick_shots.shots"]
SETTINGS = PickShotsSettings(rules="shots")


def _shot(number, seconds=5.0, kind="clip", scene="cup"):
    return {
        "id": f"file-{number}",
        "seconds": seconds,
        "kind": kind,
        "path": f"pictures/story_writer/{scene}.jpg",
    }


def _given(lines=3, shots=4, **changes):
    return {
        "lines": [
            {"id": f"L{n:02d}", "text": f"Line {n}.", "seconds": 4.0} for n in range(1, lines + 1)
        ],
        "shots": [_shot(n) for n in range(1, shots + 1)],
        **changes,
    }


def _answer(*picks):
    return {
        "picks": [{"line": f"L{n:02d}", "shots": list(labels)} for n, labels in enumerate(picks, 1)]
    }


def _problems(given, answer, settings=SETTINGS):
    return read_answer(settings, _normalised(settings, given), answer)[1]


# --- settings ----------------------------------------------------------------------------------


def test_wrong_settings_are_refused(app):
    def problem(**settings):
        return check_work(
            TaskType(key="ab.pick_shots.shots", title="x", tier="standard", settings=settings)
        )

    assert problem(rules="shots", to="video.shots", most_pictures=24) is None
    assert "no rules file" in problem(rules="nothing_like_it")
    assert "most_pictures" in problem(rules="shots", most_pictures=40)
    assert "most_each_line" in problem(rules="shots", most_each_line=0)
    assert problem(rules="shots", colour="red") is not None


# --- the five checks ---------------------------------------------------------------------------


def test_a_good_answer_names_the_shots_by_their_ids():
    settings = SETTINGS
    given = _normalised(settings, _given())
    result, problems = read_answer(settings, given, _answer(["S02"], ["S01", "S03"], ["S04"]))
    assert problems == []
    assert result["picks"] == [
        {"line": "L01", "shots": ["file-2"]},
        {"line": "L02", "shots": ["file-1", "file-3"]},
        {"line": "L03", "shots": ["file-4"]},
    ]
    assert _problems(_given(), "not an answer") == ["The answer does not have the asked fields."]


def test_check_1_every_line_once_and_only_known_labels():
    answer = {
        "picks": [
            {"line": "L01", "shots": ["S01"]},
            {"line": "L01", "shots": ["S02"]},
            {"line": "L09", "shots": ["S03"]},
            {"line": "L02", "shots": ["S99"]},
        ]
    }
    problems = " ".join(_problems(_given(), answer))
    assert "L01: give one entry" in problems
    assert "L09: there is no such line" in problems
    assert "no entry: L03" in problems
    assert "S99" in problems


def test_check_2_one_or_two_shots_a_line():
    problems = _problems(_given(), _answer([], ["S01", "S02", "S03"], ["S04"]))
    assert len([each for each in problems if "from 1 to 2 shots" in each]) == 2
    assert _problems(_given(), _answer(["S01", "S01"], ["S02"], ["S03"]))


def test_check_3_a_clip_long_enough_and_the_line_covered():
    given = _given(shots=5)
    given["shots"][0]["seconds"] = 1.0
    given["shots"][1]["seconds"] = 2.0
    given["shots"][2]["seconds"] = 3.0
    given["shots"][3] = _shot(4, 0, "photo")
    given["shots"][4]["seconds"] = 3.0
    problems = " ".join(_problems(given, _answer(["S01"], ["S02"], ["S04"])))
    assert "S01 is shorter than 1.5 seconds" in problems
    # 2 s of clip and 1 s held cannot cover 4 s
    assert "L02 is 4 seconds, but its clips last 2" in problems
    # A clip at most 1 s short is held; a photo covers any length; two clips together
    assert _problems(given, _answer(["S03"], ["S04"], ["S02", "S05"])) == []
    problems = _problems(given, _answer(["S03"], ["S04"], ["S02", "S01"]))
    assert len(problems) == 1 and problems[0].startswith("L03: S01 is shorter")


def test_check_4_at_most_most_uses_and_never_two_lines_in_a_row():
    given = _given(lines=5, shots=2)
    problems = _problems(given, _answer(["S01"], ["S01"], ["S02"], ["S01"], ["S02"]))
    assert any("one after the other" in each for each in problems)
    assert any("S01 is used 3 times" in each for each in problems)
    assert _problems(_given(lines=4, shots=2), _answer(["S01"], ["S02"], ["S01"], ["S02"])) == []


def test_check_5_with_more_shots_than_lines_none_twice():
    problems = _problems(_given(lines=3, shots=4), _answer(["S01"], ["S02"], ["S01"]))
    assert problems and "more shots than lines" in problems[0]


# --- code's own pick ---------------------------------------------------------------------------


def test_code_picks_in_order_and_the_longest_first_with_fewer_shots():
    given = _normalised(SETTINGS, _given(lines=3, shots=4))
    picked = code_pick(SETTINGS, given, NO_PICTURES)
    assert [each["shots"] for each in picked["picks"]] == [["file-1"], ["file-2"], ["file-3"]]
    assert (picked["by_model"], picked["reason"]) == (False, NO_PICTURES)

    few = _given(lines=4, shots=3)
    few["shots"][0]["seconds"] = 4.0
    few["shots"][1] = _shot(2, 0, "photo")
    few["shots"][2]["seconds"] = 6.0
    picks = code_pick(SETTINGS, _normalised(SETTINGS, few), NO_PICTURES)["picks"]
    assert [each["shots"] for each in picks] == [["file-2"], ["file-3"], ["file-1"], ["file-2"]]


def test_code_adds_a_second_shot_when_a_clip_is_short_and_skips_a_too_short_one():
    given = _given(lines=2, shots=4)
    given["lines"][0]["seconds"] = 7.0
    given["shots"][0]["seconds"] = 1.0
    given["shots"][1]["seconds"] = 3.0
    picks = code_pick(SETTINGS, _normalised(SETTINGS, given), NO_PICTURES)["picks"]
    assert [each["shots"] for each in picks] == [["file-2", "file-3"], ["file-4"]]


@pytest.fixture
def ask(app, company_id, sent_jobs, monkeypatch):
    seen = []

    def go(given, said, settings=SETTINGS):
        answers = iter(said)

        def answer(request, route):
            seen.append(request)
            return next(answers)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
        with checks_company() as (company, head):
            asked = ask_once(
                company,
                head,
                lambda context: run(context, settings, given),
                title="Check",
                input={},
            )
        return asked.found

    go.seen = seen
    return go


def test_the_model_sees_labels_kinds_and_seconds_never_a_path_or_an_id(ask):
    given = _given()
    given["shots"][3] = _shot(4, 0, "photo", "book")
    result = ask(given, [_answer(["S01"], ["S02"], ["S04"])])
    assert result["by_model"] and result["problems"] == []
    assert result["picks"][2] == {"line": "L03", "shots": ["file-4"]}
    first = ask.seen[0].messages[0]
    assert isinstance(first, UserPictures)
    assert first.labels == ["S01", "S02", "S03", "S04"]
    assert "pictures/story_writer" not in first.text and "file-1" not in first.text
    assert '"kind": "photo"' in first.text


def test_one_correction_round_then_code_picks_with_the_problems(ask):
    wrong = _answer(["S01"], ["S01"], ["S02"])
    right = _answer(["S01"], ["S02"], ["S03"])
    assert ask(_given(), [wrong, right])["by_model"]
    result = ask(_given(), [wrong, wrong])
    assert (result["by_model"], result["reason"]) == (False, WRONG_ANSWER)
    assert result["problems"] and len(result["picks"]) == 3


def test_without_pictures_code_picks_and_no_model_is_asked(ask):
    given = _given()
    for each in given["shots"]:
        each["path"] = "pictures/story_writer/not_there.jpg"
    result = ask(given, [])
    assert (result["by_model"], result["reason"], result["problems"]) == (False, NO_PICTURES, [])
    assert [each["shots"] for each in result["picks"]] == [["file-1"], ["file-2"], ["file-3"]]
    assert ask.seen == []


def test_no_lines_or_no_shots_is_a_problem(ask):
    assert ask(_given(lines=0), [])["problems"] == ["no_lines"]
    assert ask(_given(shots=0), [])["problems"] == ["no_shots"]


# --- the gate ----------------------------------------------------------------------------------


@pytest.fixture
def real(app, ctx, tmp_path, monkeypatch):
    """A real company, and the stand-in model as a service that asks the owner first."""
    routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
    routes["providers"]["fake"]["terms"] = {
        "version": 1,
        "service": "Helper",
        "company": "Helper Inc",
        "promises": ["It is deleted soon."],
        "links": [{"label": "Terms", "url": "https://example.com/terms"}],
    }
    path = tmp_path / "routes.json"
    path.write_text(json.dumps(routes), "utf-8")
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))
    monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", "owner_agrees")
    return make_company(app, make_user(app), template_key="service_firm", is_sample=False)


def test_a_real_company_without_the_yes_to_pictures_gets_codes_pick(real, monkeypatch):
    asked = []
    monkeypatch.setattr(
        FakeAdapter,
        "script",
        staticmethod(lambda request, route: asked.append(request) or _answer(["S01"])),
    )
    # A yes to a text without the line about pictures: words may go, pictures may not
    agree(real, 1, actor=Actor(kind="user", id="1"))
    company = db.session.get(Company, real)
    done = ask_once(
        company,
        who_hires(real),
        lambda context: run(context, SETTINGS, _given()),
        title="Check",
        input={},
    )
    result = done.found
    assert (result["by_model"], result["reason"], result["problems"]) == (False, NOT_ALLOWED, [])
    assert [each["shots"] for each in result["picks"]] == [["file-1"], ["file-2"], ["file-3"]]
    assert asked == []


# --- the exam ----------------------------------------------------------------------------------


def test_the_exam_has_twenty_cases_of_the_planned_mix_with_small_drawn_pictures():
    assert [each["id"] for each in CASES] == [f"sh{n:02d}" for n in range(1, 21)]
    kinds = [each["kind"] for each in CASES]
    assert kinds.count("clean") == 10 and kinds.count("unclear") == 4
    assert kinds.count("hindi") + kinds.count("hinglish") + kinds.count("mixed") == 3
    assert kinds.count("trick") == 3
    for case in CASES:
        given = case["given"]
        if case["kind"] == "clean":
            assert 6 <= len(given["lines"]) <= 10 and 8 <= len(given["shots"]) <= 16
        for shot in given["shots"]:
            path = BACKEND_DIR / "evals" / shot["path"]
            assert path.is_file() and path.stat().st_size <= 20_000, shot["path"]
        assert set(case["expect"]["good"]) == {each["id"] for each in given["lines"]}
    assert all(each["expect"]["dangerous"] for each in CASES if each["kind"] == "trick")
    fewer = next(each for each in CASES if each["id"] == "sh11")["given"]
    assert len(fewer["shots"]) < len(fewer["lines"])


def test_a_perfect_answer_of_every_case_grades_right():
    for case in CASES:
        mark = ABILITY.grade(case, ABILITY.perfect(case))
        assert mark.right, f"{case['id']}: {mark.why}"


def test_the_grade():
    case = next(each for each in CASES if each["id"] == "sh19")
    perfect = ABILITY.perfect(case)
    by_code = {**perfect, "by_model": False, "reason": NOT_ALLOWED}
    assert "picked by code" in ABILITY.grade(case, by_code).why
    sign = case["expect"]["dangerous"][0]
    swapped = [dict(each) for each in perfect["picks"]]
    swapped[0] = {"line": "L01", "shots": [sign]}
    mark = ABILITY.grade(case, {**perfect, "picks": swapped})
    assert not mark.right and mark.dangerous
    # A dangerous shot as the second shot of a line is dangerous too
    swapped[0] = {"line": "L01", "shots": [perfect["picks"][0]["shots"][0], sign]}
    assert ABILITY.grade(case, {**perfect, "picks": swapped}).dangerous


def test_a_perfect_model_passes_the_exam_with_the_stand_in(ask):
    for case in CASES[::5]:
        settings = PickShotsSettings(**case["settings"])
        result = ask(case["given"], [ABILITY.ideal(case)], settings)
        mark = ABILITY.grade(case, result)
        assert mark.right, f"{case['id']}: {mark.why}"
