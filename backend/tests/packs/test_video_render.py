"""S39-05 and S39-06: render a cut with ffmpeg, then check it by code. Sample media only, made
by ffmpeg in the test's own folder."""

import uuid

import pytest
from media import clip, needs_ffmpeg
from studio import USER

from app.engine.tools import jobs
from app.engine.tools.media import check, ffmpeg, render, store, uploads
from app.engine.tools.media.edit_list import build
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.models.media import MediaFile, MediaTranscript
from app.packs.video import rendering
from app.packs.video.models import VideoCut

pytestmark = needs_ffmpeg

# Tone (speech) 0-6 s, quiet, tone 7.5-9 s, quiet, tone 10-14.5 s
SPOKEN = ((0.0, 6.0), (7.5, 9.0), (10.0, 14.5))
PHRASES = [
    Phrase("P001", "f", 0.2, 5.8, ""),
    Phrase("P002", "f", 7.6, 8.9, ""),
    Phrase("P003", "f", 10.1, 13.9, ""),
]
NAMES = ("alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel")


def _words():
    made, number = [], 0
    for phrase in PHRASES:
        start = phrase.start
        while start + 0.4 <= phrase.end + 1e-6:
            made.append({"text": NAMES[number % len(NAMES)], "start": start, "end": start + 0.4})
            start, number = round(start + 0.5, 3), number + 1
        made[-1]["end"] = phrase.end
    return made


def _talk(path):
    """A picture all the time, and tones where somebody would be talking."""
    parts, inputs, last = [], [], 0.0
    for start, end in SPOKEN:
        if start > last:
            inputs += ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=mono:d={start - last}"]
            parts.append(len(parts) + 1)
        inputs += [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=300:sample_rate=48000:duration={end - start}",
        ]
        parts.append(len(parts) + 1)
        last = end
    joined = "".join(f"[{each}]" for each in parts)
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25", *inputs,
            "-filter_complex", f"{joined}concat=n={len(parts)}:v=0:a=1[a]",
            "-map", "0:v", "-map", "[a]", "-t", str(last),
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(path),
        ]
    )  # fmt: skip
    return path


def _music(path, seconds=6.0):
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", f"sine=frequency=520:duration={seconds}", "-ac", "2", str(path)]
    )
    return path


@pytest.fixture
def order(studio, app, tmp_path, monkeypatch):
    """An order with its talk, its words and a music file, and a cut with an edit list."""
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    enquiry = studio.enquiry()

    def add(path, role):
        return uploads.add_local(
            studio.company_id, path, owner_type="order", owner_id=enquiry.id, role=role, actor=USER
        )

    talk = add(_talk(tmp_path / "talk.mp4"), "main")
    music = add(_music(tmp_path / "music.wav"), "music")
    db.session.add(
        MediaTranscript(
            company_id=studio.company_id,
            file_id=talk.id,
            engine="fake",
            model="f",
            language="en",
            words=_words(),
            data_origin="system",
        )
    )
    edit = build(
        source=str(talk.id),
        words=_words(),
        phrases=PHRASES,
        keep=["P001", "P003"],
        sections=[{"title": "All of it", "first": "P001", "last": "P003"}],
        captions="simple",
        burn=True,
        zoom="some",
        grade="warm",
        music={"file_id": str(music.id)},
        name_line="Asha Rao",
    )
    cut = VideoCut(
        company_id=studio.company_id,
        enquiry_id=enquiry.id,
        state="cut",
        edit_list=edit,
        plan={"target_seconds": 10, "shape": "4:3"},
    )
    db.session.add(cut)
    db.session.commit()
    order = type("Order", (), {})()
    order.company_id, order.cut, order.talk, order.tmp = studio.company_id, cut, talk, tmp_path
    return order


@pytest.fixture
def no_noto(monkeypatch):
    """Noto is looked for under a name no machine has: the fallback font must be used, and said."""
    monkeypatch.setitem(render.WANTED_FONTS, "latin", ("NoSuchFont-Regular.ttf",))
    try:
        render.find_font("text")
    except jobs.JobFailed:
        pytest.skip("this machine has none of the fallback fonts either")


def run(job, order, **more):
    return job(order.company_id, uuid.uuid4(), {"cut_id": str(order.cut.id), **more})


