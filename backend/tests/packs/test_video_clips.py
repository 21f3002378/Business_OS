"""S41-06: the edit lists of the clips, the review video, and the render of clips. Sample media
only, made by ffmpeg in the test's own folder."""

import dataclasses

import pytest
from media import needs_ffmpeg
from test_video_render import PHRASES, _words, order  # noqa: F401  (the fixture)

from app.core.history import Actor
from app.engine.tools.media import captions_ass, edit_list, ffmpeg, machines, render, store
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.models.media import MediaTranscript
from app.packs.video import clip_jobs, cutting, reviewing
from app.packs.video.models import VideoClip, VideoCut

FRAME = (1080, 1920)
MARGINS = captions_ass.safe_margins(None)


def _clip(first, last, drop=(), title="One", hook="A hook", style="big_word", source="v"):
    return edit_list.build_clip(
        source=source,
        words=_words(),
        phrases=PHRASES,
        first=first,
        last=last,
        drop=list(drop),
        title=title,
        hook=hook,
        frame=FRAME,
        margins=MARGINS,
        caption_style=style,
        loudness=-14,
    )


def test_a_clip_has_its_frame_one_section_and_no_dropped_part():
    built = _clip("P001", "P003", drop=["P002"])
    assert built["frame"] == {"width": 1080, "height": 1920} and built["loudness"] == -14
    assert [each["title"] for each in built["sections"]] == ["One"]
    kept = {one for each in built["ranges"] for one in each["phrases"]}
    assert kept == {"P001", "P003"}
    # The length is the seconds of the kept parts and the pauses the tight pace allows
    inside = (5.8 - 0.2) + (13.9 - 10.1)
    assert built["total"] == pytest.approx(inside, abs=1.0)
    assert built["hook"] == {"text": "A hook", "start": 0.0, "end": 3.0}
    assert built["safe_area"]["bottom"] == round(MARGINS["bottom"] * 1920)
    assert built["caption_words"] and built["captions"]
    assert all(each["end"] <= built["total"] + 0.01 for each in built["caption_words"])


def test_a_clip_without_captions_has_none_and_a_wrong_span_is_refused():
    plain = _clip("P001", "P001", style=None, hook=None)
    assert "caption_words" not in plain and "hook" not in plain and plain["captions"] == []
    with pytest.raises(ValueError):
        _clip("P003", "P001")


def test_the_review_video_is_all_clips_one_after_the_other_with_a_section_each():
    one, two = _clip("P001", "P001", title="First"), _clip("P003", "P003", title="Second")
    joined = edit_list.join_clips([one, two])
    assert [each["title"] for each in joined["sections"]] == ["First", "Second"]
    assert joined["sections"][0]["start"] < 0.3
    assert joined["sections"][1]["start"] == pytest.approx(one["total"], abs=0.3)
    assert joined["total"] == pytest.approx(one["total"] + two["total"], abs=0.01)
    # The times run on without a gap, and the second clip's words moved with it
    ranges = joined["ranges"]
    assert all(
        a["out_end"] == pytest.approx(b["out_start"])
        for a, b in zip(ranges, ranges[1:], strict=False)
    )
    assert joined["caption_words"][-1]["end"] <= joined["total"] + 0.01
    assert len(joined["hooks"]) == 2 and joined["hooks"][1]["start"] == pytest.approx(one["total"])
    assert joined["frame"] == one["frame"]
    # A second of the review video maps to the phrase of the second clip
    phrases = [Phrase(**dataclasses.asdict(each)) for each in PHRASES]
    at = joined["sections"][1]["start"] + 1.0
    assert reviewing._phrase_at(joined, phrases, at).id == "P003"


def _approved(order, monkeypatch):  # noqa: F811
    monkeypatch.setattr(cutting, "kind_key", lambda *_: "shorts")
    transcript = db.session.scalars(db.select(MediaTranscript)).one()
    transcript.phrases = [
        dataclasses.asdict(each) | {"file_id": str(order.talk.id)} for each in PHRASES
    ]
    cut = db.session.get_one(VideoCut, order.cut.id)
    moments = [
        {"first": "P001", "last": "P001", "drop": [], "ids": ["P001"], "title": "First one",
         "hook": "Start here", "seconds": 5.6},
        {"first": "P003", "last": "P003", "drop": [], "ids": ["P003"], "title": "Second one",
         "hook": "And then", "seconds": 3.8},
    ]  # fmt: skip
    cut.state = "approved"
    cut.choice = {"moments": moments, "sections": [], "keep": ["P001", "P003"], "cut": {},
                  "seconds": 9.4}  # fmt: skip
    cut.edit_list = {}
    db.session.commit()
    return cut


