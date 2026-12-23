"""``ab.pick_posts`` (S46-05): the model fills numbered slots with numbered material; code checks
every id and the fit, corrects once, and plans by itself when no pick holds. No real model."""

from __future__ import annotations

import json

import pytest

from app.cli.trial import ask_once, checks_company
from app.engine.abilities import check_work
from app.engine.abilities.pick_posts import (
    PickPostsSettings,
    _lists,
    plain_plan,
    read_answer,
    run,
)
from app.engine.catalog.employee_spec import TaskType
from app.engine.catalog.paths import catalog_dir
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.company import Company
from app.services.company.hiring import who_hires
from conftest import make_company, make_user

SETTINGS = PickPostsSettings(to="social.plan", most_new_clips=2)
WIDE = {"format": "video", "kind": "video", "shapes": ["16:9"], "longest_seconds": None}
SHORT = {"format": "clip", "kind": "clip", "shapes": ["9:16"], "longest_seconds": 60}
REEL = {"format": "clip", "kind": "clip", "shapes": ["9:16"], "longest_seconds": 90}
PHOTO = {"format": "photo", "kind": "photo", "shapes": ["1:1", "4:5", "9:16"]}


def _slot(number, platform, day, *takes):
    return {
        "id": f"S{number}",
        "platform": platform,
        "platform_name": platform.title(),
        "day": day,
        "day_text": f"Day {number}",
        "at": "18:00",
        "takes": list(takes),
        "takes_text": "takes " + " or ".join(each["kind"] for each in takes),
    }


def _given(**changes):
    given = {
        "month": "2027-01-01",
        "goals": [{"id": "G1", "key": "show_work", "text": "Show finished work"}],
        "facts": [{"id": "F1", "text": "Short clips had the most views."}],
        "slots": [
            _slot(1, "youtube", "2027-01-06", WIDE, SHORT),
            _slot(2, "instagram", "2027-01-07", REEL, PHOTO),
            _slot(3, "linkedin", "2027-01-12", WIDE, REEL, PHOTO),
            _slot(4, "instagram", "2027-01-14", REEL, PHOTO),
        ],
        "material": [
            {"id": "M1", "kind": "video", "text": "video, 'A talk', 12 min, wide", "shape": "16:9",
             "seconds": 720, "can_give_clips": True, "posted_on": []},
            {"id": "M2", "kind": "photo", "text": "photo, 'Gift box', in stock", "shape": "1:1",
             "seconds": None, "can_give_clips": False, "posted_on": []},
            {"id": "M3", "kind": "clip", "text": "short clip, 'A hook', 40 s", "shape": "9:16",
             "seconds": 40, "can_give_clips": False, "posted_on": []},
            {"id": "M4", "kind": "video", "text": "video, 'Second talk', 8 min, wide",
             "shape": "16:9", "seconds": 480, "can_give_clips": True, "posted_on": []},
        ],
        "code": {"material": {"M1": {"title": "Green Leaf Cafe launch", "source": {"id": "x"}}}},
        "language": "en",
    }  # fmt: skip
    return given | changes


def _post(slot, material, how="as_is", because=("G1",)):
    return {"slot": slot, "material": material, "as": how, "because": list(because)}


def _answer(*posts):
    return {"posts": list(posts)}


def _problems(answer, given=None, settings=SETTINGS):
    return read_answer(settings, _lists(given or _given()), answer)[1]


def test_wrong_settings_are_refused(app):
    def problem(**settings):
        return check_work(
            TaskType(key="ab.pick_posts.month", title="x", tier="fast", settings=settings)
        )

    assert problem(to="social.plan", most_new_clips=2) is None
    assert "most_new_clips" in problem(most_new_clips=9)
    assert "most_clip_sources" in problem(most_clip_sources=2)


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
                company, head, lambda context: run(context, settings, given), title="Check",
                input={},
            )  # fmt: skip
        return asked.found

    go.seen = seen
    return go


def test_an_unknown_slot_or_material_gets_one_correction_then_problems(ask):
    wrong = _answer(_post("S9", "M1"), _post("S2", "M7"), _post("S1", "M1"))
    right = _answer(_post("S1", "M1"), _post("S2", "M3"))
    result = ask(_given(), [wrong, right])
    assert result["by_model"] and result["problems"] == []
    assert [each["slot"] for each in result["posts"]] == ["S1", "S2"]
    assert len(ask.seen) == 2
    assert "'S9' is not one of the slots" in ask.seen[1].messages[-1].text

    result = ask(_given(), [wrong, wrong])
    # The valid pick stands; what is still wrong stays as problems
    assert result["posts"] == [_post("S1", "M1")]
    assert len(result["problems"]) == 2 and not result["by_code"]