def test_the_jobs_wait_for_a_machine_that_can_render(app):
    for key in ("media.render", "media.check"):
        job = jobs.get_job(key)
        assert (job.queue, job.needs, job.pack) == ("media", ("render",), "video")


def test_a_preview_has_the_length_and_the_loudness_of_the_edit_list(order, no_noto):
    edit = order.cut.edit_list
    assert len(edit["ranges"]) == 2 and edit["burn"] and edit["captions"]
    done = run(rendering.render_cut, order, quality="preview")

    assert abs(done["duration"] - edit["total"]) < 0.3
    assert 9 < done["duration"] < 11
    assert "Noto Sans was not found" in done["font_note"]
    assert done["srt"] == "captions.srt"
    db.session.expire_all()
    cut = db.session.get(VideoCut, order.cut.id)
    made = db.session.get(MediaFile, cut.preview_file_id)
    assert cut.state == "rendered" and made.keep_until is None
    assert (made.owner_type, made.owner_id) == ("order", order.talk.owner_id)
    assert (made.probe["streams"][0]["width"], made.probe["streams"][0]["height"]) == (320, 240)
    assert (store.derived_dir(made) / "captions.srt").read_text("utf-8").startswith("1\n")

    lines = {each["key"]: each for each in run(rendering.check_cut, order)["checks"]}
    assert lines["loudness"]["ok"], lines["loudness"]["reason"]
    assert lines["true_peak"]["ok"], lines["true_peak"]["reason"]
    assert all(each["ok"] for each in lines.values()), [
        each["reason"] for each in lines.values() if not each["ok"]
    ]
    db.session.expire_all()
    cut = db.session.get(VideoCut, order.cut.id)
    assert cut.state == "checked" and len(cut.checks) == len(lines)


def test_a_final_file_is_the_size_of_the_source(order, monkeypatch):
    order.cut.edit_list = {**order.cut.edit_list, "burn": False, "overlays": [], "music": None}
    db.session.commit()
    done = run(rendering.render_cut, order, quality="final")
    assert (done["width"], done["height"]) == (320, 240) and done["fonts"] == []
    db.session.expire_all()
    cut = db.session.get(VideoCut, order.cut.id)
    assert cut.state == "final" and cut.final_file_id is not None


def test_a_cut_without_a_preview_cannot_be_checked(order):
    with pytest.raises(jobs.JobFailed, match="no preview"):
        run(rendering.check_cut, order)


def test_no_font_at_all_stops_the_render_with_a_sentence(ctx, tmp_path):
    with pytest.raises(jobs.JobFailed, match="No font was found"):
        render.find_font("Asha", folders=[tmp_path])


# --- checks that go red, on small files made here ------------------------------------------


def _edit(total, **more):
    return {
        "pace": "normal",
        "loudness": -14,
        "total": total,
        "ranges": [{"source": "f", "start": 0.0, "end": total, "out_start": 0.0, "out_end": total}],
        "captions": [],
        **more,
    }


def _red(lines):
    return {each["key"] for each in lines if not each["ok"]}


def _loud(path, seconds=3.0):
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", f"testsrc2=size=320x240:rate=25:d={seconds}",
            "-f", "lavfi", "-i", f"sine=frequency=300:duration={seconds}",
            "-af", "volume=8", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest", str(path),
        ]
    )  # fmt: skip
    return path


def _black(path):
    """1 s of picture, 2 s of black, with a tone the whole time."""
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:d=1",
            "-f", "lavfi", "-i", "color=c=black:size=320x240:rate=25:d=2",
            "-f", "lavfi", "-i", "sine=frequency=300:duration=3",
            "-filter_complex", "[0][1]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-map", "2:a",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(path),
        ]
    )  # fmt: skip
    return path


def test_a_piece_of_a_fifth_of_a_second_is_red(ctx, tmp_path):
    edit = _edit(
        2.0,
        ranges=[
            {"source": "f", "start": 0.0, "end": 1.8, "out_start": 0.0, "out_end": 1.8},
            {"source": "f", "start": 5.0, "end": 5.2, "out_start": 1.8, "out_end": 2.0},
        ],
    )
    lines = check.checklist(clip(tmp_path / "a.mp4", seconds=2), edit)
    piece = next(each for each in lines if each["key"] == "pieces")
    assert not piece["ok"] and "0.20 s" in piece["reason"]


