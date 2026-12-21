"""S38-07: the owner's routes for the doubts of a video order."""

from app.core.history import Actor
from app.extensions import db
from app.models.company import CompanyPack
from app.packs.video import doubting, finding
from app.packs.video.finding import Found
from conftest import csrf_headers


def base(studio, enquiry) -> str:
    return f"/api/v1/companies/{studio.company_id}/video/orders/{enquiry.id}/doubts"


def _ready(studio):
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="entered"
        )
    )
    enquiry = studio.enquiry()
    finding.write_doubts(
        studio.company_id,
        enquiry.id,
        [Found("private", ("P001",), (("where", "00:05"), ("kinds", "phone")))],
        actor=Actor.system(),
    )
    doubting.write_ask_message(studio.company_id, enquiry.id)
    db.session.commit()
    return enquiry


def test_the_owner_walks_through_the_doubts(owner_client, studio):
    enquiry = _ready(studio)
    head = csrf_headers(owner_client)
    panel = owner_client.get(base(studio, enquiry)).get_json()
    assert panel["doubts"][0]["state"] == "found" and panel["ask"]["sent_on"] is None
    assert panel["answer_within_hours"] == 48

    sent = owner_client.post(f"{base(studio, enquiry)}/sent", headers=head).get_json()
    assert sent["doubts"][0]["state"] == "asked" and sent["ask"]["sent_on"]

    pasted = owner_client.post(
        f"{base(studio, enquiry)}/answer", json={"text": "1 a"}, headers=head
    ).get_json()
    assert pasted["ask"]["answer_text"] == "1 a"
    # Nothing found in the answer yet: there is nothing to use
    nothing = owner_client.post(f"{base(studio, enquiry)}/use", json={}, headers=head)
    assert nothing.status_code == 409

    doubt_id = pasted["doubts"][0]["id"]
    used = owner_client.post(
        f"{base(studio, enquiry)}/use", json={"chosen": {doubt_id: "keep"}}, headers=head
    ).get_json()
    assert used["doubts"][0]["answer"] == "keep" and used["doubts"][0]["state"] == "answered"


def test_a_company_without_the_video_pack_finds_nothing(owner_client, studio):
    enquiry = studio.enquiry()
    assert owner_client.get(base(studio, enquiry)).status_code == 404


def test_staff_cannot_use_the_routes(app, studio, client):
    enquiry = _ready(studio)
    assert client.get(base(studio, enquiry)).status_code in (401, 403)
