"""Work for people: given, started, handed in, accepted or sent back (sprint 12)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models.work import Task
from app.services.work.tasks import claim_task
from conftest import PASSWORD, csrf_headers, login, make_company, make_user

BASE = "/api/v1"


def work_of(client, company, person, title):
    url = f"/companies/{company}/people/{person}/work"
    return post(client, url, {"title": title})


def post(client, url, body=None):
    return client.post(BASE + url, json=body or {}, headers=csrf_headers(client))


@pytest.fixture
def team(app, clean_db):
    """An owner, Meera (a boss with a login) and Dev who reports to Meera."""
    owner = make_user(app)
    company = make_company(app, owner)
    boss = app.test_client()
    boss_owner = app.test_client()
    login(boss_owner)
    people = {}
    for name, email, boss_id in (
        ("Meera", "meera@example.com", None),
        ("Dev", "dev@example.com", "Meera"),
    ):
        made = post(
            boss_owner,
            f"/companies/{company}/people",
            {"name": name, "title": "Designer", "reports_to_id": people.get(boss_id, {}).get("id")},
        ).get_json()
        link = post(boss_owner, f"/companies/{company}/people/{made['id']}/invite").get_json()
        guest = app.test_client()
        body = {"token": link["path"].split("#", 1)[1], "email": email, "password": PASSWORD}
        assert guest.post(f"{BASE}/invitations/accept", json=body).status_code == 200
        login(guest, email)
        people[name] = made | {"client": guest}
    del boss
    return company, boss_owner, people


def test_whole_round_with_a_send_back(app, team):
    company, owner, people = team
    meera, dev = people["Meera"], people["Dev"]
    given = work_of(meera["client"], company, dev["id"], "New logo")
    assert given.status_code == 200, given.get_json()
    task = given.get_json()["id"]

    def step(who, name, **b):
        return post(who["client"], f"/companies/{company}/person-work/{task}/{name}", b)

    assert step(dev, "start").get_json()["status"] == "started"
    assert step(dev, "hand_in", note="First try").get_json()["status"] == "handed_in"
    # The person cannot accept their own work
    assert step(dev, "accept").status_code == 403
    mine = meera["client"].get(f"{BASE}/companies/{company}/my-work").get_json()
    assert [w["title"] for w in mine["to_check"]] == ["New logo"]
    assert "accept" in mine["to_check"][0]["may"] and "start" not in mine["to_check"][0]["may"]
    assert step(meera, "send_back").status_code == 422
    sent = step(meera, "send_back", note="Make it bigger").get_json()
    assert sent["status"] == "sent_back"
    seen = dev["client"].get(f"{BASE}/companies/{company}/my-work").get_json()["mine"][0]
    assert seen["notes"][-1]["text"] == "Make it bigger"
    assert step(dev, "hand_in").get_json()["status"] == "handed_in"
    assert step(meera, "accept").get_json()["status"] == "done"
    assert step(meera, "accept").status_code == 409


def test_nobody_else_can_give_or_check(app, team):
    company, owner, people = team
    meera, dev = people["Meera"], people["Dev"]
    # Dev is below Meera, not above her
    refused = work_of(dev["client"], company, meera["id"], "x")
    assert refused.status_code == 403
    task = post(
        owner, f"/companies/{company}/people/{dev['id']}/work", {"title": "Poster"}
    ).get_json()
    other = post(meera["client"], f"/companies/{company}/person-work/{task['id']}/start")
    assert other.status_code == 403  # only Dev may start his own work
    assert (
        post(owner, f"/companies/{company}/person-work/{task['id']}/take_back").status_code == 200
    )
    assert post(owner, f"/companies/{company}/person-work/{task['id']}/start").status_code == 403


def test_work_for_people_never_goes_to_an_ai(app, team):
    company, owner, people = team
    dev = people["Dev"]
    task = post(
        owner, f"/companies/{company}/people/{dev['id']}/work", {"title": "Poster"}
    ).get_json()
    with app.app_context():
        for status in ("given", "started", "handed_in", "sent_back"):
            row = db.session.get(Task, task["id"])
            row.status = status
            db.session.commit()
            assert claim_task(row.id) is None
        # Not even a task that somebody wrongly set to "ready" is a task for a worker of a
        # person: the type is not one that any employee knows
        assert db.session.scalars(select(Task).where(Task.status == "ready")).first() is None


def test_the_office_counts_work_of_people(app, team):
    company, owner, people = team
    dev = people["Dev"]
    first = work_of(owner, company, dev["id"], "Poster").get_json()["id"]
    work_of(owner, company, dev["id"], "Flyer")
    post(dev["client"], f"/companies/{company}/person-work/{first}/hand_in")
    live = owner.get(f"{BASE}/companies/{company}/org/live").get_json()
    mine = next(p for p in live["people"] if p["member_id"] == dev["id"])
    assert (mine["to_do"], mine["handed_in"]) == (1, 1)


# --- The sentence of the work (sprint 22, bug 6) -----------------------------------------------


def test_the_task_tells_the_note_of_the_person(app, team):
    company, owner, people = team
    meera, dev = people["Meera"], people["Dev"]
    task = work_of(meera["client"], company, dev["id"], "Roast").get_json()["id"]
    url = f"/companies/{company}/person-work/{task}"
    post(dev["client"], f"{url}/start")
    post(dev["client"], f"{url}/hand_in", {"note": "Roasted and packed 10 kg batch"})

    def note_for(client):
        found = client.get(f"{BASE}/companies/{company}/tasks/{task}")
        assert found.status_code == 200, found.get_json()
        return found.get_json()["last_note"]

    handed = {"step": "hand_in", "text": "Roasted and packed 10 kg batch"}
    assert note_for(owner) == handed
    assert note_for(meera["client"]) == handed
    assert note_for(dev["client"]) == handed

    made = post(owner, f"/companies/{company}/people", {"name": "Asha", "title": "Packer"})
    link = post(owner, f"/companies/{company}/people/{made.get_json()['id']}/invite").get_json()
    asha = app.test_client()
    body = {"token": link["path"].split("#", 1)[1], "email": "asha@example.com"}
    asha.post(f"{BASE}/invitations/accept", json=body | {"password": PASSWORD})
    login(asha, "asha@example.com")
    assert note_for(asha) is None


def test_hand_in_keeps_hours_and_refuses_a_wrong_number(app, team):
    company, owner, people = team
    meera, dev = people["Meera"], people["Dev"]
    task = work_of(meera["client"], company, dev["id"], "New logo").get_json()["id"]
    url = f"/companies/{company}/person-work/{task}"
    post(dev["client"], f"{url}/start")
    for wrong in (0, 0.1, 201, 2.3, "many"):
        answer = post(dev["client"], f"{url}/hand_in", {"hours": wrong})
        assert answer.status_code in (400, 422), (wrong, answer.get_json())
    # Hours belong to a hand-in only
    assert post(meera["client"], f"{url}/send_back", {"hours": 1}).status_code in (409, 422)
    assert post(dev["client"], f"{url}/hand_in", {"hours": 2.5}).status_code == 200
    with app.app_context():
        assert db.session.get(Task, task).input["hours"] == 2.5
    # Sent back and handed in again: the hours are added
    post(meera["client"], f"{url}/send_back", {"note": "Again"})
    post(dev["client"], f"{url}/start")
    post(dev["client"], f"{url}/hand_in", {"hours": 1.25})
    with app.app_context():
        assert db.session.get(Task, task).input["hours"] == 3.75