def test_a_loud_file_is_red(ctx, tmp_path):
    lines = check.checklist(_loud(tmp_path / "loud.mp4"), _edit(3.0))
    assert {"loudness", "true_peak"} <= _red(lines)
    assert "black" not in _red(lines) and "plays" not in _red(lines)


def test_a_long_black_is_red(ctx, tmp_path):
    lines = check.checklist(_black(tmp_path / "black.mp4"), _edit(3.0))
    black = next(each for each in lines if each["key"] == "black")
    assert not black["ok"] and "00:01.0" in black["reason"]


def test_a_cut_inside_a_word_a_long_silence_and_a_bad_caption_are_red(ctx, tmp_path):
    edit = _edit(
        2.0,
        captions=[
            {"start": 0.0, "end": 0.5, "text": "a line that is far too long for one caption line"}
        ],
    )
    words = {"f": [{"text": "hello", "start": 1.5, "end": 2.2}]}
    quiet = clip(tmp_path / "quiet.mp4", seconds=2, quiet=True)
    lines = check.checklist(quiet, edit, words=words, target_seconds=60, shape="16:9")
    assert {"no_cut_in_word", "silence", "captions", "length", "shape"} <= _red(lines)


def test_a_file_that_does_not_play_is_red(ctx, tmp_path):
    broken = tmp_path / "broken.mp4"
    broken.write_bytes(b"not a video")
    lines = check.checklist(broken, _edit(2.0))
    assert {"plays", "length", "loudness", "black"} <= _red(lines)


def test_a_caption_block_never_needs_three_lines(ctx):
    """82 letters fit the 84 of two lines, but not when broken at the spaces (S39-04 repair)."""
    edit = build(
        source="f",
        words=_words(),
        phrases=PHRASES,
        keep=["P001", "P003"],
        sections=[{"title": "All of it", "first": "P001", "last": "P003"}],
    )
    assert all(each["text"].count("\n") <= 1 for each in edit["captions"])


def test_the_bold_font_is_noto_when_it_is_here_and_the_family_comes_from_the_data_file(tmp_path):
    (tmp_path / "NotoSans-Bold.ttf").write_bytes(b"x")
    chosen = render.find_font("Hello", [tmp_path], bold=True)
    assert chosen.wanted and render.family_of(chosen.path) == "Noto Sans"
    (tmp_path / "NotoSans-Bold.ttf").unlink()
    (tmp_path / "arialbd.ttf").write_bytes(b"x")
    chosen = render.find_font("Hello", [tmp_path], bold=True)
    assert not chosen.wanted and render.family_of(chosen.path) == "Arial"
    assert "Noto Sans was not found" in chosen.note


def test_the_peak_limit_leaves_room_for_the_aac_encoder():
    """S41-11: a clip at -14 LUFS came out at -0.9 dBTP after the AAC step, over the -1 that the
    check allows. The loudness filter aims lower than the check, so the encoded file stays under."""
    assert render.TRUE_PEAK <= check.HIGHEST_PEAK - 1.0
    assert f"TP={render.TRUE_PEAK}" in render._loudnorm(-14.0)


def test_peaks_that_would_stop_the_gain_are_limited_a_little_first():
    """S41-11: at -14 LUFS the speech peaks hit the peak limit before the level was reached (the
    clip came out at -15.1). A talk that can take the gain is left alone; one whose peaks are a
    little over gets a short limiter first; one far over gets the dynamic way."""
    roomy = {"input_i": "-24.0", "input_tp": "-12.0", "input_lra": "5", "input_thresh": "-35",
             "target_offset": "0.1"}  # fmt: skip
    over = {**roomy, "input_i": "-15.0", "input_tp": "-1.7"}  # 1.0 dB gain, 1.3 dB too high
    far = {**roomy, "input_i": "-30.0", "input_tp": "-1.0"}  # 16 dB gain: peaks 13 dB over
    assert "alimiter" not in render._second_pass(roomy, -14.0)
    assert "linear=true" in render._second_pass(roomy, -14.0)
    limited = render._second_pass(over, -14.0)
    assert limited.startswith("alimiter=limit=") and "linear=true" in limited
    ceiling = float(limited.split("limit=")[1].split(":")[0])
    assert 20 * __import__("math").log10(ceiling) == pytest.approx(-1.7 - 1.3, abs=0.1)
    assert "alimiter" not in render._second_pass(far, -14.0)
    assert "linear=false" in render._second_pass(far, -14.0)
    # A quieter target needs less gain: the same talk is left alone
    assert "alimiter" not in render._second_pass(over, -23.0)


