"""The cameras of a talk of several people: pure code, fixed turns, no ffmpeg (S42-06)."""

import random

from app.engine.tools.media.cameras import (
    CameraRules,
    apply_cameras,
    choose_cameras,
    turns_in_output_time,
    with_still,
)
from app.engine.tools.media.phrases import Phrase
from app.packs.video.reviewing import _phrase_at

RULES = CameraRules(
    switch_at_least=1.5,
    wide_every=45,
    wide_seconds=3.0,
    overlap_to_wide_after=1.0,
    snap_to_pause_within=0.3,
)
NAMES = {"T1": "Vikram", "T2": "Asha", "T3": "Ravi"}


def _camera(file_id, who, starts_at=0.0, length=3600.0, in_step=True, left_out=False):
    return {
        "file_id": file_id,
        "who": who,
        "starts_at": starts_at,
        "length": length,
        "in_step": in_step,
        "left_out": left_out,
    }


CAMERAS = [_camera("cam_a", "Vikram"), _camera("cam_b", "Asha"), _camera("cam_wide", "wide")]


def _turn(start, end, speaker, others=()):
    return {"start": start, "end": end, "speaker": speaker, "with": list(others)}


def _one_range(total):
    return [{"source": "main", "start": 0.0, "end": total, "out_start": 0.0, "out_end": total}]


def _choose(turns, total, cameras=CAMERAS, gaps=None, ranges=None):
    ranges = ranges or _one_range(total)
    return choose_cameras(
        turns_in_output_time(turns, ranges),
        cameras,
        total,
        RULES,
        gaps,
        names=NAMES,
        ranges=ranges,
    )


def _shot_at(shots, second):
    return next(each for each in shots if each["start"] <= second < each["end"])


def _main_second(ranges, second):
    for each in ranges:
        if each["out_start"] <= second <= each["out_end"]:
            return each["start"] + second - each["out_start"]
    raise AssertionError(second)


def test_camera_follows_the_speaker():
    turns = [_turn(0, 10, "T1"), _turn(10, 20, "T2"), _turn(20, 30, "T1")]
    shots = _choose(turns, 30.0)
    assert [(each["start"], each["end"], each["camera"]) for each in shots] == [
        (0.0, 10.0, "cam_a"),
        (10.0, 20.0, "cam_b"),
        (20.0, 30.0, "cam_a"),
    ]
    assert {each["why"] for each in shots} == {"speaker"}


def test_a_short_interjection_does_not_switch():
    turns = [_turn(0, 10, "T1"), _turn(10, 10.8, "T2"), _turn(10.8, 20, "T1")]
    shots = _choose(turns, 20.0)
    assert [(each["start"], each["end"], each["camera"]) for each in shots] == [
        (0.0, 20.0, "cam_a")
    ]


def test_long_overlap_goes_wide_short_overlap_does_not():
    turns = [
        _turn(0, 10, "T1"),
        _turn(10, 12, "T1", ["T2"]),  # two at once for 2 s: wide
        _turn(12, 20, "T2"),
        _turn(20, 20.5, "T2", ["T1"]),  # two at once for 0.5 s: no switch
        _turn(20.5, 30, "T1"),
    ]
    shots = _choose(turns, 30.0)
    wide = _shot_at(shots, 11.0)
    assert (wide["start"], wide["end"], wide["camera"], wide["why"]) == (
        10.0,
        12.0,
        "cam_wide",
        "overlap",
    )
    assert _shot_at(shots, 20.2)["camera"] == "cam_b"
    assert _shot_at(shots, 25.0)["camera"] == "cam_a"
    assert [each["camera"] for each in shots].count("cam_wide") == 1


def test_wide_shot_at_least_every_45_s_in_a_long_turn():
    turns = [_turn(0, 120, "T1")]
    # A short pause every 2 s, and two long ones near the times the wide shots are due
    gaps = [(t + 1.9, t + 2.0) for t in range(0, 118, 2)]
    long_pauses = [(47.0, 47.6), (96.9, 97.7)]
    gaps = sorted([g for g in gaps if not any(a - 1 < g[0] < b + 1 for a, b in long_pauses)])
    gaps = sorted(gaps + long_pauses)
    shots = _choose(turns, 120.0, gaps=gaps)
    wides = [each for each in shots if each["camera"] == "cam_wide"]
    assert len(wides) == 2
    for each in wides:
        assert each["why"] == "wide_every"
        # Three seconds of wide; its end may move to a pause within reach (0.3 s, then a frame)
        assert abs(each["end"] - each["start"] - 3.0) <= 0.3 + 0.04 + 1e-9
        # The wide shot starts in one of the long pauses
        assert any(a <= each["start"] <= b for a, b in long_pauses)
    assert wides[0]["start"] <= 45 + 5
    assert wides[1]["start"] - wides[0]["end"] <= 45 + 5
    assert all(each["camera"] == "cam_a" for each in shots if each not in wides)


