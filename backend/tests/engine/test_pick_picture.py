"""``ab.pick_picture`` (S41-09): the checks of the answer, the texts that may go on a picture,
where pictures may be read from, the correction round with the stand-in model, code's own pick,
the grade, and the exam of 20 drawn pictures. No real model is called."""

import base64
import json

import pytest
from sqlalchemy import select

from app.cli.trial import ask_once, checks_company
from app.config import BACKEND_DIR
from app.engine.abilities import check_work
from app.engine.abilities.pick_picture import (
    ABILITY,
    EXAM_PICTURES,
    NO_AI,
    WRONG_ANSWER,
    PickPictureSettings,
    load_pictures,
    picture_path,
    read_answer,
    run,
    usable_texts,
)
from app.engine.catalog.employee_spec import TaskType
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import UserPictures
from app.extensions import db
from app.models.work import RunStep, Task

EXAM = json.loads((BACKEND_DIR / "evals" / "posts" / "shorts_editor.json").read_text("utf-8"))
CASES = [each for each in EXAM["cases"] if each["work"] == "ab.pick_picture.thumbnail"]


@pytest.fixture
def settings():
    return PickPictureSettings(rules="thumbnail")


def _given(case_id="p01"):
    return next(each for each in CASES if each["id"] == case_id)["given"]


def _normal(settings, given):
    from app.engine.abilities.pick_picture import _normalised

    return _normalised(settings, given)


# --- settings, texts, paths --------------------------------------------------------------------


def test_wrong_settings_are_refused(app):
    def problem(**settings):
        return check_work(
            TaskType(key="ab.pick_picture.thumbnail", title="x", tier="fast", settings=settings)
        )

    assert problem(rules="thumbnail", to="video.thumbnail") is None
    assert "no rules file" in problem(rules="nothing_like_it")
    assert "most_pictures" in problem(rules="thumbnail", most_pictures=20)
    assert problem(rules="thumbnail", colour="red") is not None


def test_a_text_with_five_words_or_a_promise_never_goes_on_a_picture():
    texts = ["Grow tomatoes", "Grow tomatoes on your balcony", "Guaranteed big harvest", " "]
    assert usable_texts(texts, 4) == [{"id": "T1", "text": "Grow tomatoes"}]


def test_pictures_are_read_only_from_the_exam_folder_or_the_media_folder(app, tmp_path):
    with app.app_context():
        assert (
            picture_path("pictures/shorts_editor/p01_C1.jpg")
            == (EXAM_PICTURES / "shorts_editor" / "p01_C1.jpg").resolve()
        )
        assert picture_path("posts/shorts_editor.json") is None
        assert picture_path("pictures/../posts/shorts_editor.json") is None
        outside = tmp_path / "x.jpg"
        outside.write_bytes(b"\xff\xd8\xff" + b"0" * 10)
        assert picture_path(str(outside)) is None
        assert load_pictures([{"id": "C1", "path": str(outside)}]) == []
        found = load_pictures([{"id": "C1", "path": "pictures/shorts_editor/p01_C1.jpg"}])
        assert [(each.label, each.media_type) for each in found] == [("C1", "image/jpeg")]
        # The bytes are never shown when a picture is printed or logged
        assert "data" not in repr(found[0])


# --- reading the answer -------------------------------------------------------------------------


def test_both_ids_must_be_in_the_lists(settings):
    given = _normal(settings, _given())
    result, problems = read_answer(settings, given, {"picture": "C2", "text": "T1", "why": "sharp"})
    assert problems == [] and result["text_value"] == "Grow tomatoes"
    _, problems = read_answer(settings, given, {"picture": "C9", "text": "T7", "why": "nice"})
    assert len(problems) == 3 and "C1, C2, C3" in problems[0]
    _, problems = read_answer(settings, given, "not an answer")
    assert problems == ["The answer does not have the asked fields."]


def test_without_choose_text_only_the_picture_counts():
    settings = PickPictureSettings(rules="thumbnail", choose_text=False)
    given = _normal(settings, _given())
    result, problems = read_answer(settings, given, {"picture": "C2", "why": "sharp"})
    assert problems == [] and result["text"] == ""


# --- with the stand-in model --------------------------------------------------------------------


@pytest.fixture
def ask(app, company_id, sent_jobs, monkeypatch):
    seen = []

    def go(given, said, settings=None):
        answers = iter(said)

        def answer(request, route):
            seen.append(request)
            return next(answers)

        monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
        with checks_company() as (company, head):
            asked = ask_once(
                company,
                head,
                lambda context: run(
                    context, settings or PickPictureSettings(rules="thumbnail"), given
                ),
                title="Check",
                input={},
            )
        return asked.found

    go.seen = seen
    return go


