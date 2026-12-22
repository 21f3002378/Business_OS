"""S37-08: the workflow that prepares a file, run with fake jobs. Nothing touches ffmpeg."""

import json
import uuid

import pytest
from sqlalchemy import select

from app.core.history import Actor
from app.engine.catalog.paths import catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.engine.catalog.workflow_files import install_workflow
from app.engine.execution import execute_task
from app.engine.tools import jobs
from app.engine.tools.media import prepare
from app.engine.workflows import start_workflow
from app.extensions import db
from app.models.company import Company
from app.models.work import Task

SYSTEM = Actor.system()
KEYS = ("probe", "proxy", "audio", "words", "pauses", "phrases", "pictures", "shots")


@pytest.fixture
def desk(crew, monkeypatch):
    """A company with a CEO, a media file that the facts reader describes, and fake jobs."""
    crew.ceo = crew.hire("ceo")
    crew.ran = []
    crew.facts = {"role": "main", "kind": "video", "speech": True, "words_wanted": True}
    monkeypatch.setitem(jobs._facts, "media_file", lambda company_id, subject: crew.facts)

    for key in ("probe", "proxy", "audio", "words", "pauses", "phrases", "pictures", "shots"):

        def run(company_id, task_id, settings, key=key):
            crew.ran.append((key, settings["file_id"]))
            return {"made": key}

        monkeypatch.setitem(jobs._jobs, f"media.{key}", jobs.Job(f"media.{key}", "media", run))
    doc = WorkflowDoc.model_validate_json(
        catalog_file("workflows", "media_prepare.json").read_text("utf-8")
    )
    install_workflow(db.session.get_one(Company, crew.company_id), doc, actor=SYSTEM,
                     data_origin="system")  # fmt: skip
    db.session.commit()
    crew.leader_kind = prepare.PREPARE_KIND
    return crew


def go(desk, file_id="f-1"):
    leader, _ = start_workflow(desk.company_id, "media_prepare", actor=SYSTEM, about=file_id)
    for _ in range(12):
        ready = list(db.session.scalars(select(Task).where(Task.status == "ready")))
        if not ready:
            break
        for task in ready:
            execute_task(task.id)
        db.session.expire_all()
    return db.session.get(Task, leader.id)


def test_a_talking_video_goes_through_every_step_but_the_shots(desk):
    leader = go(desk)

    assert sorted(key for key, _ in desk.ran) == sorted(set(KEYS) - {"shots"})
    assert {file for _, file in desk.ran} == {"f-1"}
    assert leader.status == "done"
    assert "6 steps" in leader.result["headline"] or "7 steps" in leader.result["headline"]


def test_the_order_follows_after_so_words_wait_for_the_sound(desk):
    go(desk)
    order = [key for key, _ in desk.ran]
    assert order.index("probe") < order.index("audio") < order.index("words")
    assert order.index("words") < order.index("phrases") and order.index("pauses") < order.index(
        "phrases"
    )


def test_extra_footage_gets_its_shots_and_no_words(desk):
    desk.facts = {"role": "extra", "kind": "video", "speech": False, "words_wanted": False}
    go(desk)
    made = {key for key, _ in desk.ran}
    assert "shots" in made and not made & {"words", "pauses", "phrases"}


def test_music_is_probed_and_made_into_sound_only(desk):
    desk.facts = {"role": "music", "kind": "audio", "speech": False, "words_wanted": False}
    go(desk)
    assert {key for key, _ in desk.ran} == {"probe", "audio"}


def test_a_logo_is_only_probed(desk):
    desk.facts = {"role": "logo", "kind": "picture", "speech": False, "words_wanted": False}
    go(desk)
    assert {key for key, _ in desk.ran} == {"probe"}


def test_two_files_run_side_by_side_without_mixing(desk):
    first, _ = start_workflow(desk.company_id, "media_prepare", actor=SYSTEM, about="f-1")
    second, created = start_workflow(desk.company_id, "media_prepare", actor=SYSTEM, about="f-2")
    assert created and first.id != second.id
    for _ in range(12):
        ready = list(db.session.scalars(select(Task).where(Task.status == "ready")))
        if not ready:
            break
        for task in ready:
            execute_task(task.id)
        db.session.expire_all()
    assert {file for _, file in desk.ran} == {"f-1", "f-2"}
    assert [file for key, file in desk.ran if key == "probe"].count("f-1") == 1


def test_the_real_facts_reader_describes_a_file(company_id, tmp_path, app, monkeypatch):
    import shutil

    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is not installed here")
    from media import clip

    from app.engine.tools.media import uploads

    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    media = uploads.add_local(
        company_id,
        clip(tmp_path / "a.mp4", seconds=1),
        owner_type="order",
        owner_id=uuid.uuid4(),
        role="main",
        actor=SYSTEM,
    )
    facts = prepare.file_facts(company_id, {"file_id": str(media.id)})
    assert facts == {"role": "main", "kind": "video", "speech": True, "words_wanted": True}
    assert json.dumps(facts)


def test_media_prepare_v2_skips_words_for_a_file_with_words(desk):
    desk.facts = {"role": "main", "kind": "video", "speech": True, "words_wanted": False}
    go(desk)
    made = {key for key, _ in desk.ran}
    assert "words" not in made and {"pauses", "phrases"} <= made
