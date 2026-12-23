"""S47-03 to S47-05: the routes of the company's own lists, own workflow versions and the history.
Owner only: a staff login gets 403, another company's owner 404 (D311)."""

from __future__ import annotations

import pytest

from conftest import csrf_headers, login, make_company, make_staff, make_user

BASE = "/api/v1/companies/{company}"
CHECKLIST = "video_hand_in"
ROUTES = [
    ("get", "/lists/own", None),
    ("get", f"/lists/checklist/{CHECKLIST}", None),
    ("post", f"/lists/checklist/{CHECKLIST}/copy", {}),
    ("put", f"/lists/checklist/{CHECKLIST}", {"values": {"title": "Ours"}}),
    ("post", "/lists/text", {"title": "Instagram reply", "values": {}}),
    ("get", "/workflows", None),
    ("post", "/workflows/quote/preview", {"values": {"settings": {"valid_days": 20}}}),
    ("post", "/workflows/quote/versions", {"values": {"settings": {"valid_days": 20}}}),
    ("get", "/definitions/workflow/quote/history", None),
    ("post", "/definitions/workflow/quote/go-back", {"version": 1}),
]
IDS = [f"{method} {path}" for method, path, _ in ROUTES]


@pytest.fixture
def firm(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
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


def test_the_owner_makes_a_version_of_the_quote_and_goes_back(client, firm):
    status, body = call(client, "get", "/workflows", firm)
    assert status == 200
    quote = next(card for card in body["workflows"] if card["key"] == "quote")
    assert quote["label"] == "Version 1, as it came"
    assert {s["key"]: s["value"] for s in quote["settings"]}["follow_up_after_days"] == 7

    status, seen = call(
        client,
        "post",
        "/workflows/quote/preview",
        firm,
        {"values": {"settings": {"follow_up_after_days": 5}}},
    )
    assert (status, seen) == (200, {"lines": ["Follow up after: 5 instead of 7."], "problems": []})
    status, saved = call(
        client,
        "post",
        "/workflows/quote/versions",
        firm,
        {"values": {"settings": {"follow_up_after_days": 5}}},
    )
    assert status == 201 and saved["version"] == 2
    assert saved["workflow"]["label"] == "Version 2, yours"

    status, back = call(client, "post", "/definitions/workflow/quote/go-back", firm, {"version": 1})
    assert (status, back) == (
        200,
        {"kind": "workflow", "key": "quote", "from_version": 2, "to_version": 1, "new_version": 3},
    )
    status, history = call(client, "get", "/definitions/workflow/quote/history", firm)
    assert status == 200
    lines = history["history"]
    assert [line["version"] for line in lines] == [3, 2, 1]
    assert lines[0]["made_by_you"] and not lines[2]["made_by_you"]
    assert lines[1]["change"] == ["Follow up after: 5 instead of 7."]
    status, again = call(
        client, "post", "/definitions/workflow/quote/go-back", firm, {"version": 3}
    )
    assert status == 422 and again["error"]["message"] == "This is the version in use."


def test_the_owner_copies_and_changes_a_checklist(client, firm):
    status, one = call(client, "get", f"/lists/checklist/{CHECKLIST}", firm)
    assert status == 200 and one["locked"] == ["link_given", "all_ticked"]
    assert one["label"] == "Version 1, as it came" and not one["yours"]

    status, copied = call(client, "post", f"/lists/checklist/{CHECKLIST}/copy", firm, {})
    assert status == 201 and copied["yours"] and copied["version"] == 1
    items = [{"key": e["key"], "text": e["text"]} for e in copied["body"]["items"]]
    status, changed = call(
        client,
        "put",
        f"/lists/checklist/{CHECKLIST}",
        firm,
        {"values": {"items": [*items, {"text": "The music is free"}]}},
    )
    assert status == 200 and changed["label"] == "Version 2, yours"
    status, wrong = call(
        client, "put", f"/lists/checklist/{CHECKLIST}", firm, {"values": {"items": items[2:]}}
    )
    assert status == 422 and "cannot be removed" in wrong["error"]["message"]
    status, made = call(client, "post", "/lists/text", firm, {"title": "Instagram reply"})
    assert status == 201 and made["key"] == "own_instagram_reply"
    status, listed = call(client, "get", "/lists/own", firm)
    keys = {(each["kind"], each["key"]) for each in listed["lists"]}
    assert {("checklist", CHECKLIST), ("text", "own_instagram_reply")} <= keys
    status, history = call(client, "get", f"/definitions/checklist/{CHECKLIST}/history", firm)
    assert [line["label"] for line in history["history"]] == [
        "Version 2, yours",
        "Version 1, as it came",
    ]
    status, missing = call(client, "get", "/lists/checklist/no_such_list", firm)
    assert status == 404


@pytest.mark.parametrize(("method", "path", "body"), ROUTES, ids=IDS)
def test_staff_cannot_use_any_of_it(app, client, firm, method, path, body):
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, firm)
    login(client, "staff@example.com")
    status, _ = call(client, method, path, firm, body)
    assert status == 403


@pytest.mark.parametrize(("method", "path", "body"), ROUTES, ids=IDS)
def test_another_company_gets_404_for_every_route(app, client, firm, method, path, body):
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    status, _ = call(client, method, path, firm, body)
    assert status == 404
