"""S41-09: thumbnails from real frames, by code. Candidates from an ffmpeg-made video with a
blurred half and a sharp half; the rules of the choice; the brand colour; the 1280x720 picture
with its band and at most four words. No real footage, no model."""

import pytest
from media import needs_ffmpeg

from app.engine.tools import jobs
from app.engine.tools.media import ffmpeg, reframe, render, thumbs
from app.engine.tools.media.thumbs import Look

cv2 = pytest.importorskip("cv2")


@pytest.fixture
def inside(app):
    with app.app_context():
        yield


def settings(**more):
    return thumbs.thumb_settings().model_copy(update=more)


def _half_blurred(path):
    """10 seconds: the first 5 blurred, the last 5 sharp."""
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:d=5",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:d=5",
            "-filter_complex", "[0]boxblur=12:3[a];[a][1]concat=n=2:v=1:a=0[v]",
            "-map", "[v]", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
            str(path),
        ]
    )  # fmt: skip
    return path


def _grey(path, size="1920x1080"):
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", f"color=c=gray:size={size}:rate=25:d=2",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(path),
        ]
    )  # fmt: skip
    return path


# --- the choice, pure code ----------------------------------------------------------------------


def _look(t, sharpness, light=0.5, face=None):
    return Look(t, "v", sharpness, light, face)