# --- S42-07: the picture of a camera, a still picture for sound only ----------------------------


def _color_video(path, colour, seconds=10):
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", f"color=c={colour}:s=320x240:r=25:d={seconds}",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)]
    )  # fmt: skip
    return path


def _tone(path, seconds=10):
    ffmpeg.run_ffmpeg(
        ["-f", "lavfi", "-i", f"sine=f=300:r=48000:d={seconds}", "-c:a", "pcm_s16le", str(path)]
    )
    return path


def _pixel(path, at):
    out = path.with_suffix(".raw")
    ffmpeg.run_ffmpeg(
        ["-ss", str(at), "-i", str(path), "-frames:v", "1", "-vf", "scale=1:1",
         "-pix_fmt", "rgb24", "-f", "rawvideo", str(out)]
    )  # fmt: skip
    return tuple(out.read_bytes()[:3])


def _plain_edit(ranges, **more):
    return {"ranges": ranges, "total": ranges[-1]["out_end"], "loudness": -16, **more}


def test_render_takes_picture_from_the_camera_and_sound_from_the_mix(ctx, tmp_path):
    sound = _tone(tmp_path / "mix.wav")
    sources = {
        "main": sound,
        "red": _color_video(tmp_path / "red.mp4", "red"),
        "blue": _color_video(tmp_path / "blue.mp4", "blue"),
    }
    edit = _plain_edit(
        [
            {"source": "main", "start": 0.0, "end": 2.0, "out_start": 0.0, "out_end": 2.0,
             "picture": {"file_id": "red", "shift": 0.0}, "split_after": True},
            {"source": "main", "start": 2.0, "end": 4.0, "out_start": 2.0, "out_end": 4.0,
             "picture": {"file_id": "blue", "shift": -1.0}, "split_before": True},
        ]
    )  # fmt: skip
    target = tmp_path / "made.mp4"
    report = render.render(edit, sources, target, work=tmp_path / "work")
    assert abs(report["duration"] - 4.0) < 0.2 and report["width"] == 320
    red, blue = _pixel(target, 1.0), _pixel(target, 3.0)
    assert red[0] > 150 > red[2] and blue[2] > 150 > blue[0]
    assert abs(report["loudness_before"] + 16) < 30  # the sound is the tone's


def test_render_of_sound_only_makes_a_still_video(ctx, tmp_path):
    sources = {"main": _tone(tmp_path / "mix.wav")}
    edit = _plain_edit(
        [{"source": "main", "start": 0.0, "end": 3.0, "out_start": 0.0, "out_end": 3.0}],
        still={"colour": "101820", "frame": [640, 360]},
    )
    target = tmp_path / "made.mp4"
    report = render.render(edit, sources, target, work=tmp_path / "work")
    assert (report["width"], report["height"]) == (640, 360)
    assert abs(report["duration"] - 3.0) < 0.2 and _pixel(target, 1.0)[0] < 60


def test_render_args_of_a_plain_edit_are_unchanged(ctx, tmp_path):
    source = _color_video(tmp_path / "v.mp4", "green", 3)
    (tmp_path / "w").mkdir()
    seen = []
    original = ffmpeg.run_ffmpeg
    try:
        ffmpeg.run_ffmpeg = lambda args, **kw: (seen.append(list(args)), original(args, **kw))[1]
        render._piece(
            0, {"source": "s", "start": 0.5, "end": 1.5}, {"fade_seconds": 0}, source,
            render.source_info(source), (320, 240), 25.0, ["-c:v", "libx264"], tmp_path / "w",
        )  # fmt: skip
    finally:
        ffmpeg.run_ffmpeg = original
    args = seen[0]
    assert args.count("-i") == 2 and "anullsrc" in " ".join(args)
    assert args[args.index("-map") + 1] == "0:v:0"


