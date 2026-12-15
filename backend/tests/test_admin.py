"""The control room: 404 for everybody else, a code from the phone, numbers without secrets."""

from __future__ import annotations

import json
import re

import pytest
from flask import current_app
from sqlalchemy import func, select

from app.extensions import db
from app.models.admin import AdminLog
from app.models.auth import User
from app.models.work import Run, RunStep, Task
from app.services import admin_access, credits
from app.services.contacts import update_contact
from conftest import PASSWORD, csrf_headers, login, make_company, make_staff, make_user
from crew import KIND
from shop import USER, build_shop

BASE = "/api/v1"


def admin_routes(app):
    return [rule for rule in app.url_map.iter_rules() if rule.rule.startswith(f"{BASE}/admin")]


def code_of(user_id):
    with current_app.app_context():
        user = db.session.get(User, user_id)
        return admin_access.totp().generate_totp_password(user.tf_totp_secret)


@pytest.fixture
def room(app, clean_db):
    """An owner with a company, a staff login, and an admin."""
    owner = make_user(app)
    company = make_company(app, owner)
    make_staff(app, company)
    admin = make_user(app, "admin@example.com")
    with app.app_context():
        admin_access.make_admin(db.session.get(User, admin))
    return {"owner": owner, "company": company, "admin": admin}


def client_of(app, email):
    client = app.test_client()
    login(client, email)
    return client


def open_room(app, room):
    client = client_of(app, "admin@example.com")
    with app.app_context():
        code = code_of(room["admin"])
    done = client.post(f"{BASE}/admin/verify", json={"code": code}, headers=csrf_headers(client))
    assert done.status_code == 200, done.get_json()
    return client, code


def test_every_address_of_the_control_room_is_guarded(app):
    rules = admin_routes(app)
    assert len(rules) >= 8
    for rule in rules:
        assert getattr(app.view_functions[rule.endpoint], "admin_only", False), rule.rule


def test_everybody_else_gets_the_same_404(app, room):
    anonymous = app.test_client()
    others = {
        "nobody": anonymous,
        "owner": client_of(app, "owner@example.com"),
        "staff": client_of(app, "staff@example.com"),
    }
    # An admin who did not give the code yet gets 404 too, for everything but the code page
    admin_without_code = client_of(app, "admin@example.com")
    others["admin without code"] = admin_without_code
    for who, client in others.items():
        for rule in admin_routes(app):
            if (
                rule.rule.endswith(("/session", "/verify", "/close"))
                and who == "admin without code"
            ):
                continue
            url = re.sub(r"<[^>]*int:user_id>|<key>", "1", rule.rule)
            for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
                response = client.open(url, method=method, json={}, headers=_csrf(client))
                assert response.status_code == 404, (who, method, url, response.status_code)
                assert response.get_json()["error"]["code"] == "not_found"


def _csrf(client):
    cookie = client.get_cookie("XSRF-TOKEN")
    return {"X-XSRF-Token": cookie.value} if cookie else {}


def test_the_code_opens_it_and_works_once(app, room):
    client, code = open_room(app, room)
    assert client.get(f"{BASE}/admin/everything").status_code == 200
    again = app.test_client()
    login(again, "admin@example.com")
    replay = again.post(f"{BASE}/admin/verify", json={"code": code}, headers=csrf_headers(again))
    assert replay.status_code == 422
    wrong = again.post(f"{BASE}/admin/verify", json={"code": "000000"}, headers=csrf_headers(again))
    assert wrong.status_code == 422
    assert again.get(f"{BASE}/admin/everything").status_code == 404


def test_only_a_command_makes_an_admin(app, room):
    me = client_of(app, "owner@example.com").get(f"{BASE}/me").get_json()
    assert me["is_admin"] is False
    with app.app_context():
        user = db.session.get(User, room["owner"])
        assert not user.has_role("admin")
        admin_access.make_admin(user)
        admin_access.remove_admin(user)
        assert not db.session.get(User, room["owner"]).has_role("admin")


def test_the_numbers_equal_what_was_saved(app, room):
    with app.app_context():
        task = Task(
            company_id=room["company"],
            type=KIND,
            title="x",
            status="done",
            created_by_kind="system",
            data_origin="system",
        )
        db.session.add(task)
        db.session.flush()
        run = Run(
            company_id=room["company"],
            task_id=task.id,
            attempt=1,
            status="done",
            started_at=func.now(),
            data_origin="system",
        )
        db.session.add(run)
        db.session.flush()
        for seq in range(1, 4):
            db.session.add(
                RunStep(
                    company_id=room["company"],
                    run_id=run.id,
                    seq=seq,
                    kind="model",
                    name="m",
                    tokens_in=100,
                    tokens_out=50,
                    cost_micros=7,
                    data_origin="system",
                    provider="p",
                    model="m1",
                )
            )
        db.session.commit()
    client, _ = open_room(app, room)
    found = client.get(f"{BASE}/admin/everything").get_json()
    assert sum(day["calls"] for day in found["by_day"]) == 3
    assert sum(day["tokens"] for day in found["by_day"]) == 450
    assert found["numbers"]["today"] == {"calls": 3, "tokens": 450, "cost_micros": 21}
    assert found["by_kind_of_work"][0]["calls"] == 3
    assert found["by_model"][0]["model"] == "m1"
    owners = client.get(f"{BASE}/admin/owners").get_json()["owners"]
    assert owners[0]["this_month"]["calls"] == 3


