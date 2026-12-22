"""S41-04: the 9:16 crop. The rules with a test finder (a green box is the face), then ffmpeg-made
videos rendered upright. No face model is needed, except in the one test that tries it."""

import json
import uuid

import numpy as np
import pytest
from media import needs_ffmpeg

from app.core.history import Actor
from app.engine.tools import jobs
from app.engine.tools.media import ffmpeg, machines, prepare, reframe, render, store, uploads
from app.engine.tools.media.reframe import Look

cv2 = pytest.importorskip("cv2")
USER = Actor(kind="user", id="test")
WIDE = (1920, 1080)


@pytest.fixture
def inside(app):
    """An app context for the whole test (ffmpeg is found through the settings)."""
    with app.app_context():
        yield


def settings(**more):
    return reframe.reframe_settings().model_copy(update=more)


def green_finder(picture):
    """The test finder: each pure green filled box is a face."""
    blue, green, red = (picture[..., n].astype(int) for n in range(3))
    mask = ((green > 170) & (red < 100) & (blue < 100)).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    return [(float(x), float(y), float(w), float(h), 0.99) for x, y, w, h, a in stats[1:] if a > 30]


def face(centre_x, width=200, height=260, y=300, score=0.95):
    return (centre_x - width / 2, y, width, height, score)


def looks(centres, start=0.0, every=0.5):
    return [Look(start + n * every, [] if c is None else [face(c)]) for n, c in enumerate(centres)]


def plan_of(centres, *, size=WIDE, s=None, start=0.0, changes=()):
    found = looks(centres, start)
    end = start + len(centres) * 0.5
    return reframe.make_plan([(start, end, found, list(changes))], size, s or settings())


# --- sizes ------------------------------------------------------------------------------------


def test_the_crop_is_as_high_as_a_wide_picture_and_nothing_is_cropped_from_an_upright_one():
    assert reframe.crop_size(1920, 1080) == (608, 1080)
    assert reframe.crop_size(1280, 720) == (404, 720)
    assert reframe.crop_size(1080, 1920) == (1080, 1920)
    assert reframe.is_upright(1080, 1920) and not reframe.is_upright(1920, 1080)


def test_the_data_files_give_the_settings():
    wanted = reframe.reframe_settings()
    assert wanted.no_face == "centre" and wanted.look_every == 0.5
    assert reframe.clips_data()["frame"] == {"width": 1080, "height": 1920}


# --- shots ------------------------------------------------------------------------------------


def _grey(value):
    return np.full((90, 160), value, np.uint8)


def test_a_hard_cut_is_a_shot_change_placed_within_a_tenth_of_a_second():
    cut = 1.8
    found = [Look(n * 0.5, [], _grey(50 if n * 0.5 < cut else 170)) for n in range(8)]

    def refine(t0, t1):
        every = (t1 - t0) / 6
        return [(t0 + k * every, _grey(50 if t0 + k * every < cut else 170)) for k in range(1, 6)]

    changes = reframe.shot_changes(found, settings(), refine)
    assert len(changes) == 1 and abs(changes[0] - cut) <= 0.1
    # Without the extra looks the change is still found, between the two looks
    assert 1.5 <= reframe.shot_changes(found, settings())[0] <= 2.0


def test_a_small_change_of_the_picture_is_no_shot_change():
    found = [Look(n * 0.5, [], _grey(100 + n)) for n in range(6)]
    assert reframe.shot_changes(found, settings()) == []


# --- one crop a shot --------------------------------------------------------------------------


def test_each_shot_gets_one_fixed_crop_at_the_median_of_its_face():
    jitter = [1400, 1420, 1380, 1410, 1395, 1405, 1390, 1400]
    found = looks(jitter) + looks([500, 510, 490, 505, 495, 500, 500, 505], start=4.0)
    plan = reframe.make_plan([(0.0, 8.0, found, [4.0])], WIDE, settings())

    first, second = plan["shots"]
    assert (first["mode"], second["mode"]) == ("fixed", "fixed")
    assert (first["start"], first["end"], second["start"]) == (0.0, 4.0, 4.0)
    assert first["x"] == 1400 - 304 and second["x"] == 500 - 304
    assert first["why"] == "a face kept in a fixed crop"
    assert plan["size"] == [608, 1080] and plan["source"] == [1920, 1080]
    assert len(plan["looks"]) == 16 and plan["looks"][0] == {
        "t": 0.0,
        "face": [1300, 300, 200, 260],
    }


