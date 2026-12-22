"""S37-02: the media routes: upload in parts, list, role, and a file with range requests."""

import hashlib
import uuid

import pytest
from media import clip, needs_ffmpeg

from app.engine.tools.media import uploads
from conftest import csrf_headers, login, make_staff, make_user

pytestmark = needs_ffmpeg


@pytest.fixture
def folder(app, tmp_path, monkeypatch):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setattr(uploads, "PART_BYTES", 4096)
    return tmp_path


def base(company_id) -> str:
    return f"/api/v1/companies/{company_id}/media"


def put_whole(client, company_id, data: bytes, owner, role="main", name="talk.mp4"):
    head = csrf_headers(client)
    started = client.post(
        f"{base(company_id)}/uploads",
        json={
            "name": name,
            "size": len(data),
            "owner_type": "order",
            "owner_id": str(owner),
            "role": role,
        },
        headers=head,
    )
    assert started.status_code == 200, started.get_json()
    upload = started.get_json()
    for number in range(1, upload["parts_needed"] + 1):
        part = data[(number - 1) * 4096 : number * 4096]
        done = client.put(
            f"{base(company_id)}/uploads/{upload['id']}/parts/{number}", data=part, headers=head
        )
        assert done.status_code == 200, done.get_json()
    return client.post(
        f"{base(company_id)}/uploads/{upload['id']}/finish",
        json={"sha256": hashlib.sha256(data).hexdigest()},
        headers=head,
    )


def test_the_owner_uploads_lists_changes_and_streams(owner_client, company_id, folder):
    data = clip(folder / "a.mp4").read_bytes()
    owner = uuid.uuid4()

    finished = put_whole(owner_client, company_id, data, owner)
    assert finished.status_code == 200, finished.get_json()
    file = finished.get_json()
    assert (file["kind"], file["role"], file["shape"]) == ("video", "main", "320x240")

    listed = owner_client.get(f"{base(company_id)}/files?owner_type=order&owner_id={owner}")
    assert [each["id"] for each in listed.get_json()["files"]] == [file["id"]]
    assert "music" in listed.get_json()["roles"]

    changed = owner_client.patch(
        f"{base(company_id)}/files/{file['id']}",
        json={"role": "extra"},
        headers=csrf_headers(owner_client),
    )
    assert changed.get_json()["role"] == "extra"

    whole = owner_client.get(f"{base(company_id)}/files/{file['id']}/content")
    assert whole.status_code == 200 and whole.data == data
    ranged = owner_client.get(
        f"{base(company_id)}/files/{file['id']}/content", headers={"Range": "bytes=10-19"}
    )
    assert ranged.status_code == 206 and ranged.data == data[10:20]
    assert ranged.headers["Content-Range"] == f"bytes 10-19/{len(data)}"


def test_a_wrong_checksum_answers_with_a_sentence(owner_client, company_id, folder):
    data = clip(folder / "a.mp4").read_bytes()
    head = csrf_headers(owner_client)
    upload = owner_client.post(
        f"{base(company_id)}/uploads",
        json={
            "name": "a.mp4",
            "size": len(data),
            "owner_type": "order",
            "owner_id": str(uuid.uuid4()),
        },
        headers=head,
    ).get_json()
    for number in range(1, upload["parts_needed"] + 1):
        owner_client.put(
            f"{base(company_id)}/uploads/{upload['id']}/parts/{number}",
            data=data[(number - 1) * 4096 : number * 4096],
            headers=head,
        )
    bad = owner_client.post(
        f"{base(company_id)}/uploads/{upload['id']}/finish", json={"sha256": "0" * 64}, headers=head
    )
    assert bad.status_code == 422 and bad.get_json()["error"]["code"] == "bad_checksum"


def test_staff_with_a_login_may_upload_but_a_stranger_sees_nothing(
    app, owner_client, company_id, folder
):
    client = owner_client
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, company_id)
    login(client, "staff@example.com")
    assert (
        put_whole(client, company_id, clip(folder / "a.mp4").read_bytes(), uuid.uuid4()).status_code
        == 200
    )

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "stranger@example.com")
    login(client, "stranger@example.com")
    seen = client.get(f"{base(company_id)}/files?owner_type=order&owner_id={uuid.uuid4()}")
    assert seen.status_code == 404


def test_an_unknown_kind_of_owner_is_refused(owner_client, company_id, folder):
    answer = owner_client.post(
        f"{base(company_id)}/uploads",
        json={"name": "a.mp4", "size": 10, "owner_type": "../x", "owner_id": str(uuid.uuid4())},
        headers=csrf_headers(owner_client),
    )
    assert answer.status_code == 422


def test_the_owner_sees_the_machines_with_the_fix_and_never_the_key(
    owner_client, company_id, monkeypatch
):
    from app.engine.tools.media import machines
    from app.services.work.tasks import now_utc

    empty = owner_client.get(f"{base(company_id)}/machines").get_json()
    assert empty["machines"] == [] and "No media machine is running" in empty["hint"]

    info = {"ffmpeg": "ffmpeg 8", "cores": 4, "whisper": True, "elevenlabs_key": True}
    monkeypatch.setattr(machines, "gather_info", lambda: info)
    machines.heartbeat(now_utc(), "media@lab")

    shown = owner_client.get(f"{base(company_id)}/machines").get_json()
    (machine,) = shown["machines"]
    assert machine["name"] == "media@lab" and machine["seen_lately"] is True
    assert shown["hint"] is None
    assert "words:small" in [each["ability"] for each in machine["can"]]
    assert machine["facts"]["elevenlabs_key"] == "yes"
    assert all(each["fix"] for each in machine["cannot"])
    assert "sk-" not in str(shown)


def test_the_consent_line_shows_only_when_the_key_is_set(
    owner_client, company_id, app, monkeypatch
):
    url = f"{base(company_id)}/elevenlabs-consent"
    assert owner_client.get(url).get_json() == {
        "needed": False,
        "agreed": False,
        "version": None,
        "line": None,
    }
    # A real company with a key must say yes first, and may take it back
    from app.extensions import db
    from app.models.company import Company

    monkeypatch.setitem(app.config, "ELEVENLABS_API_KEY", "sk-test")
    db.session.get(Company, company_id).is_sample = False
    db.session.commit()
    shown = owner_client.get(url).get_json()
    assert shown["needed"] and "ElevenLabs" in shown["line"] and not shown["agreed"]
    head = csrf_headers(owner_client)
    given = owner_client.put(url, json={"version": shown["version"]}, headers=head).get_json()
    assert given["agreed"] is True
    assert owner_client.delete(url, headers=head).get_json()["agreed"] is False


@needs_ffmpeg
def test_media_roles_track_and_camera_are_allowed_with_who(owner_client, company_id, folder):
    data = clip(folder / "a.mp4").read_bytes()
    owner = uuid.uuid4()
    file = put_whole(owner_client, company_id, data, owner, role="track").get_json()
    assert file["role"] == "track"

    url = f"{base(company_id)}/files/{file['id']}"
    head = csrf_headers(owner_client)
    one = owner_client.patch(url, json={"role": "camera", "who": "Asha"}, headers=head)
    assert (one.get_json()["role"], one.get_json()["who"]) == ("camera", "Asha")
    too_long = owner_client.patch(url, json={"role": "camera", "who": "x" * 41}, headers=head)
    assert too_long.status_code == 422
    plain = owner_client.patch(url, json={"role": "extra"}, headers=head)
    assert plain.get_json()["who"] is None
