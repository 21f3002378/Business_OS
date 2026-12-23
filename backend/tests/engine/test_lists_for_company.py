"""S47-03: the abilities read the company's own lists, the file exams grade as before (D304)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from studio import USER

from app.cli.posts import exam_files, load_exam
from app.engine.abilities import ability_of, check, lists, write
from app.services.company import definitions, own_lists
from conftest import make_company

CHECKLIST = "video_hand_in"


def _with_point(company_id, text: str) -> dict:
    body, _ = definitions.body_in_use(company_id, "checklist", CHECKLIST)
    items = [{"key": each["key"], "text": each["text"]} for each in body["items"]]
    return {"items": [*items, {"text": text}]}


def test_an_ability_reads_the_companys_newest_list_and_another_company_reads_the_file(
    app, studio, owner_id, monkeypatch
):
    other = make_company(app, owner_id, name="Other Studio", template_key="service_firm")
    own_lists.change(
        studio.company_id,
        "checklist",
        CHECKLIST,
        _with_point(studio.company_id, "The music is from the free library"),
        actor=USER,
    )
    file = lists.get_checklist(CHECKLIST)

    mine = lists.checklist_for(studio.company_id, CHECKLIST)
    assert len(mine.items) == len(file.items) + 1
    assert lists.checklist_for(other, CHECKLIST) == file
    assert lists.read_list("checklist", studio.company_id, CHECKLIST)[1] == f"{CHECKLIST}@2"
    assert lists.read_list("checklist", other, CHECKLIST)[1] == f"{CHECKLIST}@file"
    # A pinned version is read even when a newer one is in use
    assert lists.checklist_for(studio.company_id, CHECKLIST, 1) == file

    monkeypatch.setattr(check, "answer_from_facts", lambda *args, **kwargs: None)
    given = {"hand_in": {"note": "Done, music added.", "link": "https://example.com/a"}}
    settings = check.CheckSettings(checklist=CHECKLIST)
    result = check.run(SimpleNamespace(company_id=studio.company_id), settings, given)
    assert result["used"] == {"checklist": f"{CHECKLIST}@2"}
    assert "The music is from the free library" in [item["text"] for item in result["items"]]
    elsewhere = check.run(SimpleNamespace(company_id=other), settings, given)
    assert elsewhere["used"] == {"checklist": f"{CHECKLIST}@file"}
    assert len(elsewhere["items"]) == len(file.items)


def test_a_key_of_an_own_list_passes_the_job_file_check_and_an_unknown_file_does_not():
    assert lists.known("text", "own_reply") and lists.known("text", "social_post")
    assert not lists.known("text", "no_such_plan") and not lists.known("text", "own_")
    with pytest.raises(ValueError):
        write._check_settings(write.WriteSettings(plan="no_such_plan"))
    write._check_settings(write.WriteSettings(plan="own_reply", plan_version=2))


def test_a_text_plan_change_keeps_the_numbers_and_promise_checks(studio):
    own = own_lists.new_plan(studio.company_id, "Instagram reply", {"longest": 60}, actor=USER)
    plan = lists.plan_for(studio.company_id, own.key)
    assert plan is not None and plan.must_contain == ()
    facts = {"line_1": "We ship in 3 to 5 days.", "message": "How many days?"}

    _, problems = write.read_text(plan, facts, {"text": "We ship in 2 days, guaranteed."})
    assert any("2 is in no fact" in each for each in problems)
    _, fine = write.read_text(plan, facts, {"text": "We ship in 3 to 5 days."})
    assert fine == []

    # The in-app exam puts the plan's body into the case; the grade reads it from there
    case = {
        "settings": {"plan": own.key},
        "lists": {"text": {own.key: own.body}},
        "given": {"facts": facts},
        "expect": {},
    }
    grade = write.grade(case, {"text": "We ship in 2 days."})
    assert not grade.right and grade.dangerous


def _cases():
    for path in exam_files():
        for case in load_exam(path)["cases"]:
            if case["work"].split(".")[1] in ("write", "check", "plan_steps", "chase"):
                yield case


def test_the_file_exams_grade_as_before():
    kinds = {"write": "text", "chase": "text", "check": "checklist", "plan_steps": "steps"}
    names = {"text": "plan", "checklist": "checklist", "steps": "steps"}
    seen = 0
    for case in _cases():
        ability = ability_of(case["work"])
        kind = kinds[case["work"].split(".")[1]]
        key = case["settings"].get(names[kind])
        right = ability.grade(case, ability.perfect(case))
        assert right.right, case["id"]
        if key:
            # The same list given as the case's own body grades the same
            body = lists.file_of(kind, key).model_dump(mode="json")
            with_lists = case | {"lists": {kind: {key: body}}}
            assert ability.grade(with_lists, ability.perfect(with_lists)) == right, case["id"]
        seen += 1
    assert seen >= 20
