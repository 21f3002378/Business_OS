"""S39-03: the cut of a video order: choose, plan, approve, edit list, titles."""

import uuid

import pytest
from sqlalchemy import select
from studio import USER

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.extensions import db
from app.models.history import Event
from app.models.media import MediaFile, MediaTranscript
from app.models.org import Member
from app.packs.video import cutting
from app.packs.video.models import VideoCut, VideoDoubt

TEXTS = [
    "Is it recording? Okay.",  # P001 crew talk
    "Welcome to my kitchen today.",  # P002
    "First wash the lentils.",  # P003
    "Call me on 98765 43210.",  # P004 private
    "Then heat the ghee.",  # P005
    "Serve it hot with rice.",  # P006
]


@pytest.fixture
def order(studio):
    enquiry = studio.enquiry()
    media = MediaFile(
        id=uuid.uuid4(),
        company_id=studio.company_id,
        owner_type="order",
        owner_id=enquiry.id,
        name="talk.mp4",
        role="main",
        size=1,
        sha256="x",
        kind="video",
        duration=60.0,
        probe={},
        data_origin="entered",
    )
    db.session.add(media)
    db.session.flush()
    words, phrases = [], []
    for number, text in enumerate(TEXTS, 1):
        start = number * 6.0
        said = text.split()
        for at, word in enumerate(said):
            words.append(
                {
                    "text": word,
                    "start": start + at * 0.5,
                    "end": start + at * 0.5 + 0.4,
                    "confidence": 0.9,
                    "speaker": None,
                }
            )
        phrases.append(
            {
                "id": f"P{number:03d}",
                "file_id": str(media.id),
                "start": start,
                "end": start + len(said) * 0.5 - 0.1,
                "text": text,
                "speaker": None,
                "pause_before": None,
                "marks": {"private": ["phone"]} if number == 4 else {},
            }
        )
    db.session.add(
        MediaTranscript(
            company_id=studio.company_id,
            file_id=media.id,
            engine="test",
            model="test",
            words=words,
            phrases=phrases,
            data_origin="entered",
        )
    )
    db.session.commit()
    return enquiry


def _ask(studio, monkeypatch, work, enquiry, answers):
    """The Video editor does one kind of work; ``answers`` maps a field to the stand-in's answer."""
    from app.engine.execution import execute_task
    from app.engine.gateway.adapters.fake import FakeAdapter
    from app.services.company import posts
    from app.services.work.tasks import create_task

    monkeypatch.setattr(posts, "exam_results", lambda role, w: (("ok",), True))
    if not db.session.scalars(
        select(Member).where(
            Member.company_id == studio.company_id, Member.role_key == "video_editor"
        )
    ).first():
        posts.add_ai_post(studio.company_id, "video_editor", name=None, actor=USER)
        db.session.commit()
    inner = FakeAdapter.script
    seen = []

    def script(request, route):
        for field, answer in answers.items():
            if field in request.output_schema["properties"]:
                seen.append(str(request.messages))
                return answer
        return inner(request, route)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(script))
    task, _ = create_task(
        studio.company_id,
        type=work,
        title="x",
        member=studio.member("video_editor"),
        actor=USER,
        input={"enquiry_id": str(enquiry.id)},
    )
    db.session.commit()
    execute_task(task.id)
    db.session.expire_all()
    return task, seen


GOOD = {
    "keep": ["P002", "P003", "P005", "P006"],
    "cut": {"P001": "mistake", "P004": "private"},
    "sections": [
        {"title": "Welcome", "first": "P002", "last": "P002"},
        {"title": "Cooking", "first": "P003", "last": "P006"},
    ],
}


def _decisions(answer):
    """The model writes one decision for every part (D220): the old two lists become that."""
    rows = [{"id": each, "keep": True, "reason": ""} for each in answer["keep"]]
    rows += [{"id": each, "keep": False, "reason": why} for each, why in answer["cut"].items()]
    return {"decisions": sorted(rows, key=lambda row: row["id"]), "sections": answer["sections"]}


def _cut(studio, monkeypatch, enquiry, answer=GOOD):
    return _ask(
        studio, monkeypatch, "ab.pick_parts.cut", enquiry, {"decisions": _decisions(answer)}
    )


