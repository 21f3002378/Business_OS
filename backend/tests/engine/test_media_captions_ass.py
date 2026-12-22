"""S41-05: big word-by-word captions as ASS. Cards, highlight, colours, safe area; a burn with
libass when this ffmpeg has it."""

import subprocess

import pytest

from app.engine.tools.media import captions_ass as ass
from app.engine.tools.media import edit_list, ffmpeg
from app.engine.tools.media.transcribe import Word

STYLE = ass.styles()["big_word"]
SAMPLE = [
    ("Hello", 0.0, 0.4),
    ("my", 0.45, 0.6),
    ("dear", 0.62, 0.9),
    ("friends.", 0.95, 1.4),
    ("Today", 1.5, 1.9),
    ("we", 1.95, 2.0),
    ("bake", 2.05, 2.5),
    ("bread", 4.0, 4.4),
]


def test_cards_obey_the_limits_break_at_pauses_and_sentence_ends_and_lose_no_word():
    cards = ass.make_cards(SAMPLE, STYLE)
    assert [each.text for each in cards] == ["Hello my dear", "friends.", "Today we bake", "bread"]
    assert all(len(each.words) <= STYLE["max_words"] for each in cards)
    assert [word for each in cards for word in each.words] == SAMPLE


def test_a_card_is_held_until_the_next_when_the_gap_is_small_but_not_when_it_is_big():
    cards = ass.make_cards(SAMPLE, STYLE)
    assert cards[0].end == pytest.approx(0.95)  # the next card starts 0.05 s later: held
    assert cards[2].end == pytest.approx(2.5)  # 1.5 s of quiet follows: not held


def test_one_dialogue_for_each_word_and_the_current_word_has_the_highlight_colour():
    text = ass.build_ass(
        SAMPLE[:3],
        frame=(1080, 1920),
        margins=ass.safe_margins(None),
        families={"caption": "Noto Sans", "hook": "Noto Sans"},
    )
    lines = [each for each in text.splitlines() if each.startswith("Dialogue")]
    assert len(lines) == 3
    highlight = ass.ass_colour(STYLE["highlight"])
    assert f"{{\\c{highlight}}}my" in lines[1] and f"{{\\c{highlight}}}Hello" not in lines[1]
    assert lines[0].count(highlight) == 1


def test_ass_colours_are_blue_green_red_and_the_alpha_is_in_front():
    assert ass.ass_colour("FFD400") == "&H0000D4FF"
    assert ass.ass_colour("000000", 0.6) == "&H99000000"


def test_the_style_places_the_text_inside_the_safe_area_and_the_hook_on_top():
    margins = ass.safe_margins(["instagram"])
    text = ass.build_ass(
        SAMPLE[:2],
        frame=(1080, 1920),
        margins=margins,
        families={"caption": "Noto Sans", "hook": "Noto Sans"},
        hook={"text": "Why bread rises", "start": 0, "end": 3},
    )
    assert "PlayResX: 1080" in text and "PlayResY: 1920" in text
    big = next(each for each in text.splitlines() if each.startswith("Style: Big"))
    assert big.endswith(f",2,65,162,{round(margins['bottom'] * 1920)},1")
    hook = next(each for each in text.splitlines() if each.startswith("Style: Hook"))
    assert f",8,65,162,{round(margins['top'] * 1920)},1" in hook
    assert any("Hook,,0,0,0,,Why bread rises" in each for each in text.splitlines())


def test_the_safe_margin_is_the_largest_of_each_side_over_the_platforms():
    both = ass.safe_margins(["instagram", "youtube"])
    assert both["right"] == 0.16 and both["bottom"] == 0.25 and both["top"] == 0.13
    assert ass.safe_margins(["nobody"]) == ass.safe_margins(None)


def test_a_hindi_word_is_written_as_it_is_and_braces_cannot_break_the_text():
    text = ass.build_ass(
        [("नमस्ते", 0.0, 0.5), ("{x}", 0.6, 1.0)],
        frame=(1080, 1920),
        margins=ass.safe_margins(None),
        families={"caption": "Noto Sans Devanagari", "hook": "Noto Sans"},
    )
    assert "नमस्ते" in text and "{x}" not in text and "(x)" in text


def test_the_words_of_the_output_are_the_ones_the_captions_use():
    words = [Word(text="a", start=1.0, end=1.4), Word(text="b", start=5.0, end=5.4)]
    ranges = [
        {"start": 0.0, "end": 2.0, "out_start": 0.0},
        {"start": 4.0, "end": 6.0, "out_start": 2.0},
    ]
    got = edit_list.words_out(words, ranges)
    assert [(w[0], w[3]) for w in got] == [("a", 0), ("b", 1)]
    assert got[1][1] == pytest.approx(3.0) and got[1][2] == pytest.approx(3.4)


