"""S14-17: owner logins from the control room, and a second company for a login that exists."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select, update
from test_admin import BASE, open_room, room  # noqa: F401  (room is a fixture)
from test_people import add, invite, owner_client, post

from app.extensions import db
from app.models.admin import AdminLog
from app.models.auth import User
from app.models.company import Membership
from app.models.invitation import Invitation
from app.models.org import Member
from app.services.company import employees
from app.services.work.tasks import now_utc
from conftest import OWNER_EMAIL, PASSWORD, csrf_headers, login, make_company, make_user

NEW = "new.owner@example.com"
GOOD = "tulip-lantern-river-42"


def make(client, email=NEW):
    response = client.post(
        f"{BASE}/admin/owners", json={"email": email}, headers=csrf_headers(client)
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def token_of(made) -> str:
    assert made["path"].startswith("/join#")
    return made["path"].split("#", 1)[1]


def try_login(app, email, password):
    return app.test_client().post(f"{BASE}/auth/login", json={"email": email, "password": password})


def test_an_owner_is_made_and_chooses_the_password_through_a_link(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    made = make(admin)
    assert made["expires_in_hours"] == 48
    token = token_of(made)
    assert try_login(app, NEW, "anything-at-all-1").status_code == 400

    guest = app.test_client()
    look = guest.post(f"{BASE}/invitations/look", json={"token": token}).get_json()
    assert look["kind"] == "owner" and look["email"] == NEW
    assert (
        guest.post(
            f"{BASE}/invitations/accept", json={"token": token, "password": GOOD}
        ).status_code
        == 200
    )
    assert try_login(app, NEW, GOOD).status_code == 200
    # Once only
    again = guest.post(f"{BASE}/invitations/accept", json={"token": token, "password": GOOD + "x"})
    assert again.status_code == 403
    with app.app_context():
        actions = db.session.scalars(select(AdminLog.action).order_by(AdminLog.seq)).all()
        assert "owner.made" in actions and "owner.link_made" in actions
        row = db.session.scalars(select(Invitation).where(Invitation.kind == "owner")).one()
        assert row.token_hash != token and row.expires_at - row.created_at <= timedelta(
            hours=48, minutes=1
        )


def test_a_link_is_dead_after_48_hours_and_a_new_one_stops_the_old(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    made = make(admin)
    old = token_of(made)
    with app.app_context():
        db.session.execute(update(Invitation).values(expires_at=now_utc() - timedelta(minutes=1)))
        db.session.commit()
    guest = app.test_client()
    assert (
        guest.post(f"{BASE}/invitations/accept", json={"token": old, "password": GOOD}).status_code
        == 403
    )

    with app.app_context():
        user_id = db.session.scalar(select(User.id).where(User.email == NEW))
    fresh = admin.post(
        f"{BASE}/admin/owners/{user_id}/password-link", json={}, headers=csrf_headers(admin)
    )
    newest = fresh.get_json()["path"].split("#", 1)[1]
    again = admin.post(
        f"{BASE}/admin/owners/{user_id}/password-link", json={}, headers=csrf_headers(admin)
    )
    assert (
        guest.post(
            f"{BASE}/invitations/accept", json={"token": newest, "password": GOOD}
        ).status_code
        == 403
    )
    last = again.get_json()["path"].split("#", 1)[1]
    assert (
        guest.post(f"{BASE}/invitations/accept", json={"token": last, "password": GOOD}).status_code
        == 200
    )


def test_an_easy_password_is_refused_and_the_link_still_works(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    token = token_of(make(admin))
    guest = app.test_client()
    refused = guest.post(
        f"{BASE}/invitations/accept", json={"token": token, "password": "password123"}
    )
    assert refused.status_code == 422
    assert (
        guest.post(
            f"{BASE}/invitations/accept", json={"token": token, "password": GOOD}
        ).status_code
        == 200
    )


def test_a_new_password_ends_the_old_one_and_its_sessions(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    owner = app.test_client()
    login(owner, OWNER_EMAIL)
    response = admin.post(
        f"{BASE}/admin/owners/{room['owner']}/password-link", json={}, headers=csrf_headers(admin)
    )
    token = response.get_json()["path"].split("#", 1)[1]
    accepted = app.test_client().post(
        f"{BASE}/invitations/accept", json={"token": token, "password": GOOD}
    )
    assert accepted.status_code == 200

    assert owner.get(f"{BASE}/me").status_code == 401
    assert try_login(app, OWNER_EMAIL, PASSWORD).status_code == 400
    assert try_login(app, OWNER_EMAIL, GOOD).status_code == 200


def ai_states(app, company_id):
    with app.app_context():
        return {
            m.display_name: m.status
            for m in db.session.scalars(
                select(Member).where(Member.company_id == company_id, Member.kind == "ai")
            )
            if "pause" in employees.possible_steps(m) or "go_on" in employees.possible_steps(m)
        }


def test_blocking_stops_the_login_and_pauses_the_ai_employees_and_unblocking_lets_them_go_on(
    app,
    room,  # noqa: F811
):
    admin, _ = open_room(app, room)
    owner = app.test_client()
    login(owner, OWNER_EMAIL)
    before = ai_states(app, room["company"])
    assert any(state != "paused" for state in before.values())

    done = admin.post(
        f"{BASE}/admin/owners/{room['owner']}/block", json={}, headers=csrf_headers(admin)
    )
    assert done.status_code == 200 and done.get_json()["blocked"] is True
    assert owner.get(f"{BASE}/me").status_code == 401
    wrong = try_login(app, OWNER_EMAIL, "not-the-password")
    blocked = try_login(app, OWNER_EMAIL, PASSWORD)
    assert blocked.status_code == wrong.status_code == 400
    assert blocked.get_json() == wrong.get_json()  # the same message: nobody learns why
    assert set(ai_states(app, room["company"]).values()) == {"paused"}

    back = admin.post(
        f"{BASE}/admin/owners/{room['owner']}/unblock", json={}, headers=csrf_headers(admin)
    )
    assert back.status_code == 200 and back.get_json()["blocked"] is False
    assert try_login(app, OWNER_EMAIL, PASSWORD).status_code == 200
    assert ai_states(app, room["company"]) == before
    with app.app_context():
        actions = db.session.scalars(select(AdminLog.action)).all()
        assert "login.blocked" in actions and "login.unblocked" in actions


def test_an_employee_the_owner_paused_stays_paused_after_unblocking(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    with app.app_context():
        member = next(
            m
            for m in db.session.scalars(
                select(Member).where(Member.company_id == room["company"], Member.kind == "ai")
            )
            if "pause" in employees.possible_steps(m)
        )
        member.status = "paused"
        db.session.commit()
        name = member.display_name
    admin.post(f"{BASE}/admin/owners/{room['owner']}/block", json={}, headers=csrf_headers(admin))
    admin.post(f"{BASE}/admin/owners/{room['owner']}/unblock", json={}, headers=csrf_headers(admin))

    assert ai_states(app, room["company"])[name] == "paused"


def test_an_admin_cannot_block_himself(app, room):  # noqa: F811
    make_company(app, room["admin"], name="Admin Candles")
    admin, _ = open_room(app, room)

    refused = admin.post(
        f"{BASE}/admin/owners/{room['admin']}/block", json={}, headers=csrf_headers(admin)
    )

    assert refused.status_code == 409
    assert admin.get(f"{BASE}/me").status_code == 200


def test_the_new_routes_answer_404_to_everybody_but_the_admin(app, room):  # noqa: F811
    owner = app.test_client()
    login(owner, OWNER_EMAIL)
    anonymous = app.test_client()
    for client in (owner, anonymous):
        for path in (
            "/admin/owners",
            f"/admin/owners/{room['owner']}/password-link",
            f"/admin/owners/{room['owner']}/block",
            f"/admin/owners/{room['owner']}/unblock",
        ):
            answer = client.post(
                f"{BASE}{path}",
                json={"email": NEW},
                headers=csrf_headers(client) if client is owner else {},
            )
            assert answer.status_code in (401, 404), path
            if client is owner:
                assert answer.status_code == 404, path


def test_a_staff_login_cannot_be_blocked_as_an_owner(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    staff = None
    with app.app_context():
        staff = db.session.scalar(select(User.id).where(User.email == "staff@example.com"))
    answer = admin.post(f"{BASE}/admin/owners/{staff}/block", json={}, headers=csrf_headers(admin))
    assert answer.status_code == 404


def test_a_made_login_without_a_company_is_in_the_list_and_blocked_ones_say_so(app, room):  # noqa: F811
    admin, _ = open_room(app, room)
    make(admin)
    owners = admin.get(f"{BASE}/admin/owners").get_json()["owners"]
    assert NEW in [each["email"] for each in owners]
    assert all("blocked" in each for each in owners)


def test_a_person_with_a_login_joins_a_second_company_while_logged_in(app, clean_db):
    first, second = make_user(app), make_user(app, "second@example.com")
    one, two = make_company(app, first, name="One"), make_company(app, second, name="Two")
    boss = owner_client(app)
    token = invite(boss, one, add(boss, one))
    # A person with a login already (an owner of another company) opens the link, logged in
    other = app.test_client()
    login(other, "second@example.com")
    assert other.post(f"{BASE}/invitations/accept", json={"token": token}).status_code == 200

    with app.app_context():
        roles = {
            (m.company_id, m.role)
            for m in db.session.scalars(select(Membership).where(Membership.user_id == second))
        }
        assert roles == {(one, "staff"), (two, "owner")}
        joined = db.session.scalars(select(Member).where(Member.user_id == second)).all()
        assert [m.company_id for m in joined] == [one]
    # And the link cannot be used again, by anybody
    assert other.post(f"{BASE}/invitations/accept", json={"token": token}).status_code == 403
    assert post  # (imported helper kept for the readers of this file)


@pytest.mark.parametrize("email", ["", "no-at-sign", "a@b"])
def test_a_wrong_email_makes_no_login(app, room, email):  # noqa: F811
    admin, _ = open_room(app, room)
    answer = admin.post(f"{BASE}/admin/owners", json={"email": email}, headers=csrf_headers(admin))
    assert answer.status_code in (400, 422)