def test_no_wide_camera_no_wide_rule():
    turns = [_turn(0, 120, "T1")]
    cameras = [_camera("cam_a", "Vikram"), _camera("cam_b", "Asha")]
    shots = _choose(turns, 120.0, cameras=cameras, gaps=[(47.0, 47.6)])
    assert [(each["start"], each["end"], each["camera"]) for each in shots] == [
        (0.0, 120.0, "cam_a")
    ]
    # A long overlap without a wide camera stays on its speaker
    overlap = [_turn(0, 10, "T1"), _turn(10, 14, "T1", ["T2"]), _turn(14, 30, "T2")]
    shots = _choose(overlap, 30.0, cameras=cameras)
    assert "cam_wide" not in {each["camera"] for each in shots}
    assert _shot_at(shots, 12.0)["camera"] == "cam_a"


def test_no_shot_shorter_than_1_5_s():
    chance = random.Random(42)
    turns, gaps, now = [], [], 0.0
    while now < 600:
        length = chance.uniform(0.2, 12.0)
        speaker = chance.choice(["T1", "T2", "T3"])
        others = []
        if chance.random() < 0.2:
            others = [chance.choice([k for k in NAMES if k != speaker])]
        turns.append(_turn(round(now, 3), round(min(now + length, 600), 3), speaker, others))
        for _ in range(int(length // 1.5)):
            at = chance.uniform(now, now + length)
            gaps.append((round(at, 3), round(at + chance.uniform(0.05, 0.6), 3)))
        now += length + (chance.uniform(0.1, 2.0) if chance.random() < 0.3 else 0.0)
    gaps = sorted(gaps)
    joined = []
    for left, right in gaps:
        if joined and left <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(joined[-1][1], right))
        else:
            joined.append((left, right))
    cameras = [*CAMERAS, _camera("cam_c", "Ravi")]
    shots = _choose(turns, 600.0, cameras=cameras, gaps=joined)
    assert len(shots) > 20
    assert shots[0]["start"] == 0.0 and shots[-1]["end"] == 600.0
    for before, after in zip(shots, shots[1:], strict=False):
        assert before["end"] == after["start"]
        assert before["camera"] != after["camera"]
    for each in shots:
        assert each["end"] - each["start"] >= 1.5 - 1e-9, each
        assert each["why"] in ("speaker", "overlap", "wide_every", "held", "no_camera")
    assert any(each["why"] == "wide_every" for each in shots)


def test_camera_outside_its_recording_is_not_used():
    # cam_b started 1.3 s after the sound and stopped at 16.3 s of the main clock
    cameras = [
        _camera("cam_a", "Vikram"),
        _camera("cam_b", "Asha", starts_at=1.3, length=15.0),
        _camera("cam_wide", "wide"),
        _camera("cam_late", "Vikram", in_step=False),
    ]
    ranges = [
        {"source": "main", "start": 0.0, "end": 10.0, "out_start": 0.0, "out_end": 10.0},
        {"source": "main", "start": 12.0, "end": 30.0, "out_start": 10.0, "out_end": 28.0},
    ]
    turns = [_turn(0, 8, "T2"), _turn(8, 14, "T1"), _turn(14, 30, "T2")]
    shots = _choose(turns, 28.0, cameras=cameras, ranges=ranges)
    assert "cam_late" not in {each["camera"] for each in shots}
    for each in shots:
        if each["camera"] == "cam_b":
            assert _main_second(ranges, each["start"]) >= 1.3 - 1e-3
            assert _main_second(ranges, each["end"]) <= 16.3 + 1e-3
    assert _shot_at(shots, 0.5)["camera"] == "cam_wide"
    assert _shot_at(shots, 4.0)["camera"] == "cam_b"
    assert _shot_at(shots, 13.0)["camera"] == "cam_b"
    late = _shot_at(shots, 20.0)
    assert (late["camera"], late["why"]) == ("cam_wide", "no_camera")


def test_switches_land_on_whole_frames_and_pieces_add_up():
    ranges, out = [], 0.0
    for start, end in [(0.137, 7.911), (9.402, 21.263), (23.07, 33.519), (35.0, 48.777)]:
        ranges.append(
            {
                "source": "main",
                "start": start,
                "end": end,
                "out_start": round(out, 3),
                "out_end": round(out + end - start, 3),
                "phrases": ["P1"],
                "zoom": False,
            }
        )
        out += end - start
    total = round(out, 3)
    turns = [
        _turn(0.137, 5.013, "T1"),
        _turn(5.013, 12.377, "T2"),
        _turn(12.377, 26.51, "T1"),
        _turn(26.51, 40.004, "T2"),
        _turn(40.004, 48.777, "T1"),
    ]
    gaps = [(4.95, 5.2), (11.1, 11.35)]
    shots = _choose(turns, total, gaps=gaps, ranges=ranges)
    assert len(shots) >= 4
    for each in shots[1:]:
        frames = each["start"] * 25
        assert abs(frames - round(frames)) < 1e-6
    assert shots[-1]["end"] == total
    edit = {"source": "main", "ranges": ranges, "total": total, "fade_seconds": 0.03}
    made = apply_cameras(edit, shots, CAMERAS)
    pieces = made["ranges"]
    assert len(pieces) > len(ranges)
    assert abs(sum(p["out_end"] - p["out_start"] for p in pieces) - total) <= 0.001
    assert abs(sum(p["end"] - p["start"] for p in pieces) - total) <= 0.001
    for before, after in zip(pieces, pieces[1:], strict=False):
        assert before["out_end"] == after["out_start"]
        if before["end"] == after["start"]:
            # A split inside a range: the sound goes on without a fade
            assert before.get("split_after") and after.get("split_before")
    assert not pieces[0].get("split_before") and not pieces[-1].get("split_after")
    assert all(p["source"] == "main" and p["picture"]["file_id"] for p in pieces)
    # The input stays as it was
    assert edit["ranges"] == ranges and "picture" not in ranges[0]


def test_ranges_keep_the_main_clock_and_the_review_finds_the_phrase():
    cameras = [_camera("cam_a", "Vikram"), _camera("cam_b", "Asha", starts_at=1.3)]
    edit = {
        "source": "main",
        "ranges": [
            {
                "source": "main",
                "start": 10.0,
                "end": 30.0,
                "out_start": 0.0,
                "out_end": 20.0,
                "phrases": ["P1", "P2"],
            }
        ],
        "total": 20.0,
    }
    shots = [
        {"start": 0.0, "end": 8.0, "camera": "cam_a", "why": "speaker"},
        {"start": 8.0, "end": 20.0, "camera": "cam_b", "why": "speaker"},
    ]
    made = apply_cameras(edit, shots, cameras)
    first, second = made["ranges"]
    assert (first["start"], first["end"], first["out_start"], first["out_end"]) == (
        10.0,
        18.0,
        0.0,
        8.0,
    )
    assert (second["start"], second["end"], second["out_start"], second["out_end"]) == (
        18.0,
        30.0,
        8.0,
        20.0,
    )
    assert first["source"] == second["source"] == "main"
    assert first["picture"] == {"file_id": "cam_a", "shift": 0.0}
    assert second["picture"] == {"file_id": "cam_b", "shift": -1.3}
    assert first["split_after"] and second["split_before"]
    assert "split_before" not in first and "split_after" not in second
    phrases = [Phrase("P1", "main", 10.0, 17.0, "First"), Phrase("P2", "main", 20.0, 30.0, "Two")]
    assert _phrase_at(made, phrases, 12.0).id == "P2"
    assert _phrase_at(made, phrases, 3.0).id == "P1"
    # One video only: no cameras, the edit list as it was
    assert apply_cameras(edit, shots, []) == edit


def test_sound_only_gets_a_still_and_chapter_titles():
    edit = {
        "source": "main",
        "ranges": [],
        "sections": [
            {"title": "Hello", "first": "P1", "last": "P3", "start": 0.4, "end": 60.0},
            {"title": "Money", "first": "P4", "last": "P9", "start": 60.0, "end": 62.0},
            {"title": "Last words", "first": "P10", "last": "P12", "start": 62.0, "end": 64.5},
        ],
        "overlays": [{"text": "Vikram and Asha", "start": 0.0, "end": 3.0}],
        "total": 64.5,
    }
    made = with_still(edit, "111827", [1920, 1080])
    assert made["still"] == {"colour": "111827", "frame": [1920, 1080]}
    assert made["overlays"] == [
        {"text": "Vikram and Asha", "start": 0.0, "end": 3.0},
        {"text": "Hello", "start": 0.0, "end": 4.0},
        {"text": "Money", "start": 60.0, "end": 62.0},
        {"text": "Last words", "start": 62.0, "end": 64.5},
    ]
    assert "still" not in edit and len(edit["overlays"]) == 1