def test_the_fonts_that_libass_used_are_read_from_its_log():
    log = (
        "[Parsed_ass_0] fontselect: (Arial, 700, 0) -> Arial-BoldMT, 0, ArialMT\n"
        "[Parsed_ass_0] Glyph 0x928 not found, selecting one more font\n"
        "[Parsed_ass_0] fontselect: (Arial, 700, 0) -> NirmalaUI-Bold, 0, NirmalaUI-Bold\n"
    )
    assert ass.families_used(log) == [
        "Arial-BoldMT, 0, ArialMT",
        "NirmalaUI-Bold, 0, NirmalaUI-Bold",
    ]


def test_a_burn_with_libass_makes_a_picture_and_the_log_names_the_font(ctx, tmp_path):
    from app.engine.tools.media import render

    if not ffmpeg.has_filter("ass"):
        pytest.skip("this ffmpeg has no libass")

    font = render.find_font("Hello", bold=True)
    text = ass.build_ass(
        [("Hello", 0.0, 1.0), ("world", 1.0, 2.0)],
        frame=(360, 640),
        margins=ass.safe_margins(None),
        families={"caption": render.family_of(font.path), "hook": render.family_of(font.path)},
    )
    filtergraph = ass.prepare_burn(tmp_path, text, [font.path])
    done = subprocess.run(
        [ffmpeg.ffmpeg_path(), "-hide_banner", "-v", "verbose", "-f", "lavfi", "-i",
         "color=c=black:s=360x640:d=2:r=10", "-vf", filtergraph, "-frames:v", "20", "out.mp4"],
        cwd=tmp_path, capture_output=True, text=True, check=False,
    )  # fmt: skip
    assert done.returncode == 0 and (tmp_path / "out.mp4").exists()
    assert ass.families_used(done.stderr)


def test_a_typed_correction_replaces_the_words_and_shares_the_time_by_letters():
    words = [
        {"text": "we", "start": 0.0, "end": 0.5},
        {"text": "bake", "start": 0.5, "end": 1.0},
        {"text": "bred", "start": 1.0, "end": 2.0},
    ]
    got, done = ass.replace_words(words, "bake bred", "bake fresh bread")
    assert done and [each["text"] for each in got] == ["we", "bake", "fresh", "bread"]
    assert got[1]["start"] == 0.5 and got[-1]["end"] == pytest.approx(2.0)
    assert all(a["end"] == pytest.approx(b["start"]) for a, b in zip(got, got[1:], strict=False))
    assert ass.replace_words(words, "not there", "x") == (words, False)


def test_a_render_burns_the_big_captions_and_names_the_fonts_it_used(ctx, tmp_path):
    import cv2
    from media import needs_ffmpeg  # noqa: F401

    from app.engine.tools.media import render

    if not ffmpeg.has_filter("ass"):
        pytest.skip("this ffmpeg has no libass")
    source = tmp_path / "in.mp4"
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", "color=c=black:s=360x640:r=25:d=3",
         "-f", "lavfi", "-i", "sine=frequency=300:sample_rate=48000:duration=3",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source)]
    )  # fmt: skip
    edit = {
        "ranges": [{"source": "v", "start": 0.0, "end": 3.0, "out_start": 0, "out_end": 3}],
        "fade_seconds": 0.03,
        "loudness": -14,
        "total": 3.0,
        "caption_style": "big_word",
        "caption_words": [{"text": "Hello", "start": 0.2, "end": 1.4}],
    }  # fmt: skip
    made = render.render(edit, {"v": source}, tmp_path / "out.mp4", work=tmp_path / "work")
    plain = {key: value for key, value in edit.items() if not key.startswith("caption")}
    render.render(plain, {"v": source}, tmp_path / "plain.mp4", work=tmp_path / "work2")
    assert made["caption_fonts_used"]
    ffmpeg.run_ffmpeg(["-ss", "0.8", "-i", str(tmp_path / "out.mp4"), "-frames:v", "1",
                       str(tmp_path / "burnt.png")])  # fmt: skip
    ffmpeg.run_ffmpeg(["-ss", "0.8", "-i", str(tmp_path / "plain.mp4"), "-frames:v", "1",
                       str(tmp_path / "bare.png")])  # fmt: skip
    burnt = cv2.imread(str(tmp_path / "burnt.png"), cv2.IMREAD_GRAYSCALE)
    bare = cv2.imread(str(tmp_path / "bare.png"), cv2.IMREAD_GRAYSCALE)
    assert int(bare.max()) < 40 and int(burnt.max()) > 200
    # The words stand in the lower half, inside the safe area (not in the bottom quarter)
    rows = (burnt > 200).any(axis=1).nonzero()[0]
    assert rows.min() > burnt.shape[0] * 0.5 and rows.max() < burnt.shape[0] * 0.8
