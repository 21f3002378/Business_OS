"""S15-08: speaking and listening in a real company only after its owner agreed."""

import pytest
from sqlalchemy import select

from app.models.history import AuditEntry
from app.services.accounts.agreement import SPEECH_VERSION
from conftest import csrf_headers, make_company


@pytest.fixture
def owned(app, owner_id):
    return make_company(app, owner_id, is_sample=False)


def path(company_id):
    return f"/api/v1/companies/{company_id}/speech-agreement"


def me_says(client, company_id):
    memberships = client.get("/api/v1/me").get_json()["memberships"]
    return next(m for m in memberships if m["company_id"] == str(company_id))["speech_agreed"]


def test_it_starts_off_says_where_the_sound_goes_and_can_be_taken_back(app, owner_client, owned):
    headers = csrf_headers(owner_client)
    shown = owner_client.get(path(owned)).get_json()
    assert (shown["needed"], shown["agreed"], shown["version"]) == (True, False, SPEECH_VERSION)
    assert "Google" in shown["text"] and "Apple" in shown["text"]
    assert me_says(owner_client, owned) is False

    given = owner_client.put(
        path(owned), json={"agreed": True, "version": SPEECH_VERSION}, headers=headers
    )
    assert given.get_json()["agreed"] is True
    assert me_says(owner_client, owned) is True

    back = owner_client.put(
        path(owned), json={"agreed": False, "version": SPEECH_VERSION}, headers=headers
    )
    assert back.get_json()["agreed"] is False
    assert me_says(owner_client, owned) is False
    with app.app_context():
        from app.extensions import db

        actions = set(
            db.session.scalars(select(AuditEntry.action).where(AuditEntry.company_id == owned))
        )
    assert {"company.speech_agreement_given", "company.speech_agreement_withdrawn"} <= actions


def test_an_old_text_is_refused_and_a_sample_needs_nothing(app, owner_client, owned, owner_id):
    headers = csrf_headers(owner_client)
    old = owner_client.put(path(owned), json={"agreed": True, "version": 0}, headers=headers)
    assert (old.status_code, old.get_json()["error"]["code"]) == (409, "text_changed")

    sample = make_company(app, owner_id, name="Sample", is_sample=True)
    assert owner_client.get(path(sample)).get_json()["needed"] is False
    refused = owner_client.put(
        path(sample), json={"agreed": True, "version": SPEECH_VERSION}, headers=headers
    )
    assert refused.status_code == 409


def test_staff_cannot_decide(app, owned):
    from conftest import login, make_staff

    make_staff(app, owned)
    client = app.test_client()
    login(client, "staff@example.com")
    answer = client.put(
        path(owned),
        json={"agreed": True, "version": SPEECH_VERSION},
        headers=csrf_headers(client),
    )
    assert answer.status_code == 403
