"""S47-05: the history, the differences in plain words, and Go back as a new version (D303)."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy import select
from studio import USER

from app.core.errors import AppError
from app.extensions import db
from app.models.definitions import Definition
from app.models.forms import CompanyForm
from app.models.history import AuditEntry
from app.models.work import Workflow, WorkflowRun
from app.packs.client_work import following_up
from app.services.company import definitions, own_lists, own_workflows
from app.services.records import forms

CHECKLIST = "video_hand_in"


def _days(studio, days: int) -> None:
    own_workflows.save_version(
        studio.company_id, "quote", {"settings": {"follow_up_after_days": days}}, actor=USER
    )
    db.session.commit()


def _rows(company_id, kind="workflow", key="quote") -> list[Definition]:
    return list(
        db.session.scalars(
            select(Definition)
            .where(
                Definition.company_id == company_id, Definition.kind == kind, Definition.key == key
            )
            .order_by(Definition.version)
            .execution_options(populate_existing=True)
        )
    )


def test_go_back_makes_a_new_version_with_the_old_body_and_deletes_nothing(studio):
    _days(studio, 5)
    done = definitions.go_back(studio.company_id, "workflow", "quote", 1, actor=USER)
    db.session.commit()

    assert done == {"kind": "workflow", "key": "quote", "from": 2, "to": 1, "new": 3}
    first, second, third = _rows(studio.company_id)
    assert [row.state for row in (first, second, third)] == ["retired", "retired", "active"]
    assert definitions.same("workflow", first.body, third.body)
    assert (third.based_on, third.made_by) == ("version:1", int(USER.id))
    assert following_up.days_of(studio.company_id) == 7
    row = db.session.scalars(
        select(Workflow).where(Workflow.company_id == studio.company_id, Workflow.key == "quote")
    ).one()
    assert row.version == 3
    history = definitions.history(studio.company_id, "workflow", "quote")
    assert [line["version"] for line in history] == [3, 2, 1]
    assert history[0]["change"] == ["Back to version 1.", "Follow up after: 7 instead of 5."]
    entry = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "definition.went_back")
    ).one()
    assert entry.details == {"kind": "workflow", "key": "quote", "from": 2, "to": 1, "new": 3}

    # A list goes back the same way
    body, _ = definitions.body_in_use(studio.company_id, "checklist", CHECKLIST)
    items = [{"key": e["key"], "text": e["text"]} for e in body["items"]]
    own_lists.change(
        studio.company_id,
        "checklist",
        CHECKLIST,
        {"items": [*items, {"text": "Music is free"}]},
        actor=USER,
    )
    definitions.go_back(studio.company_id, "checklist", CHECKLIST, 1, actor=USER)
    rows = _rows(studio.company_id, "checklist", CHECKLIST)
    assert [row.version for row in rows] == [1, 2, 3] and rows[2].body == rows[0].body


def test_go_back_to_the_version_in_use_is_refused(studio):
    with pytest.raises(AppError) as never_changed:
        definitions.go_back(studio.company_id, "workflow", "quote", 1, actor=USER)
    assert never_changed.value.message == "This is the version in use."
    _days(studio, 5)
    with pytest.raises(AppError) as in_use:
        definitions.go_back(studio.company_id, "workflow", "quote", 2, actor=USER)
    assert in_use.value.message == "This is the version in use."
    with pytest.raises(AppError) as unknown:
        definitions.go_back(studio.company_id, "workflow", "quote", 9, actor=USER)
    assert unknown.value.status == 404
    db.session.rollback()
    assert len(_rows(studio.company_id)) == 2


def test_a_workflow_gone_back_runs_the_old_settings_from_the_next_run(studio):
    own_workflows.save_version(
        studio.company_id, "quote", {"settings": {"valid_days": 20}}, actor=USER
    )
    started = studio.prepare(studio.enquiry())
    definitions.go_back(studio.company_id, "workflow", "quote", 1, actor=USER)
    db.session.commit()
    studio.work()
    studio.decide(task=started)
    # The run started before keeps version 2: 20 days
    assert studio.quotes()[-1].valid_until == date(2027, 1, 3)

    task = studio.prepare(studio.enquiry(client="Blue Door Bakery"))
    studio.work()
    studio.decide(task=task)
    assert db.session.get(WorkflowRun, task.workflow_run_id).version == 3
    assert studio.quotes()[-1].valid_until == date(2026, 12, 29)


def test_differences_are_code_words_and_at_most_twelve_lines(studio):
    body, _ = definitions.body_in_use(studio.company_id, "checklist", CHECKLIST)
    items = [{"key": e["key"], "text": e["text"]} for e in body["items"]]
    more = [{"text": f"Point number {n} is done"} for n in range(1, 15)]
    own_lists.change(
        studio.company_id,
        "checklist",
        CHECKLIST,
        {"title": "Our hand in", "items": [*items, *more][:20]},
        actor=USER,
    )

    lines = definitions.history(studio.company_id, "checklist", CHECKLIST)[0]["change"]
    assert (
        len(lines) == 13 and lines[0] == "Title: Our hand in instead of A video that is handed in."
    )
    assert lines[1] == "Point added: Point number 1 is done."
    added = len([*items, *more][:20]) - len(items)
    assert lines[-1] == f"and {added + 1 - 12} more changes"
    hindi = definitions.history(studio.company_id, "checklist", CHECKLIST, "hi")[0]["change"]
    assert hindi[1] == "बिंदु जोड़ा: Point number 1 is done।"
    assert hindi[-1].startswith("और ")
    # Kept as code's items, said in the reader's language
    row = _rows(studio.company_id, "checklist", CHECKLIST)[-1]
    assert row.change[0] == {
        "word": "title",
        "before": "A video that is handed in",
        "after": "Our hand in",
    }


def test_a_form_version_shows_in_the_history_and_goes_back_through_forms(studio, monkeypatch):
    from app.services.company import posts

    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    posts.add_ai_post(studio.company_id, "receptionist", name=None, actor=USER)
    db.session.commit()
    first = forms.form_row(studio.company_id, "order")
    forms.change_form(studio.company_id, "order", use_file="order_video", actor=USER)
    db.session.commit()

    history = definitions.history(studio.company_id, "form", "order")
    assert [(line["version"], line["as_it_came"]) for line in history] == [
        (first.version + 1, False),
        (first.version, True),
    ]
    done = definitions.go_back(studio.company_id, "form", "order", first.version, actor=USER)
    db.session.commit()
    assert done["new"] == first.version + 2
    newest = forms.form_row(studio.company_id, "order")
    assert (newest.fields, newest.based_on) == (first.fields, first.based_on)
    assert db.session.scalars(select(CompanyForm)).all().__len__() == 3


def test_a_post_goes_back_as_a_draft_with_its_exam(studio, monkeypatch):
    monkeypatch.setitem(definitions._checks, "post", lambda company_id, key, body: body)
    passed = {"right": 5, "tried": 5, "dangerous": 0, "on": "2026-12-23"}
    definitions.save(
        studio.company_id,
        "post",
        "own_1",
        {"title": "Reply helper"},
        actor=USER,
        state="probation",
        exam=passed,
    )
    definitions.save(
        studio.company_id,
        "post",
        "own_1",
        {"title": "Reply helper two"},
        actor=USER,
        state="probation",
    )

    done = definitions.go_back(studio.company_id, "post", "own_1", 1, actor=USER)

    rows = _rows(studio.company_id, "post", "own_1")
    assert done["new"] == 3
    assert [(row.state, row.version) for row in rows] == [
        ("retired", 1),
        ("probation", 2),
        ("draft", 3),
    ]
    assert (rows[2].body, rows[2].exam) == ({"title": "Reply helper"}, passed)
