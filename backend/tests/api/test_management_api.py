"""S45-06, S45-07: the routes of the weekly look's cards and of HR's team card. Owner only; a
staff login is refused, and another company's owner gets 404. No amount reaches the answers."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models.management import ManagementProposal
from app.models.org import Member
from app.models.work import Trigger
from conftest import csrf_headers, login, make_company, make_staff, make_user

BASE = "/api/v1/companies/{company}"


@pytest.fixture
def firm(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    login(client)
    return company_id


def card(app, company_id, kind: str, target: str, value=None) -> uuid.UUID:
    with app.app_context():
        row = ManagementProposal(
            id=uuid.uuid4(),
            company_id=company_id,
            week_of=date(2026, 12, 21),
            kind=kind,
            target=target,
            value=value,
            title=f"Card for {target}",
            reasons=["Studio: 3 of 9 pieces of work were late this week."],
            credits_a_month=12,
            state="open",
            data_origin="generated",
        )
        db.session.add(row)
        db.session.commit()
        found = row.id
        db.session.remove()
    return found


def a_rule(app, company_id) -> str:
    with app.app_context():
        key = db.session.scalar(
            select(Trigger.key)
            .where(
                Trigger.company_id == company_id,
                Trigger.kind == "schedule",
                Trigger.key != "management.weekly",
            )
            .order_by(Trigger.key)
        )
        db.session.remove()
    return key


def get(client, path: str, company_id):
    response = client.get(BASE.format(company=company_id) + path, headers=csrf_headers(client))
    return response.status_code, response.get_json()


def post(client, path: str, company_id, body=None):
    response = client.post(
        BASE.format(company=company_id) + path, json=body or {}, headers=csrf_headers(client)
    )
    return response.status_code, response.get_json()


def test_the_owner_lists_the_open_cards(app, client, firm):
    pid = card(app, firm, "add_team", "social_media")
    status, body = get(client, "/management/proposals", firm)
    assert status == 200 and body["has_weekly_look"] is True
    [found] = body["proposals"]
    assert found["id"] == str(pid) and found["opens"] == "team"
    assert found["button"] == "Card for social_media" and found["later"] is False
    assert found["reasons"] == ["Studio: 3 of 9 pieces of work were late this week."]
    status, body = get(client, "/management/proposals?state=done", firm)
    assert status == 200 and body["proposals"] == []


def test_do_switches_a_rule_and_a_second_press_is_refused(app, client, firm):
    key = a_rule(app, firm)
    pid = card(app, firm, "switch_off", key)
    status, body = post(client, f"/management/proposals/{pid}/do", firm)
    assert status == 200 and body["done"] is True and body["proposal"]["state"] == "done"
    with app.app_context():
        assert db.session.scalar(select(Trigger.enabled).where(Trigger.key == key)) is False
        db.session.remove()
    status, body = post(client, f"/management/proposals/{pid}/do", firm)
    assert status == 409 and body["error"]["message"] == "This was answered already."


def test_do_a_team_card_opens_it_and_add_these_closes_it(app, client, firm):
    pid = card(app, firm, "add_team", "social_media")
    status, body = post(client, f"/management/proposals/{pid}/do", firm)
    assert status == 200 and body["opens"] == "team" and body["done"] is False

    status, team = get(client, "/teams/social_media/card", firm)
    assert status == 200 and team["needs_met"] and team["rows"][0]["key"] == "marketing_lead"
    rows = [{"key": "marketing_lead", "kind": "person", "name": "Riya"}]
    body = {"group_id": team["group_id"], "rows": rows, "proposal_id": str(pid)}
    status, done = post(client, "/teams/social_media/set-up", firm, body)
    assert status == 200 and done["posts"] == ["marketing_lead"] and done["again"] is False
    status, again = post(client, "/teams/social_media/set-up", firm, body)
    assert status == 200 and again["again"] is True
    status, listed = get(client, "/management/proposals?state=done", firm)
    assert [each["id"] for each in listed["proposals"]] == [str(pid)]

    status, week = get(client, "/teams/social_media/first-week", firm)
    assert status == 200 and week["state"] == "written" and week["plain"] is True
    assert week["text"].startswith("New in the Social media team: Riya.")


def test_a_post_card_is_closed_by_the_posts_own_add(app, client, firm):
    pid = card(app, firm, "add_post", "editor")
    status, body = post(client, f"/management/proposals/{pid}/do", firm)
    assert body["opens"] == "post"
    status, added = post(
        client, "/posts/editor/person", firm, {"name": "Kiran", "proposal_id": str(pid)}
    )
    assert status == 200 and added["holder_name"] == "Kiran"
    status, listed = get(client, "/management/proposals?state=done", firm)
    assert [each["id"] for each in listed["proposals"]] == [str(pid)]


def test_not_now_and_later(app, client, firm):
    first = card(app, firm, "add_team", "support")
    second = card(app, firm, "add_post", "analyst")
    status, body = post(client, f"/management/proposals/{first}/not-now", firm)
    assert status == 200 and body["state"] == "not_now"
    status, body = post(client, f"/management/proposals/{second}/later", firm)
    assert status == 200 and body["state"] == "open" and body["later"] is True
    status, body = get(client, "/management/proposals", firm)
    assert [each["id"] for each in body["proposals"]] == [str(second)]


def test_look_now_starts_once_a_day(app, client, firm):
    status, first = post(client, "/management/start", firm)
    assert status == 200 and first["started"] is True
    status, again = post(client, "/management/start", firm)
    assert status == 200 and again["started"] is False and again["task_id"] == first["task_id"]


def test_start_the_weekly_look_finds_it_there_in_a_new_company(app, client, firm):
    status, body = post(client, "/management/set-up", firm)
    assert status == 200 and body == {"work_added": False, "installed": False}


def test_a_missing_need_answers_409_with_its_reason(app, client, firm):
    status, team = get(client, "/teams/studio/card", firm)
    assert status == 200 and team["needs_met"] is False
    status, body = post(
        client, "/teams/studio/set-up", firm, {"group_id": team["group_id"], "rows": []}
    )
    assert status == 409 and body["error"]["message"].startswith("This team needs the video pack")


def test_an_unknown_team_or_card_is_404(app, client, firm):
    assert get(client, "/teams/nothing/card", firm)[0] == 404
    assert post(client, f"/management/proposals/{uuid.uuid4()}/do", firm)[0] == 404


ROUTES = (
    ("get", "/management/proposals"),
    ("post", "/management/proposals/{pid}/do"),
    ("post", "/management/proposals/{pid}/not-now"),
    ("post", "/management/proposals/{pid}/later"),
    ("post", "/management/start"),
    ("post", "/management/set-up"),
    ("get", "/teams/social_media/card"),
    ("post", "/teams/social_media/set-up"),
    ("get", "/teams/social_media/first-week"),
)


def _each(client, company_id, pid):
    found = []
    for method, path in ROUTES:
        path = path.format(pid=pid)
        if method == "get":
            found.append((path, get(client, path, company_id)[0]))
        else:
            body = {"group_id": str(uuid.uuid4()), "rows": []} if "set-up" in path else {}
            if path == "/management/set-up":
                body = {}
            found.append((path, post(client, path, company_id, body)[0]))
    return found


def test_staff_cannot_use_any_of_it(app, client, firm):
    pid = card(app, firm, "add_team", "support")
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, firm)
    login(client, "staff@example.com")
    assert {status for _, status in _each(client, firm, pid)} == {403}
    with app.app_context():
        assert db.session.get(ManagementProposal, pid).state == "open"
        db.session.remove()


def test_another_company_gets_404_for_every_route(app, client, firm):
    pid = card(app, firm, "add_team", "support")
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    assert {status for _, status in _each(client, firm, pid)} == {404}
    with app.app_context():
        assert db.session.get(ManagementProposal, pid).state == "open"
        assert not db.session.scalars(
            select(Member).where(Member.company_id == firm, Member.role_key == "marketing_lead")
        ).first()
        db.session.remove()
