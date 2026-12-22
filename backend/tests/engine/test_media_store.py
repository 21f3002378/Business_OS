"""S37-01: the folder of media files, its limits and its clean-up."""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.tools.media import store
from app.extensions import db
from app.models.history import AuditEntry
from app.models.media import MediaFile
from app.services.work.tasks import now_utc


@pytest.fixture
def folder(app, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    return tmp_path / "media"


def add(company_id, name="talk.mp4", owner=None, size=10, **more) -> MediaFile:
    media = MediaFile(
        company_id=company_id,
        owner_type="order",
        owner_id=owner or uuid.uuid4(),
        name=name,
        size=size,
        sha256="0" * 64,
        kind="video",
        **more,
    )
    db.session.add(media)
    db.session.flush()
    path = store.path_of(media)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return media


def test_a_path_is_made_from_ids_and_never_from_the_name(company_id, folder):
    media = add(company_id, name="../../evil name.MP4")
    path = store.path_of(media)
    assert path.parent == folder.resolve() / str(company_id) / "order" / str(media.owner_id)
    assert path.name == f"{media.id}.mp4"


def test_a_name_has_no_folders_and_no_odd_extension(company_id, folder):
    assert store.clean_name("C:\\videos\\..\\talk.mp4") == "talk.mp4"
    assert store.clean_name("a/b/\x00c.mov") == "c.mov"
    assert store.extension_of("x.mp4; rm -rf") == "bin"
    assert store.extension_of("noextension") == "bin"


def test_nothing_is_written_outside_the_folder(company_id, folder):
    with pytest.raises(AppError):
        store.folder_of(company_id, "../escape", uuid.uuid4())
    with pytest.raises(AppError):
        store.inside(folder / ".." / "other")


def test_the_limits_hold(company_id, folder, app, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_MAX_FILE_MB", 1)
    store.check_limits(company_id, store.MB)
    with pytest.raises(AppError) as big:
        store.check_limits(company_id, store.MB + 1)
    assert big.value.code == "file_too_big"
    with pytest.raises(AppError):
        store.check_limits(company_id, 0)

    monkeypatch.setitem(app.config, "MEDIA_MAX_FILE_MB", 4096)
    monkeypatch.setitem(app.config, "MEDIA_MAX_COMPANY_GB", 1)
    add(company_id, size=10)
    store.check_limits(company_id, store.GB - 10)
    with pytest.raises(AppError) as full:
        store.check_limits(company_id, store.GB - 9)
    assert full.value.code == "no_room"


def test_deleting_the_files_of_a_thing_removes_bytes_and_rows_and_is_audited(company_id, folder):
    owner = uuid.uuid4()
    kept = add(company_id)
    media = add(company_id, owner=owner)
    path = store.path_of(media)

    assert store.delete_for("order", owner, Actor.system(), company_id=company_id) == 1

    assert not path.exists()
    assert db.session.get(MediaFile, media.id) is None
    assert db.session.get(MediaFile, kept.id) is not None
    assert db.session.scalar(select(AuditEntry).where(AuditEntry.action == "media.file_deleted"))


def test_a_file_is_deleted_when_its_keep_until_has_passed(company_id, folder):
    now = now_utc()
    old = add(company_id, keep_until=now - timedelta(hours=1))
    later = add(company_id, keep_until=now + timedelta(days=1))
    none = add(company_id)
    path = store.path_of(old)

    assert store.clean_up(now)["expired"] == 1

    assert not path.exists()
    assert db.session.get(MediaFile, old.id) is None
    assert {db.session.get(MediaFile, later.id), db.session.get(MediaFile, none.id)} != {None}


def test_a_thing_open_too_long_is_warned_a_week_before_its_files_go(company_id, folder, app):
    now = now_utc()
    media = add(company_id)
    media.created_at = now - timedelta(days=app.config["MEDIA_MAX_DAYS_OPEN"] + 1)
    db.session.flush()

    assert store.clean_up(now)["warned"] == 1
    assert db.session.get(MediaFile, media.id) is not None
    assert store.clean_up(now + timedelta(days=3))["too_old"] == 0

    assert store.clean_up(now + timedelta(days=7))["too_old"] == 1
    assert db.session.get(MediaFile, media.id) is None


def test_a_file_that_no_row_knows_is_removed_but_not_a_waiting_upload(company_id, folder):
    media = add(company_id)
    orphan = store.path_of(media).with_name(f"{uuid.uuid4()}.mp4")
    orphan.write_bytes(b"x")
    waiting = folder / store.UPLOADS / "u1" / "deep" / "0001"
    waiting.parent.mkdir(parents=True)
    waiting.write_bytes(b"part")

    assert store.clean_up(now_utc())["orphans"] == 1

    assert not orphan.exists() and waiting.exists() and store.path_of(media).exists()
