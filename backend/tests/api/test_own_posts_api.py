"""S47-06 to S47-08: the routes of an own post. The owner saves, tests, adds and uses a version;
a staff login gets 403, another company's owner 404 (D282). The stand-in model only."""

from __future__ import annotations

import pytest
from own_posts_data import design, stand_in

from app.engine.execution import execute_task
from conftest import csrf_headers, login, make_company, make_staff, make_user

BASE = "/api/v1/companies/{company}"
VERSION = "/own-posts/own_1/versions/1"
ROUTES = [
    ("get", "/own-posts/form", None),
    ("get", "/own-posts", None),
    ("post", "/own-posts", {"design": {"title": "Reply helper"}}),
    ("get", "/own-posts/own_1", None),
    ("put", "/own-posts/own_1", {"design": {"title": "Reply helper"}}),
    ("get", f"{VERSION}/exam-price", None),
    ("post", f"{VERSION}/exam", {}),
    ("post", f"{VERSION}/add", {}),
    ("post", f"{VERSION}/use", {}),
    ("get", "/definitions/post/own_1/history", None),
]
IDS = [f"{method} {path}" for method, path, _ in ROUTES]


@pytest.fixture
def shop(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Lotus Candles")
    login(client)
    return company_id


def call(client, method: str, path: str, company_id, body=None):
    response = client.open(
        BASE.format(company=company_id) + path,
        method=method.upper(),
        json=body,
        headers=csrf_headers(client),
    )
    return response.status_code, response.get_json()


def test_the_owner_saves_tests_and_adds_an_own_post(app, client, shop, monkeypatch):
    stand_in(monkeypatch)
    status, form = call(client, "get", "/own-posts/form", shop)
    assert status == 200
    assert [each["key"] for each in form["abilities"]] == [
        "ab.sort",
        "ab.write",
        "ab.fill_form",
        "ab.check",
        "ab.answer",
    ]
    support = next(each for each in form["departments"] if each["key"] == "customer_support")
    assert support["reports_to"]["title"]
    assert form["price"] == 10 and form["price_line"] == "This costs 10 credits. About a minute."

    status, made = call(client, "post", "/lists/text", shop, {"title": "Instagram reply"})
    assert status == 201
    status, saved = call(client, "post", "/own-posts", shop, {"design": design(made["key"])})
    assert status == 201
    assert (saved["key"], saved["version"], saved["state"]) == ("own_1", 1, "draft")
    assert saved["can_test"] and not saved["can_add"] and saved["member"] is None
    assert saved["reports_to"] == support["reports_to"]

    # A refused design gets a sentence
    status, refused = call(client, "post", "/own-posts", shop, {"design": {"title": "x"}})
    assert status == 422 and refused["error"]["message"]

    status, price = call(client, "get", f"{VERSION}/exam-price", shop)
    assert (status, price["credits"]) == (200, 10)
    status, started = call(client, "post", f"{VERSION}/exam", shop, {})
    assert status == 201 and started["is_new"]
    status, again = call(client, "post", f"{VERSION}/exam", shop, {})
    assert (status, again["task_id"], again["is_new"]) == (200, started["task_id"], False)
    with app.app_context():
        assert execute_task(started["task_id"]) == "done"

    status, tested = call(client, "get", "/own-posts/own_1", shop)
    assert tested["passed"] and tested["exam_line"].startswith("Passed: 5 of 5")
    assert tested["can_add"] and not tested["can_test"]
    status, added = call(client, "post", f"{VERSION}/add", shop, {"name": "Reply helper"})
    assert status == 200
    assert added["member"]["kind"] == "ai" and added["member"]["status"] == "probation"
    assert (added["state"], added["in_use_version"]) == ("probation", 1)

    status, listed = call(client, "get", "/own-posts", shop)
    assert [(each["key"], each["holder"]) for each in listed["posts"]] == [("own_1", "ai")]
    status, team = call(client, "get", "/posts", shop)
    own = next(each for each in team["posts"] if each["key"] == "own_1")
    assert own["own"] and own["version"] == 1
    status, history = call(client, "get", "/definitions/post/own_1/history", shop)
    assert status == 200 and [line["version"] for line in history["history"]] == [1]


@pytest.mark.parametrize(("method", "path", "body"), ROUTES, ids=IDS)
def test_staff_cannot_use_any_of_it(app, client, shop, method, path, body):
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, shop)
    login(client, "staff@example.com")
    status, _ = call(client, method, path, shop, body)
    assert status == 403


@pytest.mark.parametrize(("method", "path", "body"), ROUTES, ids=IDS)
def test_another_company_gets_404_for_every_route(app, client, shop, method, path, body):
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    status, _ = call(client, method, path, shop, body)
    assert status == 404
