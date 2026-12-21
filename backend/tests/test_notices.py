"""S15-07: a notice on the phone says only that something waits, and is off until switched on."""

import re

import pytest

from app.extensions import db
from app.models.company import Company
from app.models.push import PushSubscription
from app.services.talk import notices
from conftest import csrf_headers
from desk import Desk

SUBSCRIPTION = {
    "endpoint": "https://push.example.test/abc123",
    "keys": {"p256dh": "BPublicKeyOfThePhone12345", "auth": "AuthSecret1234"},
}


@pytest.fixture
def keys(app, monkeypatch):
    monkeypatch.setitem(app.config, "VAPID_PUBLIC_KEY", "public-key-for-the-test")
    monkeypatch.setitem(app.config, "VAPID_PRIVATE_KEY", "private-key-for-the-test")


def test_without_keys_the_notice_is_not_available(owner_client):
    state = owner_client.get("/api/v1/push").get_json()
    assert (state["available"], state["public_key"], state["on"]) == (False, None, False)
    refused = owner_client.post(
        "/api/v1/push/on", json=SUBSCRIPTION, headers=csrf_headers(owner_client)
    )
    assert refused.status_code == 404


def test_switching_on_and_off(app, owner_client, keys):
    headers = csrf_headers(owner_client)
    assert owner_client.get("/api/v1/push").get_json()["public_key"] == "public-key-for-the-test"

    on = owner_client.post("/api/v1/push/on", json=SUBSCRIPTION, headers=headers).get_json()
    again = owner_client.post("/api/v1/push/on", json=SUBSCRIPTION, headers=headers).get_json()
    assert (on["on"], again["on"]) == (True, True)
    with app.app_context():
        assert db.session.query(PushSubscription).count() == 1

    off = owner_client.post("/api/v1/push/off", json={}, headers=headers).get_json()
    assert off["on"] is False
    with app.app_context():
        assert db.session.query(PushSubscription).one().active is False


def test_only_a_secure_address_is_taken(owner_client, keys):
    bad = {**SUBSCRIPTION, "endpoint": "http://push.example.test/x"}
    answer = owner_client.post("/api/v1/push/on", json=bad, headers=csrf_headers(owner_client))
    assert answer.status_code == 422


def test_the_notice_is_asked_for_when_an_employee_wants_an_answer(crew, keys, monkeypatch):
    asked = []
    monkeypatch.setattr(notices, "_send_job", asked.append)
    desk = Desk(crew)
    desk.request()
    assert asked == [desk.company_id]


def test_no_notice_without_keys(crew, monkeypatch):
    asked = []
    monkeypatch.setattr(notices, "_send_job", asked.append)
    Desk(crew).request()
    assert asked == []


def test_the_text_has_no_amount_and_dead_phones_are_switched_off(owner_client, company_id, keys):
    owner_client.post("/api/v1/push/on", json=SUBSCRIPTION, headers=csrf_headers(owner_client))
    sent = []

    def push(subscription, message):
        sent.append((subscription["endpoint"], message))
        return False

    assert notices.send_notice(company_id, push=push) == 1
    name = db.session.get(Company, company_id).name
    assert f"Something waits for you in {name}" in sent[0][1]
    # The company name has no digits here; nothing else in the text may have one
    assert not re.search(r"\d", sent[0][1].replace("push.example.test", ""))

    assert notices.send_notice(company_id, push=lambda subscription, message: True) == 0
    assert db.session.query(PushSubscription).one().active is False
    assert notices.send_notice(company_id, push=push) == 0
