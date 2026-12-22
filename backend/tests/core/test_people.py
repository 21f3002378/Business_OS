"""People in the company, links to join, and a login that can be taken away (sprint 12)."""

from __future__ import annotations

import hashlib

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models.company import Membership
from app.models.invitation import Invitation
from app.models.org import Member
from app.models.work import Task
from conftest import PASSWORD, csrf_headers, login, make_company, make_staff, make_user

BASE = "/api/v1"


@pytest.fixture
def firm(app, clean_db):
    owner = make_user(app)
    company_id = make_company(app, owner)
    return company_id


def owner_client(app):
    client = app.test_client()
    login(client)
    return client


def post(client, url, body=None):
    return client.post(BASE + url, json=body or {}, headers=csrf_headers(client))


def add(client, company_id, **more):
    body = {"name": "Meera", "title": "Designer", "skills": ["web design"]} | more
    response = post(client, f"/companies/{company_id}/people", body)
    assert response.status_code == 200, response.get_json()
    return response.get_json()


def test_owner_adds_a_person_without_a_login(app, firm):
    client = owner_client(app)
    meera = add(client, firm)
    assert meera["status"] == "invited" and meera["has_login"] is False
    assert meera["skills"] == ["web design"]
    listed = client.get(f"{BASE}/companies/{firm}/people").get_json()["people"]
    assert [one["name"] for one in listed] == ["Ravi", "Meera"]


def test_staff_may_read_but_not_change_people(app, firm):
    make_staff(app, firm)
    client = app.test_client()
    login(client, "staff@example.com")
    assert client.get(f"{BASE}/companies/{firm}/people").status_code == 200
    denied = post(client, f"/companies/{firm}/people", {"name": "X", "title": "Y"})
    assert denied.status_code == 403


def test_boss_cannot_make_a_circle(app, firm):
    client = owner_client(app)
    one = add(client, firm, name="One")
    two = add(client, firm, name="Two", reports_to_id=one["id"])
    three = add(client, firm, name="Three", reports_to_id=two["id"])
    circle = post(client, f"/companies/{firm}/people/{one['id']}", {"reports_to_id": three["id"]})
    assert circle.status_code == 409 and circle.get_json()["error"]["code"] == "reports_in_circle"
    itself = post(client, f"/companies/{firm}/people/{one['id']}", {"reports_to_id": one["id"]})
    assert itself.status_code == 409


def test_too_many_skills_and_empty_names_are_refused(app, firm):
    client = owner_client(app)
    many = post(
        client,
        f"/companies/{firm}/people",
        {"name": "A", "title": "B", "skills": [f"skill {n}" for n in range(9)]},
    )
    assert many.status_code == 422
    blank = post(client, f"/companies/{firm}/people", {"name": "  ", "title": "B"})
    assert blank.status_code == 422


def invite(client, company_id, person):
    response = post(client, f"/companies/{company_id}/people/{person['id']}/invite")
    assert response.status_code == 200, response.get_json()
    path = response.get_json()["path"]
    assert path.startswith("/join#")
    return path.split("#", 1)[1]


def test_a_link_works_once_and_only_its_hash_is_saved(app, firm):
    client = owner_client(app)
    meera = add(client, firm)
    token = invite(client, firm, meera)
    with app.app_context():
        row = db.session.scalars(select(Invitation)).one()
        assert row.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert token not in row.token_hash
    guest = app.test_client()
    look = guest.post(f"{BASE}/invitations/look", json={"token": token})
    assert look.get_json()["person_name"] == "Meera"
    body = {"token": token, "email": "ravi@example.com", "password": PASSWORD}
    assert guest.post(f"{BASE}/invitations/accept", json=body).status_code == 200
    again = guest.post(f"{BASE}/invitations/accept", json=body | {"email": "other@example.com"})
    assert again.status_code == 403
    login(guest, "ravi@example.com")
    mine = guest.get(f"{BASE}/me").get_json()["memberships"]
    assert [m["role"] for m in mine] == ["staff"]
    everybody = client.get(f"{BASE}/companies/{firm}/people").get_json()["people"]
    listed = next(one for one in everybody if one["name"] == "Meera")
    assert listed["status"] == "active" and listed["has_login"] is True