def test_a_photo_in_a_slot_that_takes_only_a_clip_is_refused():
    only_clips = _given(slots=[_slot(1, "youtube", "2027-01-06", SHORT)])
    (problem,) = _problems(_answer(_post("S1", "M2")), only_clips)
    assert "M2 does not fit it" in problem
    # A clip longer than the slot takes does not fit either
    long_clip = _given()
    long_clip["material"][2]["seconds"] = 75
    assert _problems(_answer(_post("S1", "M3")), long_clip)
    assert _problems(_answer(_post("S2", "M3")), long_clip) == []


def test_a_material_twice_on_one_platform_is_refused():
    problems = _problems(_answer(_post("S2", "M2"), _post("S4", "M2")))
    assert problems == [
        "posts: M2 is on Instagram twice. Use a material at most once on one platform."
    ]
    # On two platforms it is fine
    assert _problems(_answer(_post("S2", "M2"), _post("S3", "M2"))) == []


def test_new_clips_from_two_talks_or_above_the_limit_are_refused():
    two_talks = _answer(_post("S1", "M1", "new_clip"), _post("S2", "M4", "new_clip"))
    assert any("from one material only" in each for each in _problems(two_talks))
    three = _answer(
        _post("S1", "M1", "new_clip"), _post("S2", "M1", "new_clip"), _post("S3", "M1", "new_clip")
    )
    problems = _problems(three)
    assert any("at most 2 new clips" in each for each in problems)
    # A photo can give no clip, and a slot without a clip takes no new one
    assert _problems(_answer(_post("S2", "M2", "new_clip")))
    no_clip_slot = _given(slots=[_slot(1, "youtube", "2027-01-06", WIDE)])
    assert _problems(_answer(_post("S1", "M1", "new_clip")), no_clip_slot)
    none_allowed = PickPostsSettings(to="social.plan", most_new_clips=0)
    assert _problems(_answer(_post("S1", "M1", "new_clip")), settings=none_allowed)


def test_no_valid_pick_gives_codes_own_plan_marked_by_code(ask):
    wrong = _answer(_post("S1", "M2"), _post("S2", "M9"))
    result = ask(_given(), [wrong, wrong])
    assert result["by_code"] and not result["by_model"] and result["problems"]
    assert result["posts"] == plain_plan(_lists(_given()))
    # Code's plan: each slot the first fitting material, spread, no new clips, the goal as reason
    assert [(each["slot"], each["material"]) for each in result["posts"]] == [
        ("S1", "M1"), ("S2", "M2"), ("S3", "M3"), ("S4", "M3"),
    ]  # fmt: skip
    assert all(each["as"] == "as_is" and each["because"] == ["G1"] for each in result["posts"])
    # Nothing at all to plan: no model is asked
    seen = len(ask.seen)
    assert ask(_given(slots=[]), [])["problems"] == ["no_slots"]
    assert ask(_given(material=[]), [])["problems"] == ["no_material"]
    assert len(ask.seen) == seen


def test_days_are_never_the_models(ask):
    answer = _answer({**_post("S1", "M1"), "day": "2027-01-01", "at": "03:00"})
    result = ask(_given(), [answer])
    assert result["posts"] == [_post("S1", "M1")]
    # The answer's schema has slot ids only, no day
    schema = ask.seen[0].output_schema["properties"]["posts"]["items"]["properties"]
    assert set(schema) == {"slot", "material", "as", "because"}
    assert schema["slot"]["enum"] == ["S1", "S2", "S3", "S4"]


def test_the_model_sees_no_name_no_amount_and_no_row(ask):
    ask(_given(), [_answer(_post("S1", "M1"))])
    text = json.dumps([message.text for message in ask.seen[0].messages])
    for never in ("Green Leaf", "source", "2027-01-06", "18:00", "posted_on", "16:9", '"x"'):
        assert never not in text, never
    assert "Day 1" in text and "A talk" in text and "Short clips had the most views." in text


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


def test_a_real_company_without_the_ai_agreement_is_not_sent(real, monkeypatch):
    asked = []
    monkeypatch.setattr(
        FakeAdapter,
        "script",
        staticmethod(lambda request, route: asked.append(request) or _answer(_post("S1", "M1"))),
    )
    done = ask_once(
        db.session.get(Company, real),
        who_hires(real),
        lambda context: run(context, SETTINGS, _given()),
        title="Check",
        input={},
    )
    assert asked == []
    assert done.found["by_code"] and done.found["problems"] == []
    assert done.found["posts"] == plain_plan(_lists(_given()))
