"""S37-04: what a machine can do, and a job that waits until a machine can do it."""

import json
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.history import Actor
from app.engine.tools import jobs
from app.engine.tools.media import machines
from app.models.media import MediaMachine
from app.models.work import Task
from app.services.work import tasks
from app.services.work.tasks import now_utc

LAPTOP = {
    "ffmpeg": "ffmpeg version 8.0",
    "cores": 8,
    "ram_gb": 16.0,
    "gpu": None,
    "whisper": True,
    "voice_local": False,
    "scenedetect": True,
    "opencv": True,
    "face_model": True,
    "libass": True,
    "elevenlabs_key": False,
}


def test_a_laptop_with_ffmpeg_and_whisper_can_cut_and_write_words_but_not_copy_a_voice():
    can = machines.derive_can(LAPTOP)
    assert can == ["probe", "render", "words:small", "shots", "pictures", "reframe", "big_captions"]
    cannot = {each["ability"]: each for each in machines.cannot(can)}
    assert set(cannot) == {"words:large", "voice_copy", "speakers"}
    assert "ElevenLabs" in cannot["voice_copy"]["fix"]
    assert "NVIDIA" in cannot["words:large"]["fix"]


def test_a_big_graphics_card_gives_the_large_model():
    big = {**LAPTOP, "gpu": {"name": "RTX", "memory_mb": 12000}}
    small = {**LAPTOP, "gpu": {"name": "old", "memory_mb": 2000}}
    assert "words:large" in machines.derive_can(big)
    assert "words:large" not in machines.derive_can(small)


def test_without_ffmpeg_nothing_that_needs_it_can_be_done():
    can = machines.derive_can({**LAPTOP, "ffmpeg": None})
    assert can == ["words:small"]


def test_a_voice_engine_or_a_key_gives_a_voice_copy_and_a_key_gives_speakers():
    assert "voice_copy" in machines.derive_can({**LAPTOP, "voice_local": True})
    with_key = machines.derive_can({**LAPTOP, "elevenlabs_key": True})
    assert "voice_copy" in with_key and "speakers" in with_key


def test_the_facts_of_this_machine_never_hold_the_key(app, ctx, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setitem(app.config, "ELEVENLABS_API_KEY", "sk-secret-value")
    info = machines.gather_info()
    assert info["elevenlabs_key"] is True
    assert "sk-secret-value" not in str(info)
    assert info["cores"] and info["free_disk_gb"] > 0


@pytest.fixture
def machine(app, ctx, monkeypatch):
    """A machine that says what it is: the facts are given, not found."""

    def say(info, name="media@test", now=None):
        monkeypatch.setattr(machines, "gather_info", lambda: info)
        return machines.heartbeat(now or now_utc(), name)

    return say


def test_a_heartbeat_writes_one_row_and_changes_it_next_time(machine, ctx):
    machine(LAPTOP)
    machine({**LAPTOP, "elevenlabs_key": True})
    (row,) = machines.machines()
    assert "speakers" in row.can and row.info["elevenlabs_key"] is True


def test_the_reason_a_job_waits_says_what_to_do(machine, ctx):
    now = now_utc()
    assert machines.waiting_reason((), now) is None
    assert "No media machine is running" in machines.waiting_reason(("render",), now)

    machine(LAPTOP)
    assert machines.waiting_reason(("render", "words:small"), now) is None
    reason = machines.waiting_reason(("voice_copy",), now)
    assert "Make a voice" in reason and "ElevenLabs" in reason


def test_a_machine_not_heard_from_for_three_minutes_is_taken_as_gone(machine, ctx):
    long_ago = now_utc() - timedelta(minutes=10)
    machine(LAPTOP, now=long_ago)
    assert machines.waiting_reason(("render",), now_utc()) is not None
    machine(LAPTOP)
    assert machines.waiting_reason(("render",), now_utc()) is None


def make_job(monkeypatch, needs):
    monkeypatch.setitem(
        jobs._jobs,
        "fake_media",
        jobs.Job("fake_media", "media", lambda *a: {}, needs=needs),
    )


def make_task(company_id):
    task, _ = tasks.create_task(
        company_id,
        type="job.fake_media",
        title="A media job",
        member=None,
        actor=Actor.system(),
        part_kind="job",
    )
    return task


def test_a_job_that_needs_a_machine_waits_with_a_reason_and_goes_when_one_appears(
    company_id, machine, monkeypatch, sent_jobs
):
    make_job(monkeypatch, ("voice_copy",))
    task = make_task(company_id)

    assert sent_jobs == []
    stored = db_task(task.id)
    assert stored.status == "ready" and "No media machine is running" in stored.status_reason

    machine(LAPTOP)
    later = now_utc() + timedelta(minutes=5)
    tasks.resend_stale_tasks(later)
    assert sent_jobs == []
    assert "Make a voice" in db_task(task.id).status_reason

    machine({**LAPTOP, "voice_local": True})
    tasks.resend_stale_tasks(later + timedelta(minutes=5))
    assert sent_jobs == [(task.id, "media")]


def test_a_job_that_a_machine_can_do_is_sent_at_once(company_id, machine, monkeypatch, sent_jobs):
    make_job(monkeypatch, ("render",))
    machine(LAPTOP)
    task = make_task(company_id)
    assert sent_jobs == [(task.id, "media")]


def test_a_job_without_needs_is_sent_without_asking_a_machine(company_id, monkeypatch, sent_jobs):
    make_job(monkeypatch, ())
    task = make_task(company_id)
    assert sent_jobs == [(task.id, "media")]


def db_task(task_id):
    from app.extensions import db

    db.session.expire_all()
    return db.session.scalars(select(Task).where(Task.id == task_id)).one()


def test_the_table_is_not_company_data():
    assert not hasattr(MediaMachine, "company_id")


def test_reframe_needs_the_face_model_and_big_captions_need_libass():
    no_model = machines.derive_can({**LAPTOP, "face_model": False})
    no_libass = machines.derive_can({**LAPTOP, "libass": False})
    assert "reframe" not in no_model and "big_captions" in no_model
    assert "big_captions" not in no_libass and "reframe" in no_libass
    cannot = {each["ability"]: each for each in machines.cannot(no_model)}
    assert "MEDIA_FACE_MODEL" in cannot["reframe"]["fix"]
    assert (
        "libass"
        in {each["ability"]: each for each in machines.cannot(no_libass)}["big_captions"]["fix"]
    )


def test_a_face_model_with_the_wrong_sha256_is_not_taken(app, tmp_path, monkeypatch):
    wrong = tmp_path / "model.onnx"
    wrong.write_bytes(b"not the model")
    monkeypatch.setitem(app.config, "MEDIA_FACE_MODEL", str(wrong))
    with app.app_context():
        assert machines.face_model_path() is None
    monkeypatch.setitem(app.config, "MEDIA_FACE_MODEL", "")
    with app.app_context():
        assert machines.face_model_path() is None


def test_the_family_of_every_wanted_font_is_in_the_data_file():
    from app.engine.catalog.paths import catalog_file

    families = json.loads(catalog_file("video", "fonts.json").read_text(encoding="utf-8"))[
        "families"
    ]
    assert families["NotoSans-Bold.ttf"] == "Noto Sans"
    assert families["Nirmala.ttc"] == "Nirmala UI"
