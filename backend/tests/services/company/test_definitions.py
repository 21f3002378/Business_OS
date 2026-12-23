"""S47-01: the table ``definitions`` and the versions service (D300)."""

from __future__ import annotations

import threading
import time

import pytest
from sqlalchemy import func, select
from studio import USER

from app.core.errors import AppError
from app.extensions import db
from app.models.definitions import Definition
from app.models.history import AuditEntry, Event
from app.services.company import definitions, own_lists, own_workflows

CHECKLIST = "video_hand_in"


def _rows(company_id, kind, key) -> list[Definition]:
    return list(
        db.session.scalars(
            select(Definition)
            .where(
                Definition.company_id == company_id,
                Definition.kind == kind,
                Definition.key == key,
            )
            .order_by(Definition.version)
            .execution_options(populate_existing=True)
        )
    )


def _with_point(company_id, text="The music is from the free library"):
    body, _ = definitions.body_in_use(company_id, "checklist", CHECKLIST)
    items = [{"key": each["key"], "text": each["text"]} for each in body["items"]]
    return {"items": [*items, {"text": text}]}


def test_the_first_change_keeps_the_file_as_version_one_and_the_change_as_version_two(studio):
    own_lists.change(
        studio.company_id, "checklist", CHECKLIST, _with_point(studio.company_id), actor=USER
    )
    own_workflows.save_version(
        studio.company_id, "quote", {"settings": {"follow_up_after_days": 5}}, actor=USER
    )

    first, second = _rows(studio.company_id, "checklist", CHECKLIST)
    assert (first.version, first.state, first.based_on) == (1, "retired", f"file:{CHECKLIST}")
    assert (second.version, second.state, second.made_by) == (2, "active", int(USER.id))
    assert len(second.body["items"]) == len(first.body["items"]) + 1
    flow_first, flow_second = _rows(studio.company_id, "workflow", "quote")
    assert (flow_first.version, flow_first.based_on) == (1, "file:quote:1")
    assert flow_second.version == 2 and flow_second.body["settings"]["follow_up_after_days"] == 5
    history = definitions.history(studio.company_id, "workflow", "quote")
    assert [line["label"] for line in history] == ["Version 2, yours", "Version 1, as it came"]
    assert history[0]["change"] == ["Follow up after: 5 instead of 7."]


def test_a_list_never_changed_has_one_line_as_it_came_and_no_row(studio):
    history = definitions.history(studio.company_id, "checklist", CHECKLIST)

    assert [line["label"] for line in history] == ["Version 1, as it came"]
    assert _rows(studio.company_id, "checklist", CHECKLIST) == []


def test_a_body_that_fails_its_model_is_refused_with_a_sentence(studio):
    with pytest.raises(AppError) as refused:
        definitions.save(studio.company_id, "checklist", CHECKLIST, {"title": "x"}, actor=USER)
    assert "items" in refused.value.message
    with pytest.raises(AppError):
        definitions.save(
            studio.company_id, "text", "own_reply", {"about": "x", "shout": True}, actor=USER
        )
    with pytest.raises(AppError):
        definitions.save(studio.company_id, "nothing", "x", {}, actor=USER)
    db.session.rollback()
    assert db.session.scalar(select(func.count()).select_from(Definition)) == 0


def test_saving_the_same_body_again_is_refused(studio):
    body, _ = definitions.body_in_use(studio.company_id, "checklist", CHECKLIST)
    with pytest.raises(AppError) as refused:
        definitions.save(studio.company_id, "checklist", CHECKLIST, body, actor=USER)
    assert refused.value.message == "Nothing changed."
    own_lists.change(
        studio.company_id, "checklist", CHECKLIST, _with_point(studio.company_id), actor=USER
    )
    again, _ = definitions.body_in_use(studio.company_id, "checklist", CHECKLIST)
    with pytest.raises(AppError):
        definitions.save(studio.company_id, "checklist", CHECKLIST, again, actor=USER)


