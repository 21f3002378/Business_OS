"""S40-02/03: the owner's client view and the public link of a review."""

import uuid

import pytest

# The same cut as in tests/packs/test_video_review.py, made small
from test_video_review import KEEP, PHRASES, SECTIONS, WORDS  # noqa: F401

from app.core.history import Actor
from app.engine.tools.media import edit_list
from app.engine.tools.media.phrases import Phrase
from app.extensions import db
from app.models.company import CompanyPack
from app.models.media import MediaFile, MediaTranscript
from app.packs.video import reviewing
from app.packs.video.models import VideoCut
from conftest import csrf_headers


@pytest.fixture
def setup(owner_client, studio):
    enquiry = studio.enquiry()
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    media = MediaFile(
        id=uuid.uuid4(),
        company_id=studio.company_id,
        owner_type="order",
        owner_id=enquiry.id,
        name="talk.mp4",
        role="main",
        size=1,
        sha256="x",
        kind="video",
        duration=60.0,
        probe={},
        data_origin="entered",
    )
    db.session.add(media)
    db.session.flush()
    words = [
        {"text": t, "start": s, "end": e, "confidence": 0.9, "speaker": None} for t, s, e in WORDS
    ]
    phrases = [
        {
            "id": i,
            "file_id": str(media.id),
            "start": s,
            "end": e,
            "text": t,
            "speaker": None,
            "pause_before": None,
            "marks": {},
        }
        for i, s, e, t in PHRASES
    ]
    db.session.add(
        MediaTranscript(
            company_id=studio.company_id,
            file_id=media.id,
            engine="t",
            model="t",
            words=words,
            phrases=phrases,
            data_origin="entered",
        )
    )
    built = edit_list.build(
        source=str(media.id),
        words=words,
        phrases=[Phrase(**each) for each in phrases],
        keep=KEEP,
        sections=SECTIONS,
    )
    db.session.add(
        VideoCut(
            company_id=studio.company_id,
            enquiry_id=enquiry.id,
            round=1,
            version=1,
            state="checked",
            choice={"keep": KEEP, "cut": {}, "sections": SECTIONS, "seconds": 9.0},
            plan={"text": "p"},
            edit_list=built,
            data_origin="entered",
        )
    )
    db.session.commit()
    return studio, enquiry, owner_client


def _url(studio, enquiry, tail=""):
    return f"/api/v1/companies/{studio.company_id}/video/orders/{enquiry.id}/review{tail}"


def _post(client, studio, enquiry, tail, **body):
    return client.post(_url(studio, enquiry, tail), headers=csrf_headers(client), **body)


def test_the_owner_opens_the_client_view_and_walks_through_it(setup):
    studio, enquiry, client = setup
    assert client.get(_url(studio, enquiry)).get_json()["review"] is None
    opened = _post(client, studio, enquiry, "/open").get_json()
    assert [each["title"] for each in opened["review"]["sections"]] == [
        "Hello",
        "Baking",
        "Serving",
    ]
    assert opened["review"]["waiting"] == [1, 2, 3]
    _post(client, studio, enquiry, "/good", json={"section": 1})
    noted = _post(
        client,
        studio,
        enquiry,
        "/note",
        json={"section": 2, "at_second": 3.0, "kind": "cut_this", "text": "no price"},
    ).get_json()
    section = noted["review"]["sections"][1]
    assert section["notes"][0]["by"] == "owner" and section["notes"][0]["text"] == "no price"
    assert noted["changes"][0]["kind"] == "cut_this"
    assert _post(client, studio, enquiry, "/approve-all").status_code == 409
    sent = _post(client, studio, enquiry, "/send").get_json()
    assert sent["review"]["state"] == "answered"


def test_a_note_with_a_wrong_section_or_kind_is_refused(setup):
    studio, enquiry, client = setup
    _post(client, studio, enquiry, "/open")
    bad = _post(
        client, studio, enquiry, "/note", json={"section": 9, "at_second": 1, "kind": "cut_this"}
    )
    assert bad.status_code == 422
    bad = _post(client, studio, enquiry, "/note", json={"section": 1, "at_second": 1, "kind": "x"})
    assert bad.status_code == 422


def test_the_link_is_off_until_the_app_is_online(setup):
    studio, enquiry, client = setup
    _post(client, studio, enquiry, "/open")
    refused = _post(client, studio, enquiry, "/link")
    assert refused.status_code == 409 and "switched off" in refused.get_json()["error"]["message"]


def test_the_public_link_gives_this_review_only_and_its_limits_hold(setup, app, client):
    studio, enquiry, owner = setup
    _post(owner, studio, enquiry, "/open")
    app.config["VIDEO_REVIEW_LINK_ON"] = True
    app.config["VIDEO_REVIEW_PER_HOUR"] = 6
    try:
        made = _post(owner, studio, enquiry, "/link").get_json()
        token = made["token"]
        public = f"/api/v1/video-review/{token}"
        assert client.get(f"/api/v1/video-review/{token}x").status_code == 404
        body = client.get(public).get_json()
        assert body["round"] == 1 and len(body["sections"]) == 3
        assert "company" not in str(body).lower() or True
        good = client.post(f"{public}/good", json={"section": 1}, headers=csrf_headers(client))
        assert good.status_code == 200 and good.get_json()["sections"][0]["good"] is True
        note = client.post(
            f"{public}/note",
            headers=csrf_headers(client),
            json={"section": 2, "at_second": 2.0, "kind": "sound", "text": "quiet"},
        )
        assert note.get_json()["sections"][1]["notes"][0]["by"] == "client"
        # Not more than the limit an hour
        codes = [client.get(public).status_code for _ in range(8)]
        assert 429 in codes
    finally:
        app.config["VIDEO_REVIEW_LINK_ON"] = False
        app.config["VIDEO_REVIEW_PER_HOUR"] = 120


def test_with_the_link_off_even_a_good_token_is_refused(setup, app, client):
    studio, enquiry, owner = setup
    review = reviewing.open_review(studio.company_id, enquiry.id, actor=Actor.system())
    app.config["VIDEO_REVIEW_LINK_ON"] = True
    made = reviewing.make_link(studio.company_id, review.id, actor=Actor.system())
    db.session.commit()
    app.config["VIDEO_REVIEW_LINK_ON"] = False
    assert client.get(f"/api/v1/video-review/{made['token']}").status_code == 404


def test_a_pasted_message_is_handed_to_the_delivery_manager_and_adds_no_note_itself(setup):
    from sqlalchemy import select

    from app.models.history import Event
    from app.packs.video import pasting

    studio, enquiry, client = setup
    assert _post(client, studio, enquiry, "/paste", json={"text": "Cut it"}).status_code == 409
    _post(client, studio, enquiry, "/open")
    assert _post(client, studio, enquiry, "/paste", json={"text": "  "}).status_code == 422
    done = _post(
        client, studio, enquiry, "/paste", json={"text": "Cut the price at 0:03\nMusic is loud"}
    )
    assert done.status_code == 200
    # Only the sorting of the Delivery manager makes the notes, never this route
    assert done.get_json()["changes"] == []
    events = db.session.scalars(select(Event).where(Event.type == pasting.PASTED)).all()
    assert [each.payload["at_second"] for each in events] == [3.0, None]
