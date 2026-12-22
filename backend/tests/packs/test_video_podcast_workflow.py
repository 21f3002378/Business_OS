"""S42-09: the workflows of a talk of several people, and the clip order that the talk asks for.
Sample media is made by ffmpeg in the test's own folder; no model is called."""

import json
import uuid

import pytest
from media import clip, needs_ffmpeg
from studio import USER
from test_video_talks import _file, _tracks, _words_for, talk  # noqa: F401  (the fixture)

from app.core.task_kinds import NeedsHelp
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.tools.jobs import facts_reader
from app.engine.tools.media import render, store, uploads
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript
from app.packs.client_work.models import OrderDetail
from app.packs.video import clip_orders, clipping, reviewing
from app.packs.video.models import VideoCut

SETTINGS = {
    "kind": "shorts",
    "count_field": "clips_count",
    "captions": "big_word_by_word",
    "title": "Short clips from the talk",
}


def _workflow(key):
    return json.loads(catalog_file("workflows", f"{key}.json").read_text("utf-8"))


def test_the_workflow_files_are_valid_and_start_only_for_a_talk():
    for key in ("video_podcast", "video_podcast_round"):
        WorkflowDoc.model_validate(_workflow(key))
        for start in _workflow(key)["starts_when"]:
            assert start["filter"] == {"kind": "podcast"}
    for key in ("video_talking_head", "video_round", "video_shorts", "video_shorts_round"):
        for start in _workflow(key)["starts_when"]:
            assert start["filter"]["kind"] != "podcast", key
    steps = [each["key"] for each in _workflow("video_podcast")["steps"]]
    assert steps == [
        "files", "prepare", "doubts", "answers", "speakers", "chapters", "plan_ok", "build",
        "preview", "check", "notes", "final_ok", "final", "clips",
    ]  # fmt: skip
    last = _workflow("video_podcast")["steps"][-1]
    assert last["subject"] == "clip_order" and last["when"] == {"fact": "clips_count", "above": 0}
    assert last["settings"] == SETTINGS
    assert [each["key"] for each in _workflow("video_podcast_round")["steps"]] == [
        "chapters", "plan_ok", "build", "preview", "check", "notes",
    ]  # fmt: skip


def test_clips_step_is_skipped_when_no_clips_are_asked(talk):  # noqa: F811
    def facts():
        return facts_reader("video_brief")(talk.company_id, {"enquiry_id": str(talk.enquiry.id)})

    talk.brief(speakers_count=2)
    assert facts()["clips_count"] == 0
    row = db.session.query(OrderDetail).filter_by(enquiry_id=talk.enquiry.id).one()
    row.details = {**row.details, "clips_count": {"words": "2", "value": 2}}
    db.session.commit()
    assert facts()["clips_count"] == 2


def test_a_whole_number_of_clips_is_used_as_it_is():
    class Material:
        def value(self, key):
            return "4"

    settings = clipping.settings_of_kind("shorts")
    assert clipping.count_asked(Material(), settings) == 4


def test_mapped_words_land_on_the_rendered_times():
    # 1.02 s is 25.5 frames: the piece is rendered 26 frames (1.04 s) long
    edit = {
        "ranges": [
            {"start": 0.0, "end": 1.02, "out_start": 0.0, "out_end": 1.02},
            {"start": 5.0, "end": 6.0, "out_start": 1.02, "out_end": 2.02},
        ]
    }
    words = [
        {"text": "a", "start": 0.2, "end": 0.6, "speaker": "T1"},
        {"text": "b", "start": 5.2, "end": 5.6, "speaker": "T2"},
        {"text": "gone", "start": 3.0, "end": 3.4, "speaker": "T1"},
    ]
    mapped = clip_orders.mapped_words(words, edit, 25.0)
    assert [each["text"] for each in mapped] == ["a", "b"]
    assert mapped[1]["start"] == pytest.approx(1.04 + 0.2) and mapped[1]["speaker"] == "T2"
    assert render.piece_lengths(edit["ranges"], 25.0) == [pytest.approx(1.04), 1.0]


