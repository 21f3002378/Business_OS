"""The timeline for a person: the same ranges in an EDL and in an OTIO file (S39-07)."""

import json

import pytest

from app.engine.tools.media.timeline import timecode, to_edl, to_otio

EDIT = {
    "ranges": [
        {"start": 1.0, "end": 3.0, "out_start": 0.0, "out_end": 2.0, "phrases": ["P001"]},
        {"start": 10.0, "end": 12.5, "out_start": 2.0, "out_end": 4.5, "phrases": ["P004"]},
    ],
    "sections": [
        {"title": "Hello", "start": 0.0, "end": 2.0},
        {"title": "Baking", "start": 2.0, "end": 4.5},
    ],
    "music": {"file_id": "m", "volume": 0.18, "duck": True, "total": 4.5},
    "total": 4.5,
}


def test_timecodes_are_frames_of_the_source():
    assert timecode(0) == "00:00:00:00"
    assert timecode(61.5, 25) == "00:01:01:13"
    assert timecode(3600.04, 25) == "01:00:00:01"


def test_the_edl_text_is_fixed():
    assert to_edl(EDIT, title="Kitchen", clip_name="talk.mp4") == (
        "TITLE: Kitchen\nFCM: NON-DROP FRAME\n\n"
        "001  AX       AA/V  C        00:00:01:00 00:00:03:00 00:00:00:00 00:00:02:00\n"
        "* FROM CLIP NAME: talk.mp4\n"
        "* SECTION: Hello (00:00:00:00)\n\n"
        "002  AX       AA/V  C        00:00:10:00 00:00:12:13 00:00:02:00 00:00:04:13\n"
        "* FROM CLIP NAME: talk.mp4\n"
        "* SECTION: Baking (00:00:02:00)\n"
    )


def test_the_otio_file_parses_and_has_the_ranges_markers_and_music():
    pytest.importorskip("opentimelineio")
    import opentimelineio as otio

    text = to_otio(EDIT, title="Kitchen", clip_name="talk.mp4", music_name="music.wav")
    assert json.loads(text)["OTIO_SCHEMA"].startswith("Timeline")
    timeline = otio.adapters.read_from_string(text, "otio_json")
    video, sound, music = timeline.tracks
    clips = list(video.find_clips())
    assert [round(each.source_range.start_time.to_seconds(), 2) for each in clips] == [1.0, 10.0]
    lengths = [each.source_range.duration.to_seconds() for each in clips]
    assert lengths[0] == 2.0 and abs(lengths[1] - 2.5) <= 1 / 25
    assert [each.name for each in video.markers] == ["Hello", "Baking"]
    assert len(list(sound.find_clips())) == 2 and len(list(music.find_clips())) == 1