def test_a_face_that_moves_a_lot_is_followed_never_faster_than_the_limit():
    s = settings()
    centres = [300 + 250 * n * 0.5 for n in range(13)]  # 250 px a second, over 6 s
    plan = plan_of(centres, s=s)
    shot = plan["shots"][0]
    assert shot["mode"] == "follow" and shot["why"] == "a face followed"
    keys = shot["keys"]
    assert keys[0][0] == 0.0 and keys[-1][0] == 6.5 and len(keys) <= s.max_keys
    fastest = s.max_pan * 608
    for (t0, x0), (t1, x1) in zip(keys, keys[1:], strict=False):
        assert abs(x1 - x0) <= fastest * (t1 - t0) + 2
        assert x0 % 2 == 0 and 0 <= x0 <= 1920 - 608
    assert keys[-1][1] > keys[0][1] + 500  # it went along


def test_the_following_crop_is_smoothed():
    centres = [900 + (150 if n % 2 else -150) + 20 * n for n in range(13)]
    keys = plan_of(centres)["shots"][0]["keys"]
    steps = [abs(b[1] - a[1]) for a, b in zip(keys, keys[1:], strict=False)]
    assert max(steps) < 150  # the face jumps 300 px each look; the crop does not


def test_a_crop_never_leaves_the_picture_and_its_edge_is_even():
    plan = plan_of([1900] * 6)
    assert plan["shots"][0]["x"] == 1920 - 608
    plan = plan_of([5] * 6)
    assert plan["shots"][0]["x"] == 0
    assert all(reframe._left_edge(c, 1920, 608) % 2 == 0 for c in range(0, 1920, 7))


def test_the_same_person_is_kept_when_a_second_face_comes_near():
    s = settings()
    found = [Look(0.0, [face(500)])] + [
        Look(n * 0.5, [face(500, width=180, height=240), face(1500)]) for n in range(1, 4)
    ]
    mains = reframe.main_faces(found, s)
    assert all(abs(reframe._centre(each)[0] - 500) < 1 for each in mains)


# --- no face, two faces -----------------------------------------------------------------------


def test_no_face_gives_the_centre_crop_or_the_blurred_fit_as_set():
    shot = plan_of([None] * 6)["shots"][0]
    assert shot["mode"] == "centre" and shot["x"] == 656
    assert shot["why"] == "no face found, centre crop" and shot["faces_seen"] == 0
    blurred = plan_of([None] * 6, s=settings(no_face="blur"))["shots"][0]
    assert blurred["mode"] == "blur" and "x" not in blurred
    # A face in too few looks is not trusted
    assert plan_of([800, None, None, None, None, None])["shots"][0]["mode"] == "centre"


def test_two_faces_far_apart_are_fitted_whole_and_two_close_ones_share_one_crop():
    far = [Look(n * 0.5, [face(400), face(1500)]) for n in range(6)]
    shot = reframe.make_plan([(0.0, 3.0, far, [])], WIDE, settings())["shots"][0]
    assert shot["mode"] == "blur" and shot["why"].startswith("two people far apart")
    close = [Look(n * 0.5, [face(900, width=150), face(1100, width=150)]) for n in range(6)]
    shot = reframe.make_plan([(0.0, 3.0, close, [])], WIDE, settings())["shots"][0]
    assert shot["mode"] == "fixed" and shot["x"] == 1000 - 304


def test_weak_and_tiny_faces_are_not_faces():
    s = settings()
    found = [(10, 10, 15, 15, 0.99), (10, 10, 100, 100, 0.2), (300, 100, 90, 120, 0.9)]
    kept = reframe.faces_in_source(found, 3.0, 1080, s)  # looked at a third of the size
    assert kept == [(900.0, 300.0, 270.0, 360.0, 0.9)]