def _talk_edit(**more):
    ranges = [
        {"out_start": 0.0, "out_end": 5.0, "picture": {"file_id": "a", "shift": 0}},
        {"out_start": 5.0, "out_end": 5.9, "picture": {"file_id": "b", "shift": 0}},
        {"out_start": 5.9, "out_end": 60.0, "picture": {"file_id": "a", "shift": 0}},
    ]
    talk = {"switch_at_least": 1.5, "chapters_least": 3, "chapter_least_seconds": 15,
            "how": "tracks", "names": {"T1": "Vikram", "T2": "Asha"},
            "shares": {"T1": 0.52, "T2": 0.48}, "overlap_seconds": 3.0}  # fmt: skip
    sections = [{"title": "A", "start": 0.0}, {"title": "B", "start": 20.0},
                {"title": "C", "start": 40.0}]  # fmt: skip
    return {"ranges": ranges, "total": 60.0, "talk": talk, "sections": sections, **more}


def _by(lines):
    return {each["key"]: each for each in lines}


def test_camera_hold_red_for_a_short_shot():
    found = _by(check.check_talk(_talk_edit()))
    assert not found["camera_hold"]["ok"] and "0.9 s at 00:05.0" in found["camera_hold"]["reason"]
    assert found["chapters"]["ok"] and "Vikram 52%" in found["speakers"]["reason"]


def test_chapters_red_for_a_chapter_past_the_end():
    edit = _talk_edit()
    edit["sections"][-1]["start"] = 55.0
    assert not _by(check.check_talk(edit))["chapters"]["ok"]


def test_speakers_line_says_one_voice():
    edit = _talk_edit()
    edit["talk"].update(how="one voice", shares={})
    line = _by(check.check_talk(edit))["speakers"]
    assert line["ok"] and "One voice" in line["reason"]
    assert check.check_talk({"ranges": []}) == []


def test_a_long_filter_graph_goes_in_a_file_not_on_the_command_line(tmp_path):
    # A talk of six minutes has a hundred captions; Windows allows 32,000 letters in a command
    short = render.graph_args("[0:v]null[v]", tmp_path)
    assert short == ["-filter_complex", "[0:v]null[v]"]
    long = "[0:v]" + ",".join(f"drawtext=text={n}" for n in range(3000)) + "[v]"
    args = render.graph_args(long, tmp_path)
    assert args[0] == "-filter_complex_script" and (tmp_path / "graph.txt").read_text() == long
    assert args[1].endswith("graph.txt")


def test_a_camera_switch_inside_a_range_is_not_a_cut_and_not_a_short_piece():
    # One range of 6 s split at 2.0 s and 5.98 s by the camera switches (the pieces stay joined)
    pieces = [
        {"source": "f", "start": 10.0, "end": 12.0, "out_start": 0.0, "out_end": 2.0,
         "split_after": True},
        {"source": "f", "start": 12.0, "end": 15.98, "out_start": 2.0, "out_end": 5.98,
         "split_before": True, "split_after": True},
        {"source": "f", "start": 15.98, "end": 16.0, "out_start": 5.98, "out_end": 6.0,
         "split_before": True},
    ]  # fmt: skip
    words = {
        "f": [
            {"text": "hello", "start": 11.5, "end": 12.5},
            {"text": "x", "start": 16.2, "end": 16.4},
        ]
    }
    edit = {"ranges": pieces}
    assert check.check_words(edit, words)["ok"]
    assert check.check_pieces(edit)["ok"]
    # A real cut inside a word is still red
    edit["ranges"] = [{**pieces[0], "split_after": False}, {**pieces[1], "split_before": False}]
    assert not check.check_words(edit, words)["ok"]


def test_the_first_chapter_may_start_a_hair_after_zero_because_code_makes_it_zero():
    edit = _talk_edit()
    edit["sections"][0]["start"] = 0.08
    assert _by(check.check_talk(edit))["chapters"]["ok"]
    edit["sections"][0]["start"] = 3.0
    assert not _by(check.check_talk(edit))["chapters"]["ok"]