def test_wrong_expired_and_cancelled_links_all_say_the_same(app, firm):
    client = owner_client(app)
    meera = add(client, firm)
    token = invite(client, firm, meera)
    guest = app.test_client()
    wrong = guest.post(f"{BASE}/invitations/look", json={"token": "x" * 40}).get_json()
    # A new link stops the old one
    newer = invite(client, firm, meera)
    old = guest.post(f"{BASE}/invitations/look", json={"token": token}).get_json()
    assert old == wrong
    with app.app_context():
        db.session.execute(
            Invitation.__table__.update()
            .where(Invitation.token_hash == hashlib.sha256(newer.encode()).hexdigest())
            .values(expires_at=Invitation.created_at)
        )
        db.session.commit()
    assert guest.post(f"{BASE}/invitations/look", json={"token": newer}).get_json() == wrong
    third = invite(client, firm, meera)
    post(client, f"/companies/{firm}/people/{meera['id']}/cancel-link")
    assert guest.post(f"{BASE}/invitations/look", json={"token": third}).get_json() == wrong


def test_a_bad_password_does_not_use_the_link_up(app, firm):
    client = owner_client(app)
    token = invite(client, firm, add(client, firm))
    guest = app.test_client()
    weak = guest.post(
        f"{BASE}/invitations/accept",
        json={"token": token, "email": "r@example.com", "password": "a"},
    )
    assert weak.status_code == 422
    good = guest.post(
        f"{BASE}/invitations/accept",
        json={"token": token, "email": "r@example.com", "password": PASSWORD},
    )
    assert good.status_code == 200


def join(app, client, company_id, email="ravi@example.com"):
    meera = add(client, company_id)
    token = invite(client, company_id, meera)
    guest = app.test_client()
    body = {"token": token, "email": email, "password": PASSWORD}
    assert guest.post(f"{BASE}/invitations/accept", json=body).status_code == 200
    login(guest, email)
    return meera, guest


def test_taking_the_login_away_works_at_once(app, firm):
    client = owner_client(app)
    meera, guest = join(app, client, firm)
    assert guest.get(f"{BASE}/companies/{firm}/people").status_code == 200
    assert post(client, f"/companies/{firm}/people/{meera['id']}/remove-login").status_code == 200
    assert guest.get(f"{BASE}/companies/{firm}/people").status_code == 404
    with app.app_context():
        assert (
            db.session.scalars(select(Membership).where(Membership.role == "staff")).first() is None
        )
        assert (
            db.session.scalars(select(Member).where(Member.display_name == "Meera")).one().user_id
            is None
        )


def test_a_person_who_leaves_loses_the_login_and_open_work(app, firm):
    client = owner_client(app)
    meera, guest = join(app, client, firm)
    left = post(client, f"/companies/{firm}/people/{meera['id']}/leave")
    assert left.get_json()["status"] == "retired"
    assert guest.get(f"{BASE}/companies/{firm}/people").status_code == 404
    with app.app_context():
        assert db.session.scalars(select(Task)).first() is None


def test_a_password_link_sets_a_new_password_and_logs_the_old_session_out(app, firm):
    client = owner_client(app)
    meera, guest = join(app, client, firm)
    response = post(client, f"/companies/{firm}/people/{meera['id']}/password-link")
    token = response.get_json()["path"].split("#", 1)[1]
    other = app.test_client()
    look = other.post(f"{BASE}/invitations/look", json={"token": token}).get_json()
    assert look["kind"] == "password" and look["email"] == "ravi@example.com"
    new = "another-long-password-77"
    done = other.post(f"{BASE}/invitations/accept", json={"token": token, "password": new})
    assert done.status_code == 200
    assert guest.get(f"{BASE}/me").status_code == 401
    fresh = app.test_client()
    assert (
        fresh.post(
            f"{BASE}/auth/login", json={"email": "ravi@example.com", "password": new}
        ).status_code
        == 200
    )


