"""S37-02: upload in parts, the checks, and the command."""

import hashlib
import uuid

import pytest
from media import clip, needs_ffmpeg, picture, tone

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.tools.media import store, uploads
from app.extensions import db
from app.models.media import MediaFile

pytestmark = needs_ffmpeg
USER = Actor(kind="user", id="test")


@pytest.fixture
def folder(app, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(uploads, "PART_BYTES", 4096)
    return tmp_path


def begin(company_id, data: bytes, name="talk.mp4", role="main"):
    return uploads.start(
        company_id, name=name, size=len(data), owner_type="order", owner_id=uuid.uuid4(), role=role
    )


def send(company_id, upload, data, numbers=None):
    size = uploads.PART_BYTES
    chunks = [data[i : i + size] for i in range(0, len(data), size)]
    for number in numbers or range(1, len(chunks) + 1):
        uploads.put_part(company_id, upload["id"], number, chunks[number - 1])


def test_a_file_goes_up_in_parts_and_is_read(company_id, folder):
    data = clip(folder / "a.mp4").read_bytes()
    upload = begin(company_id, data)
    assert upload["parts_needed"] == -(-len(data) // 4096) > 1

    send(company_id, upload, data)
    media = uploads.finish(
        company_id, upload["id"], sha256=hashlib.sha256(data).hexdigest(), actor=USER
    )

    assert (media.kind, media.role, media.size) == ("video", "main", len(data))
    assert 1.8 < media.duration < 2.3
    assert store.path_of(media).read_bytes() == data
    assert not list((folder / "media" / ".uploads").iterdir())


def test_a_broken_upload_goes_on_with_the_missing_parts(company_id, folder):
    data = clip(folder / "a.mp4").read_bytes()
    upload = begin(company_id, data)
    send(company_id, upload, data, numbers=[1, 3])

    assert uploads.state(company_id, upload["id"])["parts_received"] == [1, 3]
    with pytest.raises(AppError) as early:
        uploads.finish(company_id, upload["id"], sha256=None, actor=USER)
    assert early.value.code == "parts_missing" and "Part 2" in str(early.value)

    send(company_id, upload, data, numbers=range(2, upload["parts_needed"] + 1))
    assert uploads.finish(company_id, upload["id"], sha256=None, actor=USER).kind == "video"


def test_a_wrong_checksum_is_refused_and_nothing_is_kept(company_id, folder):
    data = clip(folder / "a.mp4").read_bytes()
    upload = begin(company_id, data)
    send(company_id, upload, data)

    with pytest.raises(AppError) as caught:
        uploads.finish(company_id, upload["id"], sha256="0" * 64, actor=USER)

    assert caught.value.code == "bad_checksum"
    assert db.session.query(MediaFile).count() == 0


def test_a_part_of_the_wrong_size_or_number_is_refused(company_id, folder):
    data = b"x" * 9000
    upload = begin(company_id, data)
    with pytest.raises(AppError):
        uploads.put_part(company_id, upload["id"], 1, b"x" * 100)
    with pytest.raises(AppError):
        uploads.put_part(company_id, upload["id"], 9, b"x" * 4096)
    with pytest.raises(AppError):
        uploads.put_part(company_id, upload["id"], 1, b"x" * 5000)


def test_a_file_that_is_not_media_is_refused_with_a_sentence(company_id, folder):
    data = b"this is a text and no video" * 50
    upload = begin(company_id, data, name="notes.mp4")
    send(company_id, upload, data)

    with pytest.raises(AppError) as caught:
        uploads.finish(company_id, upload["id"], sha256=None, actor=USER)

    assert caught.value.code == "unreadable_media" and "cannot be read" in str(caught.value)
    assert db.session.query(MediaFile).count() == 0


def test_the_limits_are_checked_before_the_upload_starts(company_id, folder, app, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_MAX_FILE_MB", 1)
    with pytest.raises(AppError) as caught:
        uploads.start(
            company_id, name="a.mp4", size=2 * store.MB, owner_type="order", owner_id=uuid.uuid4()
        )
    assert caught.value.code == "file_too_big"
    assert not (folder / "media" / ".uploads").exists()


def test_another_company_cannot_use_an_upload(company_id, folder):
    data = b"x" * 100
    upload = begin(company_id, data)
    with pytest.raises(AppError) as caught:
        uploads.state(uuid.uuid4(), upload["id"])
    assert caught.value.code == "upload_not_found"


def test_sound_and_pictures_are_known_by_their_kind(company_id, folder):
    def keep(path, role):
        return uploads.add_local(
            company_id, path, owner_type="order", owner_id=uuid.uuid4(), role=role, actor=USER
        )

    sound, image = keep(tone(folder / "m.wav"), "music"), keep(picture(folder / "l.png"), "logo")
    assert (sound.kind, image.kind) == ("audio", "picture")
    assert image.duration is None