@pytest.fixture
def made_talk(talk, tmp_path):  # noqa: F811
    """A talk with a final file, a cut that made it and words on the main file."""
    talk.brief(speakers_count=2, speaker_names="Vikram and Asha", clips_count=2)
    main = talk.add(clip(tmp_path / "main.mp4", seconds=4), "main")
    db.session.add(
        MediaTranscript(
            company_id=talk.company_id,
            file_id=main.id,
            engine="whisper",
            model="small",
            language="en",
            words=[
                {"text": "hello", "start": 0.2, "end": 0.6, "confidence": 0.9, "speaker": "T1"},
                {"text": "world", "start": 2.2, "end": 2.6, "confidence": 0.9, "speaker": "T2"},
            ],
            data_origin="system",
        )
    )
    final = uploads.add_local(
        talk.company_id,
        clip(tmp_path / "final.mp4", seconds=3),
        owner_type="order",
        owner_id=talk.enquiry.id,
        role="other",
        actor=USER,
    )
    db.session.add(
        VideoCut(
            company_id=talk.company_id,
            enquiry_id=talk.enquiry.id,
            round=1,
            version=1,
            state="final",
            choice={},
            plan={},
            edit_list={
                "ranges": [
                    {
                        "source": str(main.id),
                        "start": 0.0,
                        "end": 1.0,
                        "out_start": 0.0,
                        "out_end": 1.0,
                    },
                    {
                        "source": str(main.id),
                        "start": 2.0,
                        "end": 4.0,
                        "out_start": 1.0,
                        "out_end": 3.0,
                    },
                ]
            },
            final_file_id=final.id,
            data_origin="entered",
        )
    )
    db.session.commit()
    talk.main, talk.final = main, final
    return talk


@needs_ffmpeg
def test_clip_order_has_a_brief_a_linked_file_and_mapped_words(made_talk):
    parent = {"enquiry_id": str(made_talk.enquiry.id)}
    made = clip_orders.clip_order(made_talk.company_id, SETTINGS, parent)
    clip_id = uuid.UUID(made["enquiry_id"])
    brief = db.session.query(OrderDetail).filter_by(enquiry_id=clip_id).one()
    assert brief.state == "complete" and brief.details["kind"]["value"] == "shorts"
    assert brief.details["shorts_count"]["value"] == 2
    assert brief.details["captions"]["value"] == "big_word_by_word"
    files = store.files_of(made_talk.company_id, "order", clip_id)
    assert [each.role for each in files] == ["main"] and files[0].sha256 == made_talk.final.sha256
    assert store.path_of(files[0]).exists()
    words = db.session.query(MediaTranscript).filter_by(file_id=files[0].id).one()
    assert words.engine == "mapped" and [each["text"] for each in words.words] == ["hello", "world"]
    assert clip_orders.clip_order_of(made_talk.company_id, made_talk.enquiry.id).id == clip_id


@needs_ffmpeg
def test_clip_order_is_made_once_when_the_step_is_tried_again(made_talk):
    parent = {"enquiry_id": str(made_talk.enquiry.id)}
    first = clip_orders.clip_order(made_talk.company_id, SETTINGS, parent)
    second = clip_orders.clip_order(made_talk.company_id, SETTINGS, parent)
    assert first == second
    assert (
        db.session.query(MediaFile).filter_by(owner_id=uuid.UUID(first["enquiry_id"])).count() == 1
    )


def test_a_talk_without_a_final_file_makes_the_part_need_help_with_a_sentence(talk):  # noqa: F811
    talk.brief(speakers_count=2, clips_count=2)
    with pytest.raises(NeedsHelp) as stopped:
        clip_orders.clip_order(talk.company_id, SETTINGS, {"enquiry_id": str(talk.enquiry.id)})
    assert "no final file" in str(stopped.value)


@needs_ffmpeg
def test_delivery_notes_of_a_talk_say_who_speaks_was_found_by_code(made_talk):
    cut = db.session.query(VideoCut).filter_by(enquiry_id=made_talk.enquiry.id).one()
    cut.edit_list = {**cut.edit_list, "talk": {"how": "tracks"}}
    cut.choice = {"keep": [], "cut": {}, "sections": [{"title": "A"}]}
    db.session.commit()
    notes = reviewing.delivery_notes(made_talk.company_id, made_talk.enquiry.id)
    assert "loudness of each sound file" in notes and "show notes" in notes
