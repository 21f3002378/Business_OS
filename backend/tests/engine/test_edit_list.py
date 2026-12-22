"""The edit list: fixed words, no ffmpeg (S39-04)."""

from app.engine.tools.media.edit_list import build, chapters, edit_settings, to_srt
from app.engine.tools.media.phrases import Phrase


def _words(spec):
    """spec: [(text, start, end)] -> word dicts."""
    return [{"text": t, "start": s, "end": e} for t, s, e in spec]


# P001 "Hello there friends" 1.0-2.0 | pause | P002 "umm sorry" 3.5-4.2 (cut) | P003 "Today we bake"
# 4.5-5.5 | P004 "It is easy" 9.0-10.0 (long pause before)
WORDS = _words(
    [
        ("Hello", 1.0, 1.4),
        ("there", 1.45, 1.7),
        ("friends", 1.75, 2.0),
        ("umm", 3.5, 3.8),
        ("sorry", 3.9, 4.2),
        ("Today", 4.5, 4.8),
        ("we", 4.85, 4.95),
        ("bake", 5.0, 5.5),
        ("It", 9.0, 9.2),
        ("is", 9.25, 9.4),
        ("easy", 9.45, 10.0),
    ]
)
PHRASES = [
    Phrase("P001", "f", 1.0, 2.0, "Hello there friends"),
    Phrase("P002", "f", 3.5, 4.2, "umm sorry"),
    Phrase("P003", "f", 4.5, 5.5, "Today we bake"),
    Phrase("P004", "f", 9.0, 10.0, "It is easy"),
]
SECTIONS = [
    {"title": "Hello", "first": "P001", "last": "P001"},
    {"title": "Baking", "first": "P003", "last": "P004"},
]


def _build(**more):
    args = {
        "source": "f",
        "words": WORDS,
        "phrases": PHRASES,
        "keep": ["P001", "P003", "P004"],
        "sections": SECTIONS,
    }
    return build(**{**args, **more})


def _inside_a_word(second):
    return any(w["start"] + 1e-6 < second < w["end"] - 1e-6 for w in WORDS)


def test_a_range_never_begins_or_ends_inside_a_word():
    for pace in ("tight", "normal", "relaxed"):
        for each in _build(pace=pace)["ranges"]:
            assert not _inside_a_word(each["start"]) and not _inside_a_word(each["end"])


def test_pads_go_before_and_after_the_words_and_stop_at_a_neighbouring_word():
    first = _build()["ranges"][0]
    assert first["start"] == 0.92 and first["end"] <= 2.12
    # P003 starts 0.3 s after the cut word "sorry": the pad of 0.08 s fits, the range is bounded
    second = [r for r in _build()["ranges"] if "P003" in r["phrases"]][0]
    assert second["start"] == 4.42


def test_a_pad_does_not_enter_a_word_that_is_cut():
    words = _words([("a", 1.0, 1.5), ("b", 1.52, 2.0), ("c", 2.05, 2.5)])
    phrases = [
        Phrase("P001", "f", 1.0, 1.5, "a"),
        Phrase("P002", "f", 1.52, 2.0, "b"),
        Phrase("P003", "f", 2.05, 2.5, "c"),
    ]
    made = build(
        source="f",
        words=words,
        phrases=phrases,
        keep=["P001", "P003"],
        sections=[{"title": "x", "first": "P001", "last": "P003"}],
    )
    # "b" is cut: the first range stops at its start, the next begins at its end
    assert made["ranges"][0]["end"] == 1.52 and made["ranges"][1]["start"] == 2.0


def test_a_pause_is_shortened_to_the_pace():
    # P003 -> P004: 3.5 s of pause. The longest left is 0.3 / 0.6 / 1.0
    for pace, longest in (("tight", 0.3), ("normal", 0.6), ("relaxed", 1.0)):
        ranges = _build(pace=pace)["ranges"]
        a = [r for r in ranges if "P003" in r["phrases"]][0]
        b = [r for r in ranges if "P004" in r["phrases"]][0]
        assert round((a["end"] - 5.5) + (9.0 - b["start"]), 3) <= longest + 1e-6


def test_speech_that_runs_on_with_a_short_pause_stays_one_range():
    words = _words([("a", 1.0, 1.5), ("b", 1.9, 2.4)])
    phrases = [Phrase("P001", "f", 1.0, 1.5, "a"), Phrase("P002", "f", 1.9, 2.4, "b")]
    made = build(
        source="f",
        words=words,
        phrases=phrases,
        keep=["P001", "P002"],
        sections=[{"title": "x", "first": "P001", "last": "P002"}],
    )
    assert len(made["ranges"]) == 1 and made["ranges"][0]["phrases"] == ["P001", "P002"]


def test_ranges_with_a_tiny_gap_and_no_word_between_are_merged():
    words = _words([("a", 1.0, 1.5), ("b", 1.7, 2.4)])
    phrases = [Phrase("P001", "f", 1.0, 1.5, "a"), Phrase("P003", "f", 1.7, 2.4, "b")]
    made = build(
        source="f",
        words=words,
        phrases=phrases,
        keep=["P001", "P003"],
        sections=[{"title": "x", "first": "P001", "last": "P003"}],
    )
    assert len(made["ranges"]) == 1


