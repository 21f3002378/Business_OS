"""S41-07: the checks that belong to a short upright clip. Sample data only."""

import pytest

from app.engine.tools.media import captions_ass, clip_checks, ffmpeg

FRAME = {"width": 1080, "height": 1920}
AREA = {"top": 250, "bottom": 480, "left": 65, "right": 162}


def _words(count=6, start=0.1):
    return [
        {
            "text": f"word{n}",
            "start": round(start + n * 0.5, 3),
            "end": round(start + n * 0.5 + 0.4, 3),
        }
        for n in range(count)
    ]


def _edit(**more):
    return {
        "frame": FRAME,
        "safe_area": AREA,
        "caption_style": "big_word",
        "caption_words": _words(),
        "hook": {"text": "A hook", "start": 0.0, "end": 3.0},
        "ranges": [],
        **more,
    }


def test_a_final_is_exactly_the_frame_and_a_preview_only_has_its_shape():
    assert clip_checks.check_shape(1080, 1920, FRAME, "final")["ok"]
    assert not clip_checks.check_shape(1080, 1080, FRAME, "final")["ok"]
    assert not clip_checks.check_shape(720, 1281 * 2, FRAME, "final")["ok"]
    assert clip_checks.check_shape(720, 1280, FRAME, "preview")["ok"]
    assert not clip_checks.check_shape(1280, 720, FRAME, "preview")["ok"]


def test_a_clip_of_seventy_seconds_is_red_and_one_of_thirty_is_green():
    red = clip_checks.check_length(70.0)
    assert not red["ok"] and "70.0 s" in red["reason"] and "15 to 60" in red["reason"]
    assert clip_checks.check_length(30.0)["ok"]
    assert not clip_checks.check_length(9.0)["ok"]


def test_speech_that_starts_late_or_a_hook_that_starts_late_is_red():
    assert clip_checks.check_hook(_edit())["ok"]
    late = _edit(caption_words=_words(start=1.2))
    assert not clip_checks.check_hook(late)["ok"]
    assert not clip_checks.check_hook(_edit(hook={"text": "x", "start": 1.0, "end": 3.0}))["ok"]
    assert "no hook" in clip_checks.check_hook(_edit(hook=None))["reason"]


def test_every_word_must_be_in_the_cards_in_order():
    assert clip_checks.check_word_cards(_edit())["ok"]
    assert clip_checks.check_word_cards(_edit(caption_style=None))["ok"]
    cards = captions_ass.make_cards(
        [(w["text"], w["start"], w["end"]) for w in _words()], captions_ass.styles()["big_word"]
    )
    assert sum(len(card.words) for card in cards) == 6


def _range(mode="crop", crop=None, looks=None):
    return {
        "reframe": {
            "mode": mode,
            "size": [608, 1080],
            "crop": crop if crop is not None else [{"start": 0.0, "end": 4.0, "x": 700}],
            "looks": looks or [],
        }
    }


def test_a_crop_that_misses_the_face_is_red_and_one_that_holds_it_is_green():
    hold = [{"t": 1.0, "face": [800, 300, 200, 260]}, {"t": 2.0, "face": [820, 300, 200, 260]}]
    assert clip_checks.check_face_in_frame(_edit(ranges=[_range(looks=hold)]))["ok"]
    miss = [{"t": 1.0, "face": [100, 300, 200, 260]}, {"t": 2.0, "face": [120, 300, 200, 260]}]
    red = clip_checks.check_face_in_frame(_edit(ranges=[_range(looks=miss)]))
    assert not red["ok"] and "misses" in red["reason"]
    # A fitted picture holds everything
    assert clip_checks.check_face_in_frame(_edit(ranges=[_range("blur", [], miss)]))["ok"]


def test_a_following_crop_is_read_at_each_look():
    moving = [{"start": 0.0, "end": 4.0, "x": 100, "to_x": 900}]
    follow = [{"t": 0.0, "face": [100, 0, 200, 260]}, {"t": 4.0, "face": [900, 0, 200, 260]}]
    assert clip_checks.check_face_in_frame(_edit(ranges=[_range(crop=moving, looks=follow)]))["ok"]


def test_no_face_at_all_is_green_and_says_so_and_no_crop_says_that():
    said = clip_checks.check_face_in_frame(_edit(ranges=[_range(looks=[{"t": 1.0, "face": None}])]))
    assert said["ok"] and "No face was found" in said["reason"] and "no_face" in said["reason"]
    assert "not cropped" in clip_checks.check_face_in_frame(_edit())["reason"]


def test_captions_inside_the_safe_area_are_green_and_a_too_small_area_is_red(ctx):
    if not ffmpeg.has_filter("ass"):
        pytest.skip("this ffmpeg has no libass")
    assert clip_checks.check_captions_safe(_edit())["ok"]
    # A safe area that leaves no room for the words: the box goes outside it
    narrow = _edit(safe_area={"top": 250, "bottom": 480, "left": 500, "right": 500})
    red = clip_checks.check_captions_safe(narrow)
    assert not red["ok"] and "outside the safe area" in red["reason"]