# --- into the edit list -----------------------------------------------------------------------


def _edit(*ranges):
    out, cursor = [], 0.0
    for start, end in ranges:
        out.append(
            {"source": "f", "start": start, "end": end, "out_start": cursor,
             "out_end": cursor + end - start, "phrases": ["P1"], "zoom": True}
        )  # fmt: skip
        cursor += end - start
    return {"ranges": out, "total": cursor, "zoom_percent": 8}


FRAME = {"width": 1080, "height": 1920}


def test_a_range_over_two_crops_keeps_one_range_with_two_steps_in_source_time():
    found = looks([1400] * 8) + looks([500] * 8, start=4.0)
    plan = reframe.make_plan([(0.0, 8.0, found, [4.0])], WIDE, settings())
    edit = reframe.apply_plan(_edit((2.0, 6.0)), {"f": plan}, FRAME)

    assert edit["frame"] == FRAME
    (one,) = edit["ranges"]
    assert one["zoom"] is False and "split_before" not in one
    assert one["reframe"]["mode"] == "crop" and one["reframe"]["size"] == [608, 1080]
    assert one["reframe"]["crop"] == [
        {"start": 2.0, "end": 4.0, "x": 1096},
        {"start": 4.0, "end": 6.0, "x": 196},
    ]
    assert [each["t"] for each in one["reframe"]["looks"]] == [
        2.0,
        2.5,
        3.0,
        3.5,
        4.0,
        4.5,
        5.0,
        5.5,
    ]
    assert [each["why"] for each in one["reframe"]["shots"]] == ["a face kept in a fixed crop"] * 2


def test_a_range_over_a_crop_and_a_blurred_fit_is_split_without_a_break():
    found = looks([1400] * 8) + looks([None] * 8, start=4.0)
    plan = reframe.make_plan([(0.0, 8.0, found, [4.0])], WIDE, settings(no_face="blur"))
    edit = reframe.apply_plan(_edit((1.0, 3.0), (3.0, 7.0)), {"f": plan}, FRAME)
    first, second, third = edit["ranges"]
    assert first["reframe"]["mode"] == "crop" and "split_after" not in first
    assert (second["start"], second["end"], second["reframe"]["mode"]) == (3.0, 4.0, "crop")
    assert (third["start"], third["end"], third["reframe"]["mode"]) == (4.0, 7.0, "blur")
    assert second["split_after"] and third["split_before"]
    assert (second["out_start"], second["out_end"], third["out_end"]) == (2.0, 3.0, 6.0)
    assert third["reframe"]["crop"] == [] and third["reframe"]["shots"][0]["mode"] == "blur"


def test_a_part_under_the_least_length_takes_the_way_of_its_neighbour():
    found = looks([1400] * 8) + looks([None] * 8, start=4.0)
    plan = reframe.make_plan([(0.0, 8.0, found, [4.0])], WIDE, settings(no_face="blur"))
    edit = reframe.apply_plan(_edit((3.8, 7.0)), {"f": plan}, FRAME)
    (one,) = edit["ranges"]
    assert one["reframe"]["mode"] == "blur" and (one["start"], one["end"]) == (3.8, 7.0)


def test_an_upright_source_and_a_source_without_a_plan_are_not_cropped():
    plan = plan_of([500] * 6, size=(1080, 1920))
    assert plan["upright"]
    edit = reframe.apply_plan(_edit((0.0, 2.0)), {"f": plan}, FRAME)
    assert "reframe" not in edit["ranges"][0] and edit["frame"] == FRAME
    assert "reframe" not in reframe.apply_plan(_edit((0.0, 2.0)), {}, FRAME)["ranges"][0]