def test_the_editor_reads_the_parts_with_the_private_one_hidden(studio, monkeypatch, order):
    _, seen = _cut(studio, monkeypatch, order)
    assert seen and "98765" not in seen[0] and "(hidden)" in seen[0]
    cut = db.session.scalars(select(VideoCut)).one()
    assert cut.state == "planned" and cut.round == 1
    assert cut.choice["keep"] == GOOD["keep"] and cut.choice["cut"] == GOOD["cut"]
    assert cut.choice["seconds"] > 0
    assert db.session.scalars(select(Event).where(Event.type == "video.cut_chosen")).one()


def test_a_private_part_kept_or_a_made_up_id_stops_the_work_and_writes_no_cut(
    studio, monkeypatch, order
):
    bad = {**GOOD, "keep": [*GOOD["keep"], "P004"], "cut": {"P001": "mistake"}}
    task, _ = _cut(studio, monkeypatch, order, bad)
    assert db.session.scalars(select(VideoCut)).all() == []
    assert task.status != "done"


def test_the_answers_of_the_client_become_rules(studio, order):
    db.session.add(
        VideoDoubt(
            company_id=studio.company_id,
            enquiry_id=order.id,
            key="private",
            source="code",
            about=["P004"],
            question="q",
            choices=[{"key": "cut", "label": "Cut it"}, {"key": "keep", "label": "Keep it"}],
            default="cut",
            answer="keep",
            state="answered",
            data_origin="entered",
        )
    )
    db.session.commit()
    given = cutting.given_for(studio.company_id, order.id)
    assert given["keep_private"] == ["P004"] and any("Keep it" in each for each in given["answers"])
    assert next(p for p in given["parts"] if p["id"] == "P004")["text"] == "(hidden)"


def _planned(studio, monkeypatch, order):
    _cut(studio, monkeypatch, order)
    text = (
        "We keep 4 parts of the talk. We cut 1 mistakes, 1 private details. "
        "The sections are: Welcome; Cooking. The video will be about 12 s."
    )
    _ask(studio, monkeypatch, "ab.write.plan", order, {"text": {"text": text}})
    return db.session.scalars(select(VideoCut)).one()


def test_the_plan_is_written_from_counted_facts_and_waits_for_the_owner(studio, monkeypatch, order):
    cut = _planned(studio, monkeypatch, order)
    assert cut.plan["text"].startswith("We keep") and cut.state == "planned"
    facts = cutting.plan_facts(cut)
    assert facts["sections"] == "Welcome; Cooking" and "1 mistakes" in facts["what_goes"]
    assert db.session.scalars(select(Event).where(Event.type == "video.plan_ready")).one()
    with pytest.raises(AppError, match="plan is not approved"):
        cutting.build_edit_list(studio.company_id, order.id, actor=Actor.system())


def test_only_the_owners_press_approves_and_a_change_approves_nothing(studio, monkeypatch, order):
    cut = _planned(studio, monkeypatch, order)
    with pytest.raises(ValidationFailedError):
        cutting.change_plan(studio.company_id, order.id, "   ", actor=Actor.system())
    cutting.change_plan(
        studio.company_id, order.id, "Make the start quicker.", actor=Actor.system()
    )
    db.session.commit()
    db.session.refresh(cut)
    assert cut.state == "planned" and cut.plan["change"] == "Make the start quicker."
    # The next choice reads the change, and makes a new round
    given = cutting.given_for(studio.company_id, order.id)
    assert any("Make the start quicker." in each for each in given["answers"])
    cutting.approve_plan(studio.company_id, order.id, actor=Actor.system())
    db.session.commit()
    db.session.refresh(cut)
    assert cut.state == "approved"
    assert db.session.scalars(select(Event).where(Event.type == "video.plan_approved")).one()


