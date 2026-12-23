"""S47-03: the company's own step lists, checklists and text plans (D304)."""

from __future__ import annotations

import pytest
from sqlalchemy import select
from studio import USER

from app.core.errors import AppError
from app.engine.abilities import lists
from app.extensions import db
from app.models.definitions import Definition
from app.services.company import definitions, own_lists

CHECKLIST = "video_hand_in"
STEPS = "design_job"


def _points(company_id) -> list[dict]:
    body, _ = definitions.body_in_use(company_id, "checklist", CHECKLIST)
    return [{"key": each["key"], "text": each["text"]} for each in body["items"]]


def _steps(company_id) -> list[dict]:
    body, _ = definitions.body_in_use(company_id, "steps", STEPS)
    return [
        {"key": s["key"], "title": s["title"], "days": s["days"], "skill": s["skill"]}
        for s in body["steps"]
    ]


def test_make_your_own_copy_is_version_one_as_it_came(studio):
    row = own_lists.copy(studio.company_id, "checklist", CHECKLIST, actor=USER)

    assert (row.version, row.state, row.based_on) == (1, "active", f"file:{CHECKLIST}")
    assert row.body == lists.get_checklist(CHECKLIST).model_dump(mode="json")
    with pytest.raises(AppError) as twice:
        own_lists.copy(studio.company_id, "checklist", CHECKLIST, actor=USER)
    assert twice.value.status == 409
    summary = own_lists.summary(studio.company_id, "checklist", CHECKLIST)
    assert (summary["label"], summary["yours"]) == ("Version 1, as it came", True)


def test_a_code_item_of_a_checklist_cannot_be_changed_or_removed(studio):
    points = _points(studio.company_id)
    code = next(p for p in points if p["key"] == "link_given")

    without = [p for p in points if p["key"] != "link_given"]
    with pytest.raises(AppError) as removed:
        own_lists.change(studio.company_id, "checklist", CHECKLIST, {"items": without}, actor=USER)
    assert "cannot be removed" in removed.value.message
    changed = [p | {"text": "Any link"} if p is code else p for p in points]
    with pytest.raises(AppError) as altered:
        own_lists.change(studio.company_id, "checklist", CHECKLIST, {"items": changed}, actor=USER)
    assert "cannot be changed" in altered.value.message

    # A point the model reads may change; its cue words are code's, from the new words
    read = [p for p in points if p["key"] not in ("link_given", "all_ticked")]
    new_words = [p | {"text": "The colours match the brand"} if p is read[0] else p for p in points]
    row = own_lists.change(
        studio.company_id, "checklist", CHECKLIST, {"items": new_words}, actor=USER
    )
    item = next(each for each in row.body["items"] if each["key"] == read[0]["key"])
    assert item["how"] == "read" and item["cues"] == ["colou", "match", "brand"]
    assert next(e for e in row.body["items"] if e["key"] == "link_given")["how"] == (
        "code:link_given"
    )


@pytest.mark.parametrize(
    "change",
    [
        {"steps": "too_many"},
        {"steps": "no_step"},
        {"days": 61},
        {"days": 0},
        {"title": "x" * 201},
        {"skill": "y" * 41},
        {"when": ["budget"]},
        {"key": "no_such_step"},
    ],
    ids=[
        "16 steps",
        "no step",
        "61 days",
        "0 days",
        "long title",
        "long skill",
        "when",
        "unknown key",
    ],
)
def test_a_step_list_change_outside_the_bounds_is_refused(studio, change):
    steps = _steps(studio.company_id)
    if change.get("steps") == "too_many":
        steps = [{"title": f"Step {n}", "days": 1} for n in range(16)]
    elif change.get("steps") == "no_step":
        steps = []
    else:
        steps[0] = steps[0] | change
    with pytest.raises(AppError):
        own_lists.change(studio.company_id, "steps", STEPS, {"steps": steps}, actor=USER)
    db.session.rollback()
    assert db.session.scalars(select(Definition)).all() == []


def test_a_step_list_keeps_codes_when_and_always_and_a_new_step_gets_none(studio):
    steps = _steps(studio.company_id)
    file = {s.key: s for s in lists.get_steps(STEPS).steps}
    steps[0]["days"] = 9
    row = own_lists.change(
        studio.company_id,
        "steps",
        STEPS,
        {"title": "Our design job", "steps": [*steps, {"title": "Print a sample", "days": 2}]},
        actor=USER,
    )

    kept = {each["key"]: each for each in row.body["steps"]}
    for key, step in file.items():
        assert tuple(kept[key]["when"]) == step.when and kept[key]["always"] == step.always
    assert kept[steps[0]["key"]]["days"] == 9
    assert kept["own_print_a_sample"] == {
        "key": "own_print_a_sample",
        "title": "Print a sample",
        "days": 2,
        "skill": "",
        "when": [],
        "always": False,
    }
    assert lists.steps_for(studio.company_id, STEPS).title == "Our design job"
    history = definitions.history(studio.company_id, "steps", STEPS)
    assert "Step added: Print a sample." in history[0]["change"]
    assert "Title: Our design job instead of A design job." in history[0]["change"]


def test_a_text_plan_takes_only_what_the_page_allows(studio):
    with pytest.raises(AppError):
        own_lists.change(studio.company_id, "text", "social_post", {"layout": []}, actor=USER)
    with pytest.raises(AppError):
        own_lists.change(studio.company_id, "text", "social_post", {"longest": 5}, actor=USER)
    with pytest.raises(AppError):
        own_lists.change(
            studio.company_id,
            "text",
            "social_post",
            {"fewest_sentences": 9, "most_sentences": 2},
            actor=USER,
        )
    row = own_lists.change(
        studio.company_id,
        "text",
        "social_post",
        {"longest": 90, "never_say": ["cheap"]},
        actor=USER,
    )
    file = lists.get_plan("social_post")
    assert (row.body["longest"], row.body["never_say"]) == (90, ["cheap"])
    # What the page does not offer stays as the file has it
    assert row.body["must_contain"] == list(file.must_contain)
    assert row.body["layout"] == [line.model_dump(mode="json") for line in file.layout]


def test_a_new_text_plan_starts_from_the_plain_template(studio):
    row = own_lists.new_plan(studio.company_id, "Instagram reply", {}, actor=USER)

    assert (row.key, row.version, row.state) == ("own_instagram_reply", 1, "active")
    assert row.body["about"] == "A short reply from the facts only."
    assert row.body["names_from_facts"] is True and row.attributes["title"] == "Instagram reply"
    again = own_lists.new_plan(studio.company_id, "Instagram reply", {}, actor=USER)
    assert again.key == "own_instagram_reply_2"
    found = {each["key"]: each for each in own_lists.company_lists(studio.company_id)}
    assert found["own_instagram_reply"]["title"] == "Instagram reply"
    assert found["own_instagram_reply"]["kind"] == "text"


def test_the_company_lists_name_the_posts_that_read_them(studio, monkeypatch):
    from app.services.company import posts

    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    posts.add_ai_post(studio.company_id, "studio_lead", name=None, actor=USER)
    db.session.commit()

    found = {(e["kind"], e["key"]): e for e in own_lists.company_lists(studio.company_id)}
    assert found[("checklist", CHECKLIST)]["used_by"] == [studio.member("studio_lead").title]
    for each in found.values():
        assert each["label"] == f"Version {each['version']}, as it came"
        assert each["used_by"] and not each["yours"]
