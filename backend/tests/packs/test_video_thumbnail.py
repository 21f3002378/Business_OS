"""S41-09: the thumbnail of a talking-head order. The facts that switch its steps on, the
workflow that runs without a picture picker, the candidate frames of a cut, the pick kept by the
receiver, and the 1280x720 picture kept as a file of the kind "picture". Sample media made by
ffmpeg; no model."""

import types
import uuid

import pytest
from media import needs_ffmpeg
from sqlalchemy import select
from studio import USER
from test_video_brief import _order as _brief_order
from test_video_render import PHRASES, _words, order  # noqa: F401  (the fixture)
from test_video_taking import _file, _order, ready  # noqa: F401  (the fixture)

from app.core.history import Actor
from app.engine.abilities.pick_picture import load_pictures
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.execution import execute_task
from app.engine.tools import jobs
from app.engine.tools.jobs import facts_reader
from app.engine.tools.media import render, store
from app.engine.workflows import members_by_role, missing_roles, start_workflow
from app.extensions import db
from app.models.media import MediaFile
from app.models.work import Task
from app.packs.client_work.models import OrderDetail
from app.packs.video import cutting, thumbnails
from app.packs.video.models import VideoCut
from app.services.company import posts

cv2 = pytest.importorskip("cv2")


def _doc():
    return WorkflowDoc.model_validate_json(
        catalog_file("workflows", "video_talking_head.json").read_text("utf-8")
    )


# --- the workflow and its facts -------------------------------------------------------------


def test_the_thumbnail_is_a_branch_beside_the_final_press():
    doc = _doc()
    by_key = {each.key: each for each in doc.steps}
    assert doc.version == 3
    assert by_key["thumb_candidates"].after == ["check"]
    assert by_key["final_ok"].after == ["check"] and by_key["final"].after == ["final_ok"]
    assert by_key["thumb_pick"].optional and by_key["thumb_pick"].role == "shorts_editor"
    assert by_key["thumb_pick"].when.fact == "picture_picker_held"
    assert by_key["thumb_make"].when.fact == "wants_thumbnail"
    # The post that picks pictures may be missing: the workflow still runs without it
    assert "shorts_editor" not in missing_roles(doc, {})


def test_the_facts_say_whether_a_thumbnail_is_wanted_and_who_picks_it(studio, monkeypatch):
    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))

    def facts(details):
        enquiry = _brief_order(studio, details)
        return facts_reader("video_brief")(studio.company_id, {"enquiry_id": str(enquiry.id)})

    found = facts({"kind": "talking_head", "extras": ["title_and_description", "thumbnail"]})
    assert found["wants_thumbnail"] is True and found["picture_picker_held"] is False
    assert facts({"kind": "talking_head"})["wants_thumbnail"] is False
    assert facts({"kind": "talking_head", "extras": "thumbnail"})["wants_thumbnail"] is True
    posts.add_ai_post(studio.company_id, "shorts_editor", name=None, actor=USER)
    db.session.commit()
    assert facts({"kind": "talking_head"})["picture_picker_held"] is True


def test_without_a_picture_picker_the_workflow_runs_and_her_step_is_skipped(ready):  # noqa: F811
    studio = ready
    assert "shorts_editor" not in members_by_role(studio.company_id)
    # The lead of the studio leads the video work as the owner's contact
    members_by_role(studio.company_id)["studio_lead"].owner_contact = True
    enquiry = _order(studio, "talking_head")
    _file(studio, enquiry)
    leader, _ = start_workflow(
        studio.company_id, "video_talking_head", actor=Actor.system(), about=enquiry.id
    )
    db.session.commit()
    execute_task(leader.id)
    db.session.expire_all()
    parts = {
        each.input["part"]: each
        for each in db.session.scalars(select(Task).where(Task.parent_id == leader.id))
    }
    assert parts["thumb_pick"].status == "skipped" and parts["thumb_pick"].assignee_id is None
    assert parts["thumb_candidates"].status in ("pending", "skipped")
    assert parts["final_ok"].status == "pending"


def test_the_jobs_wait_for_the_right_machines(app):
    found = {key: jobs.get_job(key) for key in ("media.thumb_candidates", "media.thumbnail")}
    assert found["media.thumb_candidates"].needs == ("pictures",)
    assert found["media.thumbnail"].needs == ("render",)
    assert {each.queue for each in found.values()} == {"media"}


# --- the jobs and the receiver, on an ffmpeg-made talk -----------------------------------------