def test_the_summary_says_how_each_shot_was_cropped():
    found = looks([1400] * 4) + looks([None] * 4, start=2.0)
    plan = reframe.make_plan([(0.0, 4.0, found, [2.0])], WIDE, settings())
    told = reframe.summary(plan)
    assert told["modes"] == {"fixed": 1, "centre": 1} and told["face_share"] == 0.5
    assert "no face found, centre crop" in told["why"]


# --- the filters of the render ----------------------------------------------------------------


def test_the_crop_expression_runs_in_the_time_of_the_piece():
    crop = [{"start": 2.0, "end": 3.0, "x": 100}, {"start": 3.0, "end": 5.0, "x": 200, "to_x": 300}]
    assert reframe.crop_x(crop, 2.0) == "if(lt(t,1.000),100,200+(100)*(t-1.000)/2.000)"
    assert reframe.crop_x(crop[:1], 2.0) == "100"


def test_a_normal_range_gives_exactly_the_filters_of_before():
    """The talking-head strings of sprint 39 do not change (S41-04 point 9)."""
    edit = {"zoom_percent": 8, "grade_filter": "eq=saturation=1.06", "fade_seconds": 0.03}
    zoomed = render.piece_filters(
        {"zoom": True, "start": 1, "end": 4}, edit, (1280, 720), 25.0, 3.0
    )
    assert zoomed == (
        "crop=trunc(iw*0.9200/2)*2:trunc(ih*0.9200/2)*2,"
        "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,"
        "eq=saturation=1.06,fps=25.0,setsar=1,format=yuv420p",
        "aresample=48000,aformat=channel_layouts=stereo,"
        "afade=t=in:st=0:d=0.030,afade=t=out:st=2.970:d=0.030",
    )
    plain = render.piece_filters(
        {"zoom": False, "start": 1, "end": 4}, {"fade_seconds": 0.03}, (320, 240), 25.0, 3.0
    )
    assert plain[0] == (
        "scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2,"
        "fps=25.0,setsar=1,format=yuv420p"
    )
    info = render.SourceInfo(1920, 1080, 25, True, 10)
    assert render.output_size(info, render.QUALITIES["preview"]) == (1280, 720)
    assert render.output_size(info, render.QUALITIES["final"]) == (1920, 1080)


def test_an_upright_frame_is_720_by_1280_in_the_preview_and_the_frame_in_the_final():
    info = render.SourceInfo(1920, 1080, 25, True, 10)
    assert render.output_size(info, render.QUALITIES["preview"], FRAME) == (720, 1280)
    assert render.output_size(info, render.QUALITIES["final"], FRAME) == (1080, 1920)


def test_a_reframed_range_is_cropped_or_fitted_and_not_faded_at_a_split():
    each = {
        "start": 2.0, "end": 4.0, "zoom": True, "split_after": True,
        "reframe": {"mode": "crop", "size": [608, 1080], "crop": [{"start": 2, "end": 4, "x": 96}]},
    }  # fmt: skip
    edit = {"frame": FRAME, "zoom_percent": 8, "fade_seconds": 0.03}
    video, sound = render.piece_filters(each, edit, (720, 1280), 25.0, 2.0)
    assert video == (
        "setpts=PTS-STARTPTS,crop=w=608:h=1080:x='96':y='(ih-1080)/2',scale=720:1280,"
        "fps=25.0,setsar=1,format=yuv420p"
    )
    assert "afade=t=in" in sound and "afade=t=out" not in sound
    blurred = {**each, "reframe": {"mode": "blur", "size": [608, 1080], "crop": []}}
    video, _ = render.piece_filters(blurred, edit, (720, 1280), 25.0, 2.0)
    assert video.startswith("split=2[back][front];") and "boxblur=20:2" in video
    assert "overlay=(main_w-overlay_w)/2:(main_h-overlay_h)/2,fps=25.0" in video


# --- with ffmpeg: videos made here, a green box as the face -----------------------------------


