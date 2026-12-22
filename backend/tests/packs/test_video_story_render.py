# ruff: noqa: F811
"""S43-09: the edit list, the render and the checks of a narrated video. Sample media made by
ffmpeg; no real picture or voice."""

import json
import shutil
import subprocess

import pytest
from media import clip, needs_ffmpeg, picture, tone
from test_video_story_voice import desk  # noqa: F401

from app.engine.tools.media import check, edit_list, ffmpeg, render
from app.packs.video import cutting, narrated

LINES = [
    {"id": "L01", "text": "A small shop opened on our street.", "seconds_expected": 3.0},
    {"id": "L02", "text": "Every morning the tea was ready.", "seconds_expected": 3.0},
    {"id": "L03", "text": "Now the street has a story.", "seconds_expected": 3.0},
]
TIMES = [
    {"id": "L01", "start": 0.5, "end": 3.0},
    {"id": "L02", "start": 3.35, "end": 6.0},
    {"id": "L03", "start": 6.35, "end": 9.0},
]


def _ready(desk, picks=None):
    desk.brief()
    cut = desk.approved_cut()
    folder = narrated.order_folder(desk.studio.company_id, desk.enquiry.id)
    shots = [
        {"id": "S01", "file_id": "f1", "start": 1.0, "end": 7.0, "seconds": 6.0, "kind": "clip"},
        {"id": "S02", "file_id": "f2", "start": 0.0, "end": None, "seconds": None, "kind": "photo"},
        {"id": "S03", "file_id": "f1", "start": 8.0, "end": 9.0, "seconds": 1.0, "kind": "clip"},
    ]
    (folder / "shots.json").write_text(json.dumps(shots), encoding="utf-8")
    cut.choice = {
        "lines": LINES,
        "narration": {"file_id": "n1", "lines": TIMES, "engine": "fake"},
        "picks": picks or {"L01": ["S01"], "L02": ["S02"], "L03": ["S03"]},
    }
    cut.plan = {"text": "x", "voice": "standard"}
    from app.extensions import db

    db.session.commit()
    return cut


def _edit(desk, cut):
    return narrated.build_edit(
        company_id=desk.studio.company_id,
        enquiry_id=desk.enquiry.id,
        cut=cut,
        details={"kind": {"value": "story"}, "captions": {"value": "simple"}},
        music=None,
    )


def test_story_edit_has_one_range_a_line_on_the_narration_clock(desk):
    cut = _ready(desk)
    built = _edit(desk, cut)
    ranges = built["ranges"]
    assert [each["phrases"] for each in ranges] == [["L01"], ["L02"], ["L03"]]
    assert ranges[0]["start"] == 0.0
    # The ranges join without a gap, in the voice's own time
    assert all(a["end"] == b["start"] for a, b in zip(ranges, ranges[1:], strict=False))
    assert ranges[1]["start"] == pytest.approx(3.175)
    assert built["total"] == pytest.approx(sum(each["end"] - each["start"] for each in ranges))
    assert built["fps"] == 25 and built["frame"] == {"width": 1920, "height": 1080}
    assert built["told"]["lines"][0] == {"id": "L01", "heard": None, "low": False}
    # The clip starts at its own shot; the photo has no start; the short clip is held
    assert ranges[0]["picture"]["shift"] == pytest.approx(1.0 - ranges[0]["start"])
    assert ranges[1]["picture"]["photo"] is True
    assert ranges[2]["picture"]["hold"] > 0


def test_two_shots_in_a_line_make_two_pieces_only_when_both_can_be_shown(desk):
    cut = _ready(desk, {"L01": ["S01", "S02"], "L02": ["S02"], "L03": ["S03"]})
    built = _edit(desk, cut)
    first = [each for each in built["ranges"] if each["phrases"] == ["L01"]]
    assert len(first) == 2
    assert first[0]["split_after"] and first[1]["split_before"]
    assert first[0]["end"] == first[1]["start"]
    # A short line cannot hold two shots of at least 1.5 s each
    quick = [{**each, "end": 4.4} if each["id"] == "L02" else each for each in TIMES]
    cut.choice = {
        **cut.choice,
        "narration": {**cut.choice["narration"], "lines": quick},
        "picks": {"L01": ["S01"], "L02": ["S03", "S02"], "L03": ["S03"]},
    }
    built = _edit(desk, cut)
    assert len([each for each in built["ranges"] if each["phrases"] == ["L02"]]) == 1


def test_captions_come_from_the_lines():
    settings = edit_list.edit_settings()
    spoken = [
        {"text": "A small shop opened on our street.", "start": 0.5, "end": 3.0},
        {"text": "word " * 30, "start": 3.35, "end": 9.0},
    ]
    captions = edit_list.captions_from_lines(spoken, settings)
    assert captions[0]["text"] == "A small shop opened on our street."
    assert len(captions) >= 3
    assert all(each["end"] <= 9.0 + 1e-6 for each in captions)
    assert all(
        len(part) <= settings.caption_line_chars
        for each in captions
        for part in each["text"].split("\n")
    )