def _run(job, order, **more):  # noqa: F811
    return job(order.company_id, uuid.uuid4(), {"cut_id": str(order.cut.id), **more})


def _context(order):  # noqa: F811
    return types.SimpleNamespace(
        company_id=order.company_id,
        input={"enquiry_id": str(order.cut.enquiry_id)},
        member_id=uuid.uuid4(),
    )


def _cut(order):  # noqa: F811
    db.session.expire_all()
    return db.session.get(VideoCut, order.cut.id)


def _titles(order, thumbnails_said):  # noqa: F811
    cut = _cut(order)
    cut.titles = {**(cut.titles or {}), "title": "A talk", "thumbnails": thumbnails_said}
    db.session.commit()


@pytest.fixture
def font():
    try:
        return render.find_font("Wash first", bold=True)
    except jobs.JobFailed:
        pytest.skip("this machine has no font")


@needs_ffmpeg
def test_the_candidates_the_pick_and_the_picture(order, font):  # noqa: F811
    done = _run(thumbnails.thumb_candidates, order)
    thumb = _cut(order).titles["thumbnail"]
    assert done["candidates"] == [each["id"] for each in thumb["candidates"]]
    assert 1 <= len(thumb["candidates"]) <= 6 and thumb["faces_looked"] is not None
    kept = [(each["start"], each["end"]) for each in order.cut.edit_list["ranges"]]
    for each in thumb["candidates"]:
        assert any(start + 0.5 <= each["t"] <= end - 0.5 for start, end in kept), each["t"]

    _titles(order, ["Wash first", "Heat the ghee and the pan now", "Serve hot"])
    given = thumbnails._gather_pick(_context(order), None)
    assert [each["text"] for each in given["texts"]] == ["Wash first", "Serve hot"]
    assert [each["id"] for each in given["texts"]] == ["T1", "T3"]
    # The frames are inside the media folder, so the ability may read them
    assert len(load_pictures(given["pictures"])) == len(given["pictures"])
    last = given["pictures"][-1]["id"]
    thumbnails._keep_pick(
        _context(order),
        None,
        {"picture": last, "text": "T3", "text_value": "Serve hot", "why": "sharp"}
        | {"by_model": True},
    )
    made = _run(thumbnails.make_thumbnail, order)
    assert made["ok"], made["checks"]
    thumb = _cut(order).titles["thumbnail"]
    assert (thumb["picture"], thumb["text"], thumb["by_model"]) == (last, "Serve hot", True)
    picture = db.session.get(MediaFile, uuid.UUID(thumb["file_id"]))
    assert (picture.kind, picture.duration) == ("picture", None)
    assert cv2.imread(str(store.path_of(picture))).shape == (720, 1280, 3)
    assert [each["key"] for each in thumb["checks"]] == ["size", "words", "sharp"]


@needs_ffmpeg
def test_without_a_pick_code_picks_and_says_so_and_without_texts_no_words(order):  # noqa: F811
    _run(thumbnails.thumb_candidates, order)
    made = _run(thumbnails.make_thumbnail, order)
    thumb = _cut(order).titles["thumbnail"]
    assert thumb["by_model"] is False and thumb["text"] == ""
    notes = thumbnails.thumbs.thumb_data()["notes"]
    assert notes["no_post"] in made["notes"] and notes["no_words"] in made["notes"]
    sharpest = max(thumb["candidates"], key=lambda each: each["sharpness"])
    assert thumb["picture"] == sharpest["id"]


def test_no_candidates_no_thumbnail(order):  # noqa: F811
    assert thumbnails._gather_pick(_context(order), None) is None
    with pytest.raises(jobs.JobFailed, match="no frames"):
        _run(thumbnails.make_thumbnail, order)


def test_the_editor_s_titles_keep_the_thumbnail(order, monkeypatch):  # noqa: F811
    cut = _cut(order)
    cut.titles = {"thumbnail": {"candidates": [{"id": "C1"}]}}
    cut.choice = {"keep": ["P001"], "sections": [{"title": "All", "first": "P001", "last": "P003"}]}
    db.session.commit()
    text = "Title: A talk\nDescription: First wash, then cook.\nThumbnails: Wash first | Serve hot"
    cutting.keep_titles(order.company_id, cut.enquiry_id, text, actor=Actor.system())
    cut = _cut(order)
    assert cut.titles["thumbnail"] == {"candidates": [{"id": "C1"}]}
    assert cut.titles["thumbnails"] == ["Wash first", "Serve hot"]
    assert OrderDetail and PHRASES and _words  # the fixture's helpers stay imported