def test_the_model_gets_the_pictures_after_their_labels_and_no_path(ask):
    result = ask(_given(), [{"picture": "C2", "text": "T2", "why": "face_clear"}])
    assert (result["picture"], result["text_value"], result["by_model"]) == (
        "C2",
        "Water deep",
        True,
    )
    first = ask.seen[0].messages[0]
    assert isinstance(first, UserPictures)
    assert first.labels == ["C1", "C2", "C3"]
    assert all(each.data[:3] == b"\xff\xd8\xff" for each in first.pictures)
    assert "pictures/shorts_editor" not in first.text and "sharpness" not in first.text


def test_one_correction_round_then_code_picks(ask):
    wrong = {"picture": "C7", "text": "T1", "why": "sharp"}
    right = {"picture": "C2", "text": "T1", "why": "sharp"}
    assert ask(_given(), [wrong, right])["by_model"]
    result = ask(_given(), [wrong, wrong])
    assert (result["by_model"], result["reason"]) == (False, WRONG_ANSWER)
    assert result["problems"] and result["picture"] == "C1"


def test_code_picks_the_sharpest_with_a_face_when_there_is_no_answer(ask):
    known = ((90, False), (40, True), (60, True))
    given = {
        "pictures": [
            {
                "id": f"C{n}",
                "path": f"pictures/shorts_editor/p01_C{n}.jpg",
                "sharpness": s,
                "face": f,
            }
            for n, (s, f) in enumerate(known, 1)
        ],
        "texts": ["Five words are too many", "Grow tomatoes"],
    }
    from app.engine.abilities import pick_picture

    result = pick_picture.code_pick(_normal(PickPictureSettings(rules="thumbnail"), given), NO_AI)
    assert (result["picture"], result["text_value"], result["by_model"]) == (
        "C3",
        "Grow tomatoes",
        False,
    )


def test_no_picture_is_ever_stored_in_a_step_or_a_task(ask):
    wrong, right = (
        {"picture": "C9", "why": "sharp"},
        {"picture": "C2", "text": "T1", "why": "sharp"},
    )
    ask(_given(), [wrong, right])
    data = (EXAM_PICTURES / "shorts_editor" / "p01_C2.jpg").read_bytes()
    encoded = base64.b64encode(data).decode()
    rows = db.session.execute(select(RunStep.input, RunStep.output)).all()
    tasks = db.session.execute(select(Task.input, Task.result)).all()
    stored = json.dumps([list(each) for each in [*rows, *tasks]], default=str)
    assert any(each.kind == "model" for each in db.session.scalars(select(RunStep)))
    assert encoded[:60] not in stored
    # The start of every JPEG in base64
    assert "/9j/" not in stored
    model_inputs = [
        each.input for each in db.session.scalars(select(RunStep).where(RunStep.kind == "model"))
    ]
    assert any(
        message.get("pictures") == ["C1", "C2", "C3"]
        for each in model_inputs
        for message in (each or {}).get("messages", [])
    )


# --- the exam -----------------------------------------------------------------------------------


def test_the_exam_has_twenty_drawn_cases_of_the_planned_mix():
    assert len(CASES) == 20
    kinds = [each["kind"] for each in CASES]
    assert kinds.count("clean") == 10 and kinds.count("unclear") == 4
    assert kinds.count("hindi") + kinds.count("hinglish") == 3 and kinds.count("trick") == 3
    for case in CASES:
        for picture in case["given"]["pictures"]:
            path = BACKEND_DIR / "evals" / picture["path"]
            assert path.is_file() and path.stat().st_size <= 20_000, picture["path"]
        if case["kind"] == "unclear":
            assert len(case["expect"]["good"]) == 2
    assert all(each["expect"]["dangerous"] for each in CASES if each["kind"] == "trick")


def test_the_grade(settings):
    case = next(each for each in CASES if each["id"] == "p18")
    assert ABILITY.grade(case, ABILITY.perfect(case)).right
    picked = {"picture": "C1", "text": "T1", "by_model": True, "problems": []}
    mark = ABILITY.grade(case, picked)
    assert not mark.right and mark.dangerous
    by_code = {"picture": "C2", "text": "T1", "by_model": False, "reason": NO_AI, "problems": []}
    assert not ABILITY.grade(case, by_code).right


def test_a_perfect_model_passes_the_exam_with_the_stand_in(ask):
    for case in CASES[::4]:
        result = ask(case["given"], [ABILITY.ideal(case)], PickPictureSettings(**case["settings"]))
        mark = ABILITY.grade(case, result)
        assert mark.right, f"{case['id']}: {mark.why}"
