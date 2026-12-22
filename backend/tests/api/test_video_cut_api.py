"""S39-09: the owner's routes of a cut: Approve, Change, the downloads, Make the final file."""

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models.company import CompanyPack
from app.models.history import Event
from app.packs.video.models import VideoCut
from conftest import csrf_headers

CHOICE = {
    "keep": ["P001", "P002"],
    "cut": {},
    "sections": [{"title": "A", "first": "P001", "last": "P002"}],
    "seconds": 9.0,
}
EDIT = {
    "ranges": [
        {
            "source": "s",
            "start": 1.0,
            "end": 4.0,
            "out_start": 0.0,
            "out_end": 3.0,
            "phrases": ["P001"],
            "zoom": False,
        }
    ],
    "sections": [{"title": "A", "first": "P001", "last": "P002", "start": 0.0, "end": 3.0}],
    "captions": [{"start": 0.0, "end": 2.0, "text": "Hello"}],
    "music": None,
    "total": 3.0,
    "loudness": -14,
}


@pytest.fixture
def setup(owner_client, studio):
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    enquiry = studio.enquiry()
    db.session.commit()
    return studio, enquiry, owner_client


def _url(studio, enquiry, tail=""):
    return f"/api/v1/companies/{studio.company_id}/video/orders/{enquiry.id}/cut{tail}"


def _post(client, studio, enquiry, tail, **body):
    return client.post(_url(studio, enquiry, tail), headers=csrf_headers(client), **body)


def _cut(studio, enquiry, state="planned", **more):
    cut = VideoCut(
        company_id=studio.company_id,
        enquiry_id=enquiry.id,
        round=1,
        version=1,
        state=state,
        choice=CHOICE,
        plan={"text": "We keep two parts."},
        edit_list=EDIT if state != "planned" else {},
        data_origin="entered",
        **more,
    )
    db.session.add(cut)
    db.session.commit()
    return cut


def test_there_is_no_cut_yet(setup):
    studio, enquiry, client = setup
    assert client.get(_url(studio, enquiry)).get_json() == {"cut": None}


def test_the_plan_card_then_approve(setup):
    studio, enquiry, client = setup
    _cut(studio, enquiry)
    body = client.get(_url(studio, enquiry)).get_json()["cut"]
    assert body["state"] == "planned" and body["plan_text"] == "We keep two parts."
    assert [each["title"] for each in body["sections"]] == ["A"] and body["downloads"] == []
    approved = client.post(
        _url(studio, enquiry, "/approve"), headers=csrf_headers(client)
    ).get_json()["cut"]
    assert approved["state"] == "approved"
    assert db.session.scalars(select(Event).where(Event.type == "video.plan_approved")).one()


def test_a_change_is_one_sentence_and_approves_nothing(setup):
    studio, enquiry, client = setup
    _cut(studio, enquiry)
    sent = _post(client, studio, enquiry, "/change", json={"text": "Make it shorter."})
    body = sent.get_json()["cut"]
    assert body["change"] == "Make it shorter." and body["state"] == "planned"
    assert _post(client, studio, enquiry, "/change", json={"text": ""}).status_code == 422


def test_approve_without_a_plan_is_refused(setup):
    studio, enquiry, client = setup
    assert _post(client, studio, enquiry, "/approve").status_code == 409


def test_the_downloads_wait_for_the_cut(setup):
    studio, enquiry, client = setup
    _cut(studio, enquiry, state="cut")
    body = client.get(_url(studio, enquiry)).get_json()["cut"]
    assert {each["key"] for each in body["downloads"]} == {"srt", "otio", "edl"}
    srt = client.get(_url(studio, enquiry, "/download/srt"))
    assert srt.status_code == 200 and b"00:00:00,000 --> 00:00:02,000" in srt.data
    assert b"TITLE:" in client.get(_url(studio, enquiry, "/download/edl")).data
    assert client.get(_url(studio, enquiry, "/download/other")).status_code == 404


def test_make_the_final_file_only_after_the_checks(setup):
    studio, enquiry, client = setup
    _cut(studio, enquiry, state="rendered")
    assert _post(client, studio, enquiry, "/final").status_code == 409
    cut = db.session.scalars(select(VideoCut)).one()
    cut.state = "checked"
    db.session.commit()
    body = client.get(_url(studio, enquiry)).get_json()["cut"]
    assert body["may_make_final"] is True
    done = _post(client, studio, enquiry, "/final").get_json()["cut"]
    assert done["final_pressed"] is True
    assert db.session.scalars(select(Event).where(Event.type == "video.final_pressed")).one()


def test_a_company_without_the_pack_gets_nothing(owner_client, studio):
    enquiry = studio.enquiry()
    assert owner_client.get(_url(studio, enquiry)).status_code == 404


def test_the_delivery_notes_come_from_code(setup):
    studio, enquiry, client = setup
    assert client.get(_url(studio, enquiry, "/download/notes")).status_code == 404
    _cut(studio, enquiry, state="cut")
    notes = client.get(_url(studio, enquiry, "/download/notes"))
    assert notes.status_code == 200 and b"DELIVERY NOTES" in notes.data


def test_a_cut_of_shorts_lists_its_moments_and_its_clips(setup):
    from app.packs.video.models import VideoClip

    studio, enquiry, client = setup
    moments = [
        {"first": "P001", "last": "P002", "drop": [], "ids": ["P001", "P002"], "title": "One",
         "hook": "Start", "seconds": 20.0},
    ]  # fmt: skip
    cut = _cut(studio, enquiry, state="checked")
    cut.choice = {**CHOICE, "moments": moments}
    db.session.add(
        VideoClip(
            company_id=studio.company_id, cut_id=cut.id, number=1, first="P001", last="P002",
            title="One", hook="Start", seconds=20.0, state="rendered",
            checks=[{"key": "hook", "ok": True, "reason": "Fine."}], data_origin="entered",
        )
    )  # fmt: skip
    db.session.commit()
    got = client.get(_url(studio, enquiry)).get_json()["cut"]
    assert [each["title"] for each in got["moments"]] == ["One"]
    assert got["moments"][0]["seconds"] == 20.0 and got["moments"][0]["hook"] == "Start"
    assert got["clips"][0]["checks"][0]["key"] == "hook" and got["clips"][0]["file_id"] is None
    # An ordinary cut has neither
    plain = _cut(studio, enquiry, state="planned")
    assert plain.choice == CHOICE