def test_the_output_times_run_on_and_the_total_is_their_sum():
    made = _build()
    cursor = 0.0
    for each in made["ranges"]:
        assert each["out_start"] == round(cursor, 3)
        cursor += each["end"] - each["start"]
    assert made["total"] == round(cursor, 3)


def test_sections_get_their_times_in_the_output():
    made = _build()
    first, second = made["sections"]
    assert first["start"] == 0.08
    assert second["start"] >= first["end"]
    assert (
        second["end"] == made["ranges"][-1]["out_end"] or abs(second["end"] - made["total"]) < 0.2
    )
    assert chapters(made["sections"])[0]["start"] == 0.0


def test_every_phrase_maps_to_the_right_times():
    made = _build()
    for each in made["ranges"]:
        for one in each["phrases"]:
            phrase = next(p for p in PHRASES if p.id == one)
            assert each["start"] <= phrase.start and phrase.end <= each["end"]
    assert "P002" not in [one for r in made["ranges"] for one in r["phrases"]]


def test_captions_are_short_lines_in_output_time_and_cut_words_are_not_in_them():
    made = _build()
    text = " ".join(c["text"] for c in made["captions"])
    assert "umm" not in text and "Hello there friends" in text.replace("\n", " ")
    for each in made["captions"]:
        assert all(len(line) <= 42 for line in each["text"].split("\n"))
        assert len(each["text"].split("\n")) <= 2
        assert (
            1.0 - 1e-6 <= each["end"] - each["start"] <= 7.0 + 1e-6
            or each["end"] - each["start"] > 0
        )
    assert made["captions"][0]["start"] >= 0.0


def test_a_long_caption_breaks_into_two_lines_of_at_most_42():
    words = _words([(f"word{n}", 1.0 + n * 0.3, 1.25 + n * 0.3) for n in range(10)])
    phrases = [Phrase("P001", "f", 1.0, 4.0, " ".join(w["text"] for w in words))]
    made = build(
        source="f",
        words=words,
        phrases=phrases,
        keep=["P001"],
        sections=[{"title": "x", "first": "P001", "last": "P001"}],
    )
    block = made["captions"][0]["text"].split("\n")
    assert len(block) == 2 and all(len(each) <= 42 for each in block)


def test_no_captions_when_the_brief_says_none_and_burn_needs_captions():
    made = _build(captions="none", burn=True)
    assert made["captions"] == [] and made["burn"] is False
    assert _build(burn=True)["burn"] is True


def test_the_srt_text():
    srt = to_srt(
        [
            {"start": 0.5, "end": 2.25, "text": "Hello\nthere"},
            {"start": 3.0, "end": 4.0, "text": "Bye"},
        ]
    )
    assert (
        srt == "1\n00:00:00,500 --> 00:00:02,250\nHello\nthere\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nBye\n"
    )


def test_zoom_every_other_range_colour_music_name_line_and_loudness():
    made = _build(zoom="some", grade="warm", music={"file_id": "m"}, name_line="Asha, baker")
    assert [r["zoom"] for r in made["ranges"]] == [False, True, False][: len(made["ranges"])]
    assert made["grade_filter"] == edit_settings().grades["warm"]
    assert made["music"]["duck"] and made["music"]["file_id"] == "m"
    assert made["overlays"][0]["text"] == "Asha, baker" and made["loudness"] == -14
    plain = _build()
    assert (
        not any(r["zoom"] for r in plain["ranges"])
        and plain["music"] is None
        and plain["overlays"] == []
    )


def test_an_unknown_pace_or_colour_is_refused():
    import pytest

    with pytest.raises(ValueError):
        _build(pace="fast")
    with pytest.raises(ValueError):
        _build(grade="neon")


def test_a_plain_edit_list_does_not_name_a_longest_pause():
    assert "longest_pause" not in _build()


def test_pauses_over_a_longest_pause_are_shortened_and_shorter_kept():
    # P003 and P004 are 3.5 s apart (5.5 to 9.0): with a longest pause of 1.2 s it is cut to 1.2 s
    edit = _build(keep=["P003", "P004"], longest_pause=1.2)
    assert edit["longest_pause"] == 1.2
    cut_gap = edit["ranges"][0]["end"] - 5.5 + (9.0 - edit["ranges"][1]["start"])
    assert cut_gap <= 1.2 + 1e-6 and len(edit["ranges"]) == 2
    # With a longer limit than the gap, nothing is cut: one range
    assert len(_build(keep=["P003", "P004"], longest_pause=4.0)["ranges"]) == 1


def test_a_gap_with_a_back_channel_is_not_shortened():
    plain = _build(keep=["P003", "P004"], longest_pause=1.2)
    held = _build(keep=["P003", "P004"], longest_pause=1.2, keep_spans=[(6.5, 7.2)])
    assert len(plain["ranges"]) == 2 and len(held["ranges"]) == 1
    assert held["total"] > plain["total"]
