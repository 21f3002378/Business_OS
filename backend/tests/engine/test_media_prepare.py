"""S37-05: probe, proxy, audio, pauses, shots, pictures, on tiny files made by ffmpeg."""

import uuid

import pytest
from media import clip, needs_ffmpeg, talk_with_a_pause, two_scenes

from app.core.history import Actor
from app.engine.tools import jobs
from app.engine.tools.media import ffmpeg, prepare, store, uploads
from app.engine.tools.media.settings import video_settings
from app.extensions import db
from app.models.media import MediaFile

pytestmark = needs_ffmpeg
USER = Actor(kind="user", id="test")


@pytest.fixture
def keep(app, company_id, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))

    def add(path, role="main"):
        return uploads.add_local(
            company_id, path, owner_type="order", owner_id=uuid.uuid4(), role=role, actor=USER
        )

    add.tmp = tmp_path
    return add


def run(job, company_id, media, **more):
    return job(company_id, uuid.uuid4(), {"file_id": str(media.id), **more})


def test_the_jobs_are_registered_for_the_media_queue_with_what_they_need(app):
    expected = {
        "media.probe": "probe",
        "media.proxy": "render",
        "media.audio": "render",
        "media.pauses": "render",
        "media.shots": "shots",
        "media.pictures": "pictures",
    }
    for key, need in expected.items():
        job = jobs.get_job(key)
        assert (job.queue, job.needs) == ("media", (need,))


def test_probe_reads_length_shape_and_loudness_and_keeps_it_on_the_file(keep, company_id):
    media = keep(clip(keep.tmp / "a.mp4", seconds=2))
    found = run(prepare.probe, company_id, media)

    assert 1.8 < found["duration"] < 2.3
    assert (found["width"], found["height"], found["fps"]) == (320, 240, 25.0)
    assert found["variable_frame_rate"] is False and found["rotation"] == 0
    assert (found["audio_channels"], found["audio_rate"]) == (1, 16000)
    assert -40 < found["integrated_lufs"] < 0 and found["true_peak_dbfs"] <= 0
    db.session.expire_all()
    assert db.session.get(MediaFile, media.id).probe["summary"]["height"] == 240


def test_a_file_without_sound_has_no_loudness(keep, company_id):
    media = keep(two_scenes(keep.tmp / "silent.mp4"))
    found = run(prepare.probe, company_id, media)
    assert found["has_audio"] is False and "integrated_lufs" not in found


def test_a_variable_frame_rate_is_flagged():
    steady = {
        "streams": [{"codec_type": "video", "avg_frame_rate": "25/1", "r_frame_rate": "25/1"}]
    }
    phone = {
        "streams": [{"codec_type": "video", "avg_frame_rate": "2997/100", "r_frame_rate": "60/1"}]
    }
    assert prepare.summarize(steady)["variable_frame_rate"] is False
    assert prepare.summarize(phone)["variable_frame_rate"] is True


def test_a_turned_phone_video_says_its_rotation():
    turned = {"streams": [{"codec_type": "video", "side_data_list": [{"rotation": -90}]}]}
    assert prepare.summarize(turned)["rotation"] == 270


def test_the_proxy_is_h264_and_never_bigger_than_asked(keep, company_id):
    small = keep(clip(keep.tmp / "s.mp4", seconds=1))
    found = run(prepare.proxy, company_id, small)
    proxy = store.derived_dir(small) / found["proxy"]
    shape = ffmpeg.probe_json(proxy)["streams"][0]
    assert shape["codec_name"] == "h264" and shape["height"] == 240  # not made bigger

    big = keep(clip(keep.tmp / "b.mp4", seconds=1, size="1280x960"))
    made = store.derived_dir(big) / run(prepare.proxy, company_id, big)["proxy"]
    assert ffmpeg.probe_json(made)["streams"][0]["height"] == video_settings().proxy_height


def test_the_audio_is_16_khz_mono(keep, company_id):
    media = keep(clip(keep.tmp / "a.mp4", seconds=1))
    wav = store.derived_dir(media) / run(prepare.audio, company_id, media)["audio"]
    stream = ffmpeg.probe_json(wav)["streams"][0]
    assert (stream["sample_rate"], stream["channels"]) == ("16000", 1)


def test_pauses_are_found_with_their_times(keep, company_id):
    media = keep(talk_with_a_pause(keep.tmp / "t.mp4"))
    found = run(prepare.pauses, company_id, media)
    assert found["count"] == 1
    (pause,) = found["pauses"]
    assert 0.9 < pause["start"] < 1.2 and 1.3 < pause["length"] < 1.7
    assert found["longest"] == pause["length"]


def test_the_log_of_a_silence_that_runs_to_the_end_still_counts():
    log = "[silencedetect] silence_start: 2.5\n"
    assert prepare.parse_pauses(log, 4.0) == [{"start": 2.5, "end": 4.0, "length": 1.5}]


def test_pictures_make_a_strip_of_the_right_size_with_the_sound_under_it(keep, company_id):
    media = keep(clip(keep.tmp / "a.mp4", seconds=3))
    run(prepare.proxy, company_id, media)
    run(prepare.audio, company_id, media)
    found = run(prepare.pictures, company_id, media, start=0, end=3, count=4)
    picture = ffmpeg.probe_json(store.derived_dir(media) / found["picture"])["streams"][0]
    assert (picture["width"], picture["height"]) == (240 * 4, 180 + 80)
    assert found["times"] == [0.375, 1.125, 1.875, 2.625]


def test_pictures_of_an_empty_range_are_refused_in_a_sentence(keep, company_id):
    media = keep(clip(keep.tmp / "a.mp4", seconds=1))
    with pytest.raises(jobs.JobFailed):
        run(prepare.pictures, company_id, media, start=2, end=1)


def test_shots_are_found_between_two_scenes(keep, company_id):
    pytest.importorskip("scenedetect")
    media = keep(two_scenes(keep.tmp / "two.mp4"), role="extra")
    found = run(prepare.shots, company_id, media)
    assert found["count"] == 2
    first, second = found["shots"]
    assert first["end"] == pytest.approx(second["start"]) and 1.8 < first["end"] < 2.2
    assert (store.derived_dir(media) / "shots" / first["frame"]).exists()


def test_a_job_without_a_file_says_so(company_id):
    with pytest.raises(jobs.JobFailed):
        prepare.probe(company_id, uuid.uuid4(), {})


def test_deleting_a_file_deletes_what_was_made_from_it(keep, company_id):
    media = keep(clip(keep.tmp / "a.mp4", seconds=1))
    run(prepare.audio, company_id, media)
    folder = store.derived_dir(media)
    assert folder.exists()
    store.delete_for("order", media.owner_id, USER, company_id=company_id)
    assert not folder.exists()