def test_the_choice_takes_sharp_lit_looks_with_a_face_spread_over_the_video(inside):
    looks = [_look(n, 100 + n, face=(0.4, 0.2, 0.2, 0.3)) for n in range(12)]
    looks[11] = _look(11, 500, light=0.1)  # sharpest, but too dark
    looks[10] = _look(10, 400)  # sharp, but no face while others have one
    chosen, median = thumbs.choose(looks, settings())
    times = [each.t for each in chosen]
    assert 10 not in times and 11 not in times
    assert all(each.sharpness >= median for each in chosen)
    assert times == sorted(times) and len(set(t * 6 // 12 for t in times)) == len(times)


def test_without_any_face_the_sharpest_of_each_part_is_taken(inside):
    looks = [_look(n, 100 + (n % 2) * 50) for n in range(12)]
    chosen, _ = thumbs.choose(looks, settings())
    assert [each.t for each in chosen] == [1, 3, 5, 7, 9, 11]
    assert thumbs.choose([], settings()) == ([], 0.0)


def test_the_spans_keep_away_from_the_cuts():
    ranges = [{"source": "v", "start": 2, "end": 6}, {"source": "v", "start": 8, "end": 8.8}]
    assert thumbs.spans_of(ranges, 0.5) == [("v", 2.5, 5.5)]


# --- candidates from a video ----------------------------------------------------------------------


@needs_ffmpeg
def test_all_candidates_come_from_the_sharp_half_spread_over_time(inside, tmp_path):
    path = _half_blurred(tmp_path / "half.mp4")
    readers = {"v": reframe.frame_reader(path, (640, 360), 640)}
    wanted = settings()
    spans = thumbs.spans_of([{"source": "v", "start": 0, "end": 10}], wanted.edge_seconds)
    looks = thumbs.look_at(spans, readers, None, wanted)
    assert len(looks) == 9 and looks[0].t == 0.5
    chosen, median = thumbs.choose(looks, wanted)
    assert len(chosen) >= 2
    assert all(each.t > 5 for each in chosen), [each.t for each in chosen]
    assert [each.t for each in chosen] == sorted({each.t for each in chosen})
    made = thumbs.write_candidates(chosen, readers, tmp_path / "thumbs", wanted)
    assert [each["id"] for each in made] == [f"C{n}" for n in range(1, len(chosen) + 1)]
    picture = cv2.imread(str(tmp_path / "thumbs" / "C1.jpg"))
    assert picture.shape == (270, 480, 3)
    assert made[0]["sharpness"] >= median and made[0]["face"] is None


# --- the brand colour -----------------------------------------------------------------------------


def test_the_colour_is_read_from_a_code_or_a_name(inside):
    assert thumbs.colour_of("our colour is #e11d48, and white") == "E11D48"
    assert thumbs.colour_of("Red and gold") == "DC2626"
    assert thumbs.colour_of("laal") == "DC2626"
    assert thumbs.colour_of("facade") == thumbs.colour_of("") == "1F2937"
    assert thumbs.text_colour("F9FAFB") == "111111" and thumbs.text_colour("1F2937") == "FFFFFF"


def test_the_crop_follows_the_face():
    wide, upright = (1920, 1080), (1080, 1920)
    assert thumbs.crop_box(wide, (1280, 720), None) == (1280, 720, 0, 0)
    scaled_w, _, x, _ = thumbs.crop_box(wide, upright, [0.8, 0.3, 0.1, 0.2])
    assert scaled_w == 3414 and x == scaled_w - 1080
    assert thumbs.crop_box(wide, upright, None)[2] == (3414 - 1080) // 2


# --- the picture ----------------------------------------------------------------------------------


def _band_pixel(path):
    picture = cv2.imread(str(path))
    assert picture.shape[:2] == (720, 1280)
    blue, green, red = (int(each) for each in picture[705, 20])
    return red, green, blue


def _near(have, want, alpha=0.85, under=128, tolerance=22):
    expected = [alpha * each + (1 - alpha) * under for each in want]
    return all(abs(h - e) <= tolerance for h, e in zip(have, expected, strict=True))


@needs_ffmpeg
@pytest.mark.parametrize(("brief", "rgb"), [("#E11D48", (225, 29, 72)), ("red", (220, 38, 38))])
def test_the_thumbnail_is_1280x720_with_the_brand_colour(inside, tmp_path, brief, rgb):
    source = _grey(tmp_path / "grey.mp4")
    target = tmp_path / "thumb.jpg"
    wanted = settings()
    thumbs.make_picture(
        source,
        1.0,
        target,
        source_size=(1920, 1080),
        size=(1280, 720),
        face=None,
        colour=thumbs.colour_of(brief),
        text="",
        font=None,
        work=tmp_path,
        settings=wanted,
    )
    assert _near(_band_pixel(target), rgb), _band_pixel(target)
    lines = thumbs.check_picture(target, (1280, 720), "", 5, 4, wanted)
    assert all(each["ok"] for each in lines)
    assert not thumbs.check_picture(target, (1080, 1920), "", 3, 4, wanted)[0]["ok"]


@needs_ffmpeg
def test_words_are_drawn_and_five_words_are_refused(inside, tmp_path):
    try:
        font = render.find_font("Grow tomatoes", bold=True).path
    except jobs.JobFailed:
        pytest.skip("this machine has no font")
    source = _grey(tmp_path / "grey.mp4")
    wanted = settings()

    def make(text, name):
        return thumbs.make_picture(
            source,
            1.0,
            tmp_path / name,
            source_size=(1920, 1080),
            size=(1280, 720),
            face=None,
            colour="1F2937",
            text=text,
            font=font,
            work=tmp_path,
            settings=wanted,
        )

    done = make("Grow tomatoes", "words.jpg")
    assert done["font_px"] == 86
    plain = cv2.imread(str(tmp_path / "words.jpg"))
    # White letters in the band
    assert (plain[480:720, :, :].min(axis=2) > 200).sum() > 500
    long = make("Four longer words here", "long.jpg")
    assert long["font_px"] < done["font_px"]
    with pytest.raises(jobs.JobFailed, match="at most 4 words"):
        make("One two three four five", "five.jpg")
    lines = thumbs.check_picture(tmp_path / "words.jpg", (1280, 720), "a b c d e", 5, 4, wanted)
    assert [each["ok"] for each in lines] == [True, False, True]


def test_a_dark_video_still_gives_candidates_from_its_sharpest_looks(inside):
    looks = [_look(n, 100 + (n % 2) * 50, light=0.1) for n in range(12)]
    chosen, _ = thumbs.choose(looks, settings())
    assert [each.t for each in chosen] == [1, 3, 5, 7, 9, 11]
    assert thumbs.dark_video(looks, settings()) is True
    assert thumbs.dark_video([_look(0, 100)], settings()) is False