def _box_video(path, x, *, seconds, size="1920x1080", background="0x203060", cut=None):
    """A box on a plain picture; ``x`` is an ffmpeg expression of t. ``cut``: at that second the
    background turns light, as a new shot would."""
    width, height = size.split("x")
    picture = f"color=c={background}:s={size}:r=25:d={seconds}"
    if cut is not None:
        picture += (
            f",drawbox=x=0:y=0:w={width}:h={height}:color=0xb0b0b0:t=fill:enable='gte(t,{cut})'"
        )
    box_w, box_h = (200, 260) if width == "1920" else (120, 160)
    ffmpeg.run_ffmpeg(
        [
            "-f", "lavfi", "-i", picture,
            "-f", "lavfi", "-i", f"color=c=0x00FF00:s={box_w}x{box_h}:r=25:d={seconds}",
            "-filter_complex", f"[0][1]overlay=x='{x}':y=({height}-{box_h})/2",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-pix_fmt", "yuv420p",
            str(path),
        ]
    )  # fmt: skip
    return path


def _green_box(path, at):
    picture = path.with_name(f"{path.stem}-{at:.1f}.png")
    ffmpeg.run_ffmpeg(["-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1", str(picture)])
    image = cv2.imread(str(picture))
    found = green_finder(image)
    return image.shape[1], image.shape[0], found


@needs_ffmpeg
def test_a_hard_cut_in_a_video_gives_two_shots_each_cropped_round_its_box(app, tmp_path):
    with app.app_context():
        video = _box_video(tmp_path / "cut.mp4", "if(lt(t,4),1300,400)", seconds=8, cut=4)
        s = settings()
        reader = reframe.frame_reader(video, WIDE, s.detect_width)
        plan = reframe.look_at([(0.0, 8.0)], WIDE, green_finder, reader, s)
    first, second = plan["shots"]
    assert abs(first["end"] - 4.0) <= 0.1 and first["end"] == second["start"]
    assert (first["mode"], second["mode"]) == ("fixed", "fixed")
    assert abs(first["x"] - (1400 - 304)) <= 8 and abs(second["x"] - (500 - 304)) <= 8
    assert all(each["face"] for each in plan["looks"])


@needs_ffmpeg
def test_a_render_with_a_crop_keeps_the_box_inside_the_upright_frame(inside, app, tmp_path):
    """The box sits far right, outside a centre crop, and then moves: the crop finds it."""
    with app.app_context():
        video = _box_video(
            tmp_path / "move.mp4", "if(lt(t,1),1050,1050-120*(t-1))", seconds=4, size="1280x720"
        )
        size = (1280, 720)
        s = settings()
        plan = reframe.look_at(
            [(0.0, 4.0)], size, green_finder, reframe.frame_reader(video, size, 640), s
        )
        edit = {
            "ranges": [{"source": "v", "start": 0.0, "end": 4.0, "out_start": 0, "out_end": 4}],
            "fade_seconds": 0.03, "loudness": -14, "total": 4.0,
        }  # fmt: skip
        edit = reframe.apply_plan(edit, {"v": plan}, FRAME)
        made = render.render(edit, {"v": video}, tmp_path / "out.mp4", work=tmp_path / "work")
    assert (made["width"], made["height"]) == (720, 1280)
    for at in (0.5, 1.5, 2.5, 3.5):
        width, height, found = _green_box(tmp_path / "out.mp4", at)
        assert (width, height) == (720, 1280) and len(found) == 1, at
        x, y, w, h, _ = found[0]
        assert x > 0 and x + w < width and w > 180, (at, found)


@needs_ffmpeg
def test_the_crop_of_a_piece_starts_at_its_own_time_zero(inside, app, tmp_path):
    """The box jumps from the left to the right at second 3 of the source. The piece starts at
    second 2, so its crop must jump at second 1 of the piece."""
    with app.app_context():
        video = _box_video(
            tmp_path / "jump.mp4", "if(lt(t,3),100,1060)", seconds=5, size="1280x720"
        )
        edit = {
            "ranges": [{
                "source": "v", "start": 2.0, "end": 4.0, "out_start": 0, "out_end": 2,
                "reframe": {"mode": "crop", "size": [404, 720], "crop": [
                    {"start": 2.0, "end": 3.0, "x": 0}, {"start": 3.0, "end": 4.0, "x": 876},
                ]},
            }],
            "frame": FRAME, "fade_seconds": 0.03, "loudness": -14, "total": 2.0,
        }  # fmt: skip
        render.render(edit, {"v": video}, tmp_path / "out.mp4", work=tmp_path / "work")
    for at in (0.5, 1.5):
        _, _, found = _green_box(tmp_path / "out.mp4", at)
        assert len(found) == 1, at