def test_older_versions_become_retired_and_no_row_is_deleted(studio):
    for text in ("The music is free", "The colours are as the brief says", "Captions are added"):
        own_lists.change(
            studio.company_id,
            "checklist",
            CHECKLIST,
            _with_point(studio.company_id, text),
            actor=USER,
        )

    rows = _rows(studio.company_id, "checklist", CHECKLIST)
    assert [row.version for row in rows] == [1, 2, 3, 4]
    assert [row.state for row in rows] == ["retired", "retired", "retired", "active"]
    assert definitions.active(studio.company_id, "checklist", CHECKLIST).version == 4
    # A version keeps its own words
    assert rows[1].body != rows[3].body


def test_two_saves_at_once_give_two_versions_in_order(app, studio):
    company_id = studio.company_id
    own_lists.copy(company_id, "checklist", CHECKLIST, actor=USER)
    db.session.commit()
    done: dict[str, int] = {}

    def second_save():
        with app.app_context():
            row = own_lists.change(
                company_id,
                "checklist",
                CHECKLIST,
                _with_point(company_id, "Second press"),
                actor=USER,
            )
            done["second"] = row.version
            db.session.remove()

    # The first save holds the lock: the second one waits for it
    definitions.lock(company_id)
    other = threading.Thread(target=second_save)
    other.start()
    time.sleep(0.5)
    assert other.is_alive()
    first = own_lists.change(
        company_id, "checklist", CHECKLIST, _with_point(company_id, "First press"), actor=USER
    )
    other.join(timeout=20)

    assert (first.version, done["second"]) == (2, 3)
    rows = _rows(company_id, "checklist", CHECKLIST)
    assert [row.state for row in rows] == ["retired", "retired", "active"]
    # Each version keeps the words of its own press
    assert "First press" in {item["text"] for item in rows[1].body["items"]}
    assert "Second press" in {item["text"] for item in rows[2].body["items"]}


def test_every_save_is_audited_with_its_event_in_one_transaction(studio, monkeypatch):
    own_lists.change(
        studio.company_id, "checklist", CHECKLIST, _with_point(studio.company_id), actor=USER
    )
    audits = db.session.scalars(
        select(AuditEntry).where(AuditEntry.action == "definition.saved")
    ).all()
    events = db.session.scalars(select(Event).where(Event.type == "definition.saved")).all()
    assert [entry.details["version"] for entry in audits] == [2]
    assert [event.payload for event in events] == [
        {"kind": "checklist", "key": CHECKLIST, "version": 2}
    ]

    # When the audit fails, the version is not kept either
    def broken(*args, **kwargs):
        raise RuntimeError("the log is broken")

    monkeypatch.setattr(definitions, "audit", broken)
    with pytest.raises(RuntimeError):
        own_lists.change(
            studio.company_id,
            "checklist",
            CHECKLIST,
            _with_point(studio.company_id, "Not kept"),
            actor=USER,
        )
    db.session.rollback()
    assert [row.version for row in _rows(studio.company_id, "checklist", CHECKLIST)] == [1, 2]


def _shown(data, path=""):
    """Every word the app shows in the user's language: each ``{"en": ..., "hi": ...}``."""
    if isinstance(data, dict):
        if "en" in data:
            yield path, data
            return
        for key, value in data.items():
            yield from _shown(value, f"{path}.{key}" if path else key)
    elif isinstance(data, list):
        for number, value in enumerate(data):
            yield from _shown(value, f"{path}[{number}]")


def _holes(text: str) -> list[str]:
    return sorted(part.split("}")[0] for part in text.split("{")[1:])


def test_every_shown_word_of_versions_lists_and_own_posts_has_a_hindi_line():
    """S47-12: versions.json, own_lists.json and own_posts.json carry Hindi wherever the page
    shows a word in the user's language, with the same places for code's values. The exam's
    result lines and the refusals stay in English, as every error of the app does."""
    from app.services.company import own_posts

    found = [
        *_shown(definitions.words(), "versions"),
        *_shown(own_lists.data(), "own_lists"),
        *_shown(
            {key: own_posts.data()[key] for key in ("abilities", "schedules", "words")},
            "own_posts",
        ),
    ]
    assert len(found) > 90
    for path, entry in found:
        assert entry.get("hi") or not entry["en"], path
        assert _holes(entry["en"]) == _holes(entry.get("hi", "")), path
    labels = [each["label"] for each in own_posts.data()["abilities"]]
    assert all(each["hi"] for each in labels) and len(labels) == 5
    assert definitions.said("states", "probation", "hi") == "परख पर"