def test_a_person_with_a_login_cannot_get_a_join_link(app, firm):
    client = owner_client(app)
    meera, _ = join(app, client, firm)
    assert post(client, f"/companies/{firm}/people/{meera['id']}/invite").status_code == 409


def test_a_link_never_checks_a_password_of_an_existing_login(app, firm):
    make_user(app, "known@example.com")
    client = owner_client(app)
    token = invite(client, firm, add(client, firm))
    guest = app.test_client()
    body = {"token": token, "email": "known@example.com", "password": "guess-number-one-1"}
    for _ in range(3):
        refused = guest.post(f"{BASE}/invitations/accept", json=body)
        assert refused.status_code == 409 and refused.get_json()["error"]["code"] == "email_in_use"
    with app.app_context():
        assert (
            db.session.scalars(select(Membership).where(Membership.role == "staff")).first() is None
        )


def test_nobody_changes_a_password_that_opens_another_company(app, firm):
    client = owner_client(app)
    meera, _ = join(app, client, firm)
    with app.app_context():
        other_owner = make_user(app, "other@example.com")
        other = make_company(app, other_owner, name="Other")
        user = (
            db.session.scalars(select(Member).where(Member.display_name == "Meera")).one().user_id
        )
        db.session.add(Membership(company_id=other, user_id=user, role="staff"))
        db.session.commit()
    refused = post(client, f"/companies/{firm}/people/{meera['id']}/password-link")
    assert refused.status_code == 409 and refused.get_json()["error"]["code"] == "login_is_shared"


def test_taking_the_login_away_ends_an_open_password_link(app, firm):
    client = owner_client(app)
    meera, _ = join(app, client, firm)
    link = post(client, f"/companies/{firm}/people/{meera['id']}/password-link").get_json()
    token = link["path"].split("#", 1)[1]
    post(client, f"/companies/{firm}/people/{meera['id']}/remove-login")
    gone = app.test_client().post(f"{BASE}/invitations/look", json={"token": token})
    assert gone.status_code == 403


# --- A new person stands under a boss (sprint 22, bug 6) ---------------------------------------


def members_of(company_id):
    return db.session.scalars(select(Member).where(Member.company_id == company_id)).all()


def test_a_person_without_a_boss_gets_the_head_as_boss(app, firm):
    client = owner_client(app)
    made = add(client, firm, department_id=None)
    with app.app_context():
        member = db.session.get(Member, made["id"])
        head = next(
            each
            for each in members_of(firm)
            if each.kind == "ai" and each.owner_contact and each.reports_to_id is None
        )
        assert member.reports_to_id == head.id


def test_a_person_without_a_boss_gets_the_top_of_their_department(app, firm):
    client = owner_client(app)
    with app.app_context():
        members = members_of(firm)
        inside = {each.id: each for each in members if each.department_id}
        top = min(
            (
                each
                for each in inside.values()
                if each.reports_to_id not in inside
                or inside[each.reports_to_id].department_id != each.department_id
            ),
            key=lambda each: each.sort_order,
        )
        department = str(top.department_id)
        top_of_it = min(
            (
                each
                for each in inside.values()
                if str(each.department_id) == department
                and (
                    each.reports_to_id not in inside
                    or str(inside[each.reports_to_id].department_id) != department
                )
            ),
            key=lambda each: each.sort_order,
        ).id
    made = add(client, firm, department_id=department)
    with app.app_context():
        assert db.session.get(Member, made["id"]).reports_to_id == top_of_it


def test_a_boss_that_was_chosen_stays(app, firm):
    client = owner_client(app)
    boss = add(client, firm, name="Boss")["id"]
    made = add(client, firm, name="Below", reports_to_id=boss)
    with app.app_context():
        assert str(db.session.get(Member, made["id"]).reports_to_id) == boss