def test_the_control_room_shows_nothing_of_a_business(app, room):
    with app.app_context():
        shop = build_shop(room["company"])
        update_contact(
            room["company"], shop.customer, changes={"phone": "+91 91234 56789"}, actor=USER
        )
        titles = [t for (t,) in db.session.execute(select(Task.title))]
    client, _ = open_room(app, room)
    seen = []
    for path in ("everything", "owners", f"owners/{room['owner']}", "settings", "log", "requests"):
        seen.append(client.get(f"{BASE}/admin/{path}").get_data(as_text=True))
    text = json.dumps(seen)
    for secret in ("Deccan Wax", "Craft Bazaar", "Soy wax", "Rose candle", "91234", "₹", *titles):
        assert secret not in text or secret in ("",), secret


def test_credits_asked_for_added_and_logged(app, room):
    owner = client_of(app, "owner@example.com")
    asked = owner.post(
        f"{BASE}/wallet/requests", json={"note": "Please"}, headers=csrf_headers(owner)
    )
    assert asked.get_json()["asked"] is True
    before = owner.get(f"{BASE}/wallet/entries").get_json()["credits_left"]
    admin, _ = open_room(app, room)
    assert admin.get(f"{BASE}/admin/requests").get_json()["requests"][0]["note"] == "Please"
    add = {"credits": 40, "note": "Paid by UPI", "request_id": "paid-0001"}
    url = f"{BASE}/admin/owners/{room['owner']}/credits"
    first = admin.post(url, json=add, headers=csrf_headers(admin))
    admin.post(url, json=add, headers=csrf_headers(admin))
    assert first.get_json()["credits_left"] == before + 40
    after = owner.get(f"{BASE}/wallet/entries").get_json()
    assert after["credits_left"] == before + 40
    assert owner.get(f"{BASE}/companies/{room['company']}/credits").get_json()["asked"] is False
    with app.app_context():
        actions = [a for (a,) in db.session.execute(select(AdminLog.action).order_by(AdminLog.seq))]
        assert actions.count("credits.added") == 1  # the second press is one entry and one line
        assert credits.balance(credits.wallet_of(room["owner"]).id) == before + 40


def test_a_setting_changes_at_once_and_is_logged(app, room):
    admin, _ = open_room(app, room)
    put = admin.put(
        f"{BASE}/admin/settings/credits_on", json={"value": True}, headers=csrf_headers(admin)
    )
    assert put.status_code == 200
    bad = admin.put(
        f"{BASE}/admin/settings/start_credits", json={"value": -5}, headers=csrf_headers(admin)
    )
    assert bad.status_code == 422
    unknown = admin.put(
        f"{BASE}/admin/settings/api_key", json={"value": "x"}, headers=csrf_headers(admin)
    )
    assert unknown.status_code == 422
    owner = client_of(app, "owner@example.com")
    assert owner.get(f"{BASE}/companies/{room['company']}/credits").get_json()["on"] is True
    assert PASSWORD


def test_a_worker_that_is_off_shows_red_and_a_tick_makes_it_green(app, room):
    from app.services.tick import run_tick

    admin, _ = open_room(app, room)
    red = admin.get(f"{BASE}/admin/everything").get_json()["running"]
    with app.app_context():
        current_app.extensions["redis"].delete("bos:tick")
    red = admin.get(f"{BASE}/admin/everything").get_json()["running"]
    assert red["green"] is False and "tick" in red["problems"][0]
    with app.app_context():
        run_tick()
    green = admin.get(f"{BASE}/admin/everything").get_json()["running"]
    assert green["green"] is True and green["seconds_since_tick"] <= 2


def test_five_wrong_codes_lock_the_codes(app, room):
    client = client_of(app, "admin@example.com")
    for _ in range(5):
        wrong = client.post(
            f"{BASE}/admin/verify", json={"code": "000000"}, headers=csrf_headers(client)
        )
        assert wrong.status_code == 422
    with app.app_context():
        right = code_of(room["admin"])
    refused = client.post(
        f"{BASE}/admin/verify", json={"code": right}, headers=csrf_headers(client)
    )
    assert refused.status_code == 422
    assert client.get(f"{BASE}/admin/everything").status_code == 404


def test_the_code_given_by_one_admin_does_not_open_it_for_the_next(app, room):
    client, _ = open_room(app, room)
    other = make_user(app, "admin2@example.com")
    with app.app_context():
        admin_access.make_admin(db.session.get(User, other))
    client.post(f"{BASE}/auth/logout", headers=csrf_headers(client))
    login(client, "admin2@example.com")
    assert client.get(f"{BASE}/admin/everything").status_code == 404


def test_a_write_without_the_token_is_refused_but_outsiders_still_get_404(app, room):
    client, _ = open_room(app, room)
    body = {"credits": 5, "note": "", "request_id": "no-token-0001"}
    url = f"{BASE}/admin/owners/{room['owner']}/credits"
    assert client.post(url, json=body).status_code == 400
    assert app.test_client().post(url, json=body).status_code == 404


def test_a_wrong_method_or_options_says_not_found(app, room):
    anonymous = app.test_client()
    assert anonymous.get(f"{BASE}/admin/verify").status_code == 404
    assert anonymous.post(f"{BASE}/admin/everything", json={}).status_code == 404
    assert anonymous.options(f"{BASE}/admin/everything").status_code == 404