def test_the_edit_list_is_built_by_code_from_the_approved_choice(studio, monkeypatch, order):
    cut = _planned(studio, monkeypatch, order)
    cutting.approve_plan(studio.company_id, order.id, actor=Actor.system())
    cutting.build_edit_list(studio.company_id, order.id, actor=Actor.system())
    db.session.commit()
    db.session.refresh(cut)
    assert cut.state == "cut"
    ranges = cut.edit_list["ranges"]
    covered = [one for each in ranges for one in each["phrases"]]
    assert covered == GOOD["keep"] and "P004" not in covered and "P001" not in covered
    assert [each["title"] for each in cut.edit_list["sections"]] == ["Welcome", "Cooking"]
    assert cut.edit_list["total"] > 0 and cut.edit_list["loudness"] == -14


def test_a_second_choice_is_a_new_round(studio, monkeypatch, order):
    _planned(studio, monkeypatch, order)
    cutting.change_plan(studio.company_id, order.id, "Cut the welcome.", actor=Actor.system())
    db.session.commit()
    _cut(studio, monkeypatch, order)
    rounds = sorted(each.round for each in db.session.scalars(select(VideoCut)))
    assert rounds == [1, 2]


def test_titles_come_from_the_text_and_the_chapters_from_the_sections(studio, monkeypatch, order):
    cut = _planned(studio, monkeypatch, order)
    cutting.approve_plan(studio.company_id, order.id, actor=Actor.system())
    cutting.build_edit_list(studio.company_id, order.id, actor=Actor.system())
    db.session.commit()
    text = (
        "Title: A simple kitchen talk\n"
        "Description: Welcome to the kitchen. First wash the lentils, then heat the ghee.\n"
        "Thumbnails: Wash first | Heat the ghee | Serve hot"
    )
    _ask(studio, monkeypatch, "ab.write.titles", order, {"text": {"text": text}})
    db.session.refresh(cut)
    assert cut.titles["title"] == "A simple kitchen talk"
    assert cut.titles["thumbnails"] == ["Wash first", "Heat the ghee", "Serve hot"]
    chapters = cut.titles["chapters"]
    assert [each["title"] for each in chapters] == ["Welcome", "Cooking"] and chapters[0][
        "start"
    ] == 0.0


def test_the_choice_starts_the_plan_a_change_starts_a_new_choice_and_the_edit_list_the_titles(
    studio, monkeypatch, order
):
    """The events move the work along: no step waits for a person to start the next one."""
    from datetime import UTC, datetime

    from app.engine import dispatcher
    from app.models.work import Task

    _cut(studio, monkeypatch, order)
    dispatcher.dispatch_events(datetime.now(UTC), company_id=studio.company_id)
    db.session.expire_all()
    kinds = [each.type for each in db.session.scalars(select(Task))]
    assert "ab.write.plan" in kinds
    text = {"text": "We keep 4 parts. We cut 2. Welcome; Cooking. About 12 s."}
    _ask(studio, monkeypatch, "ab.write.plan", order, {"text": text})
    cutting.change_plan(studio.company_id, order.id, "Cut the welcome.", actor=Actor.system())
    db.session.commit()
    dispatcher.dispatch_events(datetime.now(UTC), company_id=studio.company_id)
    db.session.expire_all()
    cuts = [
        each.type for each in db.session.scalars(select(Task)) if each.type == "ab.pick_parts.cut"
    ]
    assert len(cuts) == 2


def test_the_talking_head_workflow_goes_from_the_doubts_to_the_final_file():
    from app.engine.catalog.paths import catalog_file
    from app.engine.catalog.workflow_doc import WorkflowDoc

    doc = WorkflowDoc.model_validate_json(
        catalog_file("workflows", "video_talking_head.json").read_text("utf-8")
    )
    assert doc.version == 2
    order = [each.key for each in doc.steps]
    assert order == [
        "prepare",
        "doubts",
        "answers",
        "cut",
        "plan_ok",
        "build",
        "preview",
        "check",
        "final_ok",
        "final",
    ]
    by_key = {each.key: each for each in doc.steps}
    # The owner's presses are the only things that start the cut and the final file
    assert by_key["plan_ok"].event_type == "video.plan_approved"
    assert by_key["final_ok"].event_type == "video.final_pressed"
    assert by_key["preview"].settings == {"quality": "preview"}
    assert by_key["final"].settings == {"quality": "final"}
    assert by_key["final"].after == ["final_ok"] and by_key["build"].after == ["plan_ok"]