@needs_ffmpeg
def test_a_blurred_fit_shows_the_whole_picture_in_the_middle(inside, app, tmp_path):
    with app.app_context():
        video = _box_video(tmp_path / "wide.mp4", "100", seconds=2, size="1280x720")
        edit = {
            "ranges": [{
                "source": "v", "start": 0.0, "end": 2.0, "out_start": 0, "out_end": 2,
                "reframe": {"mode": "blur", "size": [404, 720], "crop": []},
            }],
            "frame": FRAME, "fade_seconds": 0.03, "loudness": -14, "total": 2.0,
        }  # fmt: skip
        render.render(edit, {"v": video}, tmp_path / "out.mp4", work=tmp_path / "work")
    width, height, found = _green_box(tmp_path / "out.mp4", 1.0)
    assert (width, height) == (720, 1280)
    sharp = [each for each in found if each[2] > 40]
    assert len(sharp) == 1
    x, y, w, h, _ = sharp[0]
    # The whole picture is 720x405 in the middle; the box is near its left edge
    assert x < 100 and y >= (1280 - 405) / 2 and y + h <= (1280 + 405) / 2


# --- the job ----------------------------------------------------------------------------------


def test_the_job_waits_for_a_machine_that_can_reframe(app):
    job = jobs.get_job("media.faces")
    assert (job.queue, job.needs) == ("media", ("reframe",))


@needs_ffmpeg
def test_the_job_keeps_the_plan_beside_the_file_and_answers_a_summary(
    app, company_id, tmp_path, monkeypatch
):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(machines, "face_model_path", lambda: tmp_path / "model.onnx")
    monkeypatch.setattr(reframe, "yunet_finder", lambda model, s: green_finder)
    video = _box_video(tmp_path / "talk.mp4", "1300", seconds=4)
    media = uploads.add_local(
        company_id, video, owner_type="order", owner_id=uuid.uuid4(), role="main", actor=USER
    )
    done = prepare.faces(
        company_id, uuid.uuid4(), {"file_id": str(media.id), "spans": [{"start": 1, "end": 3}]}
    )
    assert done["modes"] == {"fixed": 1} and done["face_share"] == 1.0
    assert done["size"] == [608, 1080] and done["plan_file"].startswith("faces-")
    plan = json.loads((store.derived_dir(media) / done["plan_file"]).read_text("utf-8"))
    assert plan["spans"] == [[1.0, 3.0]] and plan["looks"][0]["t"] == 1.0
    with pytest.raises(jobs.JobFailed, match="which parts"):
        prepare.faces(company_id, uuid.uuid4(), {"file_id": str(media.id)})


def test_without_the_face_model_the_job_says_so(app, company_id, monkeypatch):
    monkeypatch.setattr(machines, "face_model_path", lambda: None)
    with pytest.raises(jobs.JobFailed, match="face model"):
        prepare.faces(company_id, uuid.uuid4(), {"file_id": str(uuid.uuid4())})


# --- the real face model, when this machine has it ---------------------------------------------


def test_yunet_runs_on_a_frame_and_may_find_no_face(app):
    with app.app_context():
        model = machines.face_model_path()
    if model is None:
        pytest.skip("the face model is not on this machine")
    find = reframe.yunet_finder(model, settings())
    picture = np.full((360, 640, 3), 40, np.uint8)
    cv2.rectangle(picture, (280, 100), (380, 230), (0, 255, 0), -1)
    found = find(picture)
    assert isinstance(found, list)
    assert all(len(each) == 5 and 0 <= each[4] <= 1 for each in found)