def test_the_job_makes_the_clips_and_the_review_edit_list(order, monkeypatch):  # noqa: F811
    cut = _approved(order, monkeypatch)
    clip_jobs.build_clips(order.company_id, cut.enquiry_id, actor=Actor.system())
    db.session.expire_all()
    cut = db.session.get_one(VideoCut, cut.id)
    clips = clip_jobs.clips_of(order.company_id, cut.id)
    assert cut.state == "cut" and [each.number for each in clips] == [1, 2]
    assert [each.state for each in clips] == ["built", "built"]
    assert [each["title"] for each in cut.edit_list["sections"]] == ["First one", "Second one"]
    assert clips[0].edit_list["frame"]["height"] == 1920 and clips[0].hook == "Start here"


@needs_ffmpeg
def test_the_preview_is_the_review_video_the_finals_are_clip_files(order, monkeypatch):  # noqa: F811
    if not ffmpeg.has_filter("ass") or machines.face_model_path() is None:
        pytest.skip("this machine has no libass or no face model")
    cut = _approved(order, monkeypatch)
    clip_jobs.build_clips(order.company_id, cut.enquiry_id, actor=Actor.system())
    settings = {"enquiry_id": str(cut.enquiry_id)}
    done = clip_jobs.reframe_clips(order.company_id, None, settings)
    assert done["clips"] == [1, 2]
    clip_jobs.render_clips(order.company_id, None, {**settings, "quality": "preview"})
    db.session.expire_all()
    cut = db.session.get_one(VideoCut, cut.id)
    assert cut.state == "rendered" and cut.final_file_id is None
    preview = store.path_of(store.get_media(order.company_id, cut.preview_file_id))
    info = render.source_info(preview)
    assert (info.width, info.height) == (720, 1280)
    clip_jobs.render_clips(order.company_id, None, {**settings, "quality": "final"})
    db.session.expire_all()
    clips = db.session.scalars(db.select(VideoClip).order_by(VideoClip.number)).all()
    assert [each.state for each in clips] == ["rendered", "rendered"]
    assert db.session.get_one(VideoCut, cut.id).final_file_id is None
    for each in clips:
        path = store.path_of(store.get_media(order.company_id, each.final_file_id))
        info = render.source_info(path)
        assert (info.width, info.height) == (1080, 1920)
        measured = render.measure_loudness(path, -14.0)
        assert abs(float(measured["input_i"]) + 14) < 2.5


@needs_ffmpeg
def test_the_checks_of_the_clips_make_the_cut_final_only_when_all_are_green(order, monkeypatch):  # noqa: F811
    from app.engine.tools.media import check, clip_checks
    from app.models.history import Event

    if not ffmpeg.has_filter("ass") or machines.face_model_path() is None:
        pytest.skip("this machine has no libass or no face model")
    cut = _approved(order, monkeypatch)
    clip_jobs.build_clips(order.company_id, cut.enquiry_id, actor=Actor.system())
    settings = {"enquiry_id": str(cut.enquiry_id)}
    clip_jobs.reframe_clips(order.company_id, None, settings)
    clip_jobs.render_clips(order.company_id, None, {**settings, "quality": "preview"})
    clip_jobs.render_clips(order.company_id, None, {**settings, "quality": "final"})
    # The sample clips are shorter than a real one: the length check is red, and says so
    red = clip_jobs.check_clips(order.company_id, None, {**settings, "quality": "final"})
    assert not red["ok"] and "clip1.clip_length" in red["red"]
    db.session.expire_all()
    assert db.session.get_one(VideoCut, cut.id).state == "rendered"
    assert not db.session.scalars(db.select(Event).where(Event.type == "video.final_ready")).all()
    # With the lengths allowed (and the sound checks of the tiny sample made green) it is final
    data = dict(clip_checks._data(), least_seconds=1)
    monkeypatch.setattr(clip_checks, "_data", lambda: data)
    green = {"key": "plays", "ok": True, "reason": "The file plays."}
    monkeypatch.setattr(check, "checklist", lambda *args, **more: [green])
    done = clip_jobs.check_clips(order.company_id, None, {**settings, "quality": "preview"})
    assert done["ok"] and db.session.get_one(VideoCut, cut.id).state == "checked"
    done = clip_jobs.check_clips(order.company_id, None, {**settings, "quality": "final"})
    assert done["ok"], done["red"]
    db.session.expire_all()
    assert db.session.get_one(VideoCut, cut.id).state == "final"
    assert db.session.scalars(db.select(Event).where(Event.type == "video.final_ready")).all()
    clips = db.session.scalars(db.select(VideoClip).order_by(VideoClip.number)).all()
    assert [each.state for each in clips] == ["final", "final"]
    assert {line["key"] for line in clips[0].checks} >= {"clip_shape", "hook", "face_in_frame"}


def test_word_cards_are_not_judged_as_simple_captions():
    """Cards of a word or two are shown for less than a second by design: the simple-caption rule
    (one to seven seconds) must not turn them red; the word_cards line covers them."""
    from app.engine.tools.media import check

    cards = [{"start": 0.0, "end": 0.4, "text": "one two"}]
    assert not check.check_captions({"captions": cards}, check.edit_settings())["ok"]
    word_by_word = {"captions": cards, "caption_style": "big_word"}
    assert check.simple_caption_line(word_by_word)["ok"]
