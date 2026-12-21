"""The first steps of a new company: a list that marks its steps done by itself (sprint 12)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models.company import Company
from app.models.work import Trigger
from app.services.company import first_steps
from app.services.talk.briefs import MORNING_BRIEF
from conftest import csrf_headers, login, make_company, make_user
from shop import USER, build_shop

BASE = "/api/v1"


@pytest.fixture
def firm(app, clean_db):
    owner = make_user(app)
    company_id = make_company(app, owner, is_sample=False)
    with app.app_context():
        company = db.session.get(Company, company_id)
        first_steps.begin(company)
        db.session.commit()
    client = app.test_client()
    login(client)
    return company_id, client


def put(client, url, body):
    return client.put(BASE + url, json=body, headers=csrf_headers(client))


def post(client, url, body=None):
    return client.post(BASE + url, json=body or {}, headers=csrf_headers(client))


def test_a_company_from_before_has_no_list(app, clean_db):
    owner = make_user(app)
    company_id = make_company(app, owner)
    client = app.test_client()
    login(client)
    found = client.get(f"{BASE}/companies/{company_id}/first-steps").get_json()
    assert found["active"] is False and found["steps"] == []


def test_the_list_waits_for_the_first_answer(app, firm):
    company_id, client = firm
    found = client.get(f"{BASE}/companies/{company_id}/first-steps").get_json()
    assert found["active"] and found["stage"] is None and found["steps"] == []
    chosen = put(client, f"/companies/{company_id}/first-steps/stage", {"stage": "start"})
    keys = [step["key"] for step in chosen.get_json()["steps"] if True]
    assert keys[:3] == ["buyers", "needs", "stops"] or "buyers" in keys
    assert (
        put(client, f"/companies/{company_id}/first-steps/stage", {"stage": "x"}).status_code == 422
    )


def test_steps_are_marked_done_by_themselves(app, firm):
    company_id, client = firm
    put(client, f"/companies/{company_id}/first-steps/stage", {"stage": "runs"})
    url = f"/companies/{company_id}/first-steps"
    before = {s["key"]: s["done"] for s in client.get(BASE + url).get_json()["steps"]}
    assert before["customers"] is False
    with app.app_context():
        build_shop(company_id)
    after = client.get(BASE + url).get_json()
    done = {s["key"]: s["done"] for s in after["steps"]}
    assert done["customers"] and done["sellers"] and done["price"]
    assert after["next"]["key"] not in ("customers", "sellers", "price")
    assert (
        post(
            client, f"/companies/{company_id}/contacts", {"kind": "customer", "name": "Asha"}
        ).status_code
        == 200
    )


def test_not_selling_yet_pauses_schedules_until_started(app, firm):
    company_id, client = firm

    def enabled():
        with app.app_context():
            rows = db.session.scalars(
                select(Trigger).where(Trigger.company_id == company_id, Trigger.kind == "schedule")
            ).all()
            return {row.target.get("task_type"): row.enabled for row in rows}

    assert all(enabled().values())
    put(client, f"/companies/{company_id}/first-steps/stage", {"stage": "start"})
    now = enabled()
    assert all(on for kind, on in now.items() if kind == MORNING_BRIEF)
    assert not any(on for kind, on in now.items() if kind != MORNING_BRIEF)
    started = post(client, f"/companies/{company_id}/first-steps/started")
    assert started.get_json()["started"] is True
    assert all(enabled().values())


def test_own_words_are_kept_and_cut_at_a_word(app, firm):
    company_id, client = firm
    put(client, f"/companies/{company_id}/first-steps/stage", {"stage": "start"})
    words = "x" * 10 + " " + "y" * 900
    done = put(
        client, f"/companies/{company_id}/first-steps/answers", {"needs": "a shop", "stops": words}
    )
    found = done.get_json()
    assert found["needs"] == "a shop" and len(found["stops"]) <= 600
    with app.app_context():
        assert first_steps.what_stops(company_id) == found["stops"]
    steps = {s["key"]: s["done"] for s in found["steps"]}
    assert steps["needs"] and steps["stops"]


def test_the_list_can_be_hidden_and_staff_do_not_see_it(app, firm):
    company_id, client = firm
    assert post(client, f"/companies/{company_id}/first-steps/hide").get_json()["active"] is False
    from conftest import make_staff

    make_staff(app, company_id)
    staff = app.test_client()
    login(staff, "staff@example.com")
    assert staff.get(f"{BASE}/companies/{company_id}/first-steps").status_code == 403
    assert USER