def test_render_args_of_a_plain_edit_are_unchanged():
    each = {"start": 0.0, "end": 2.0}
    video, _ = render.piece_filters(each, {}, (640, 360), 25.0, 2.0)
    assert video == (
        "scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2,"
        "fps=25.0,setsar=1,format=yuv420p"
    )


def _colour_at(path, second):
    ffmpeg_path = shutil.which("ffmpeg")
    raw = subprocess.run(
        [ffmpeg_path, "-v", "error", "-ss", str(second), "-i", str(path), "-frames:v", "1",
         "-vf", "scale=16:9", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True,
        check=True,
    ).stdout  # fmt: skip
    pixels = [raw[i : i + 3] for i in range(0, len(raw), 3)]
    return tuple(sum(p[c] for p in pixels) / len(pixels) for c in range(3))


@needs_ffmpeg
def test_render_of_a_photo_fills_the_frame_for_the_lines_length(ctx, tmp_path):
    red = tmp_path / "red.jpg"
    ffmpeg.run_ffmpeg(["-f", "lavfi", "-i", "color=c=red:size=200x300", "-frames:v", "1", str(red)])
    voice = tone(tmp_path / "voice.wav", seconds=3.0)
    edit = {
        "ranges": [
            {
                "source": "n", "start": 0.0, "end": 3.0, "out_start": 0.0, "out_end": 3.0,
                "picture": {"file_id": "p", "shift": 0.0, "photo": True},
            }
        ],
        "frame": {"width": 640, "height": 360},
        "fps": 25,
        "loudness": -16,
    }  # fmt: skip
    made = render.render(
        edit, {"n": voice, "p": red}, tmp_path / "made.mp4", work=tmp_path / "work"
    )
    assert made["fps"] == 25
    assert made["duration"] == pytest.approx(3.0, abs=0.2)
    r, g, b = _colour_at(tmp_path / "made.mp4", 1.0)
    assert r > 150 and g < 80 and b < 80
    assert (made["width"], made["height"]) == (640, 360)


@needs_ffmpeg
def test_a_short_clip_is_held_on_its_last_frame(ctx, tmp_path):
    short = clip(tmp_path / "short.mp4", seconds=1.0)
    voice = tone(tmp_path / "voice.wav", seconds=2.0)
    edit = {
        "ranges": [
            {
                "source": "n", "start": 0.0, "end": 2.0, "out_start": 0.0, "out_end": 2.0,
                "picture": {"file_id": "c", "shift": 0.0, "hold": 1.0},
            }
        ],
        "frame": {"width": 640, "height": 360},
        "fps": 25,
        "loudness": -16,
    }  # fmt: skip
    made = render.render(
        edit, {"n": voice, "c": short}, tmp_path / "made.mp4", work=tmp_path / "work"
    )
    assert made["duration"] == pytest.approx(2.0, abs=0.2)
    assert picture is not None


def _told(**more):
    ranges = [
        {"start": 0.0, "end": 3.0, "out_start": 0.0, "out_end": 3.0, "phrases": ["L01"],
         "picture": {"file_id": "a", "shift": 0.0}},
        {"start": 3.0, "end": 6.0, "out_start": 3.0, "out_end": 6.0, "phrases": ["L02"],
         "picture": {"file_id": "b", "shift": 0.0, "photo": True}},
    ]  # fmt: skip
    told = {
        "lines": [
            {"id": "L01", "heard": None, "low": False},
            {"id": "L02", "heard": None, "low": False},
        ],
        "limits": {"shot_least": 1.5, "photo_most": 8.0},
    }
    return {"ranges": ranges, "told": told} | more


def _line(lines, key):
    return next(each for each in lines if each["key"] == key)


def test_voice_lines_red_for_a_missing_line():
    edit = _told()
    edit["ranges"] = edit["ranges"][:1]
    found = _line(check.check_told(edit), "voice_lines")
    assert not found["ok"] and "L02" in found["reason"]


def test_voice_lines_say_when_a_line_was_not_checked_and_stay_green():
    found = _line(check.check_told(_told()), "voice_lines")
    assert found["ok"] and "not checked" in found["reason"]


def test_pictures_red_for_a_photo_held_too_long_or_a_clip_too_short():
    edit = _told()
    edit["ranges"][1].update(end=12.0, out_end=12.0)
    assert not _line(check.check_told(edit), "pictures")["ok"]
    edit = _told()
    edit["ranges"][0].update(end=1.0, out_end=1.0)
    assert not _line(check.check_told(edit), "pictures")["ok"]
    edit = _told()
    del edit["ranges"][0]["picture"]
    assert "no picture" in _line(check.check_told(edit), "pictures")["reason"]
    assert _line(check.check_told(_told()), "pictures")["ok"]


def test_a_cut_of_a_narrated_video_is_built_through_build_edit_list(desk):
    cut = _ready(desk)
    cut.state = "approved"
    from app.core.history import Actor

    done = cutting.build_edit_list(
        desk.studio.company_id, desk.enquiry.id, actor=Actor(kind="user", id="1")
    )
    assert done.state == "cut" and done.edit_list["told"]["lines"]
