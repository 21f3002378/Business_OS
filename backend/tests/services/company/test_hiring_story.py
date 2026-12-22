"""S5-11, the sprint's checkpoint: hire by sentence, first work, approve, end of probation.

Through the API and the queue, with the stand-in model, in a business with stock and in one
without.
"""

import uuid

import pytest
from office import Office, reading
from till import TODAY, Till

from app.extensions import db
from app.services.records import receivables
from conftest import csrf_headers, login, make_company, make_staff, make_user
from desk import at_once


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(receivables, "today_in", lambda company: TODAY)


class Owner:
    def __init__(self, app, client, company_id, sent_jobs, monkeypatch) -> None:
        self.app, self.client, self.company_id = app, client, company_id
        self.office = Office(company_id, sent_jobs, monkeypatch)

    def inside(self, work):
        with self.app.app_context():
            result = work()
            db.session.commit()
            db.session.remove()
        return result

    def work(self):
        self.inside(self.office.work)

    def call(self, method, path, body=None, status=200):
        response = self.client.open(
            f"/api/v1/companies/{self.company_id}{path}",
            method=method,
            json=body,
            headers=csrf_headers(self.client),
        )
        assert response.status_code == status, response.get_json()
        return response.get_json()

    def waiting(self) -> list[dict]:
        return self.call("GET", "/approvals?status=pending")["approvals"]

    def decide(self, request, decision="approve", **more):
        path = f"/approvals/{request['id']}/decide"
        return self.call("POST", path, {"decision": decision, **more})

    def team(self) -> dict[str, dict]:
        return {each["display_name"]: each for each in self.call("GET", "/org/graph")["members"]}


@pytest.fixture(params=["product_maker", "generic_business"])
def owner(app, owner_client, owner_id, sent_jobs, monkeypatch, request) -> Owner:
    company_id = make_company(app, owner_id, template_key=request.param)
    owner = Owner(app, owner_client, company_id, sent_jobs, monkeypatch)
    owner.inside(lambda: Till(company_id).owes("Joseph Fernandes", 419_400, days_ago=20) and None)
    return owner


def test_the_whole_story(app, owner):
    hiring = owner.call("GET", "/hiring")
    assert hiring["can_hire"] is True
    assert "Find customers who pay late and write a polite reminder for each" in hiring["offers"]

    wish = {"wish": "I need someone who reminds customers to pay"}
    task = owner.call("POST", "/hires", wish, 201)
    assert owner.call("POST", "/hires", wish, 200)["id"] == task["id"]
    assert task["contact_id"] == owner.team()["Aditi"]["id"]
    owner.work()

    [card] = owner.waiting()
    assert card["summary"] == "Hire Priya as Helping Hand."
    assert card["card"]["must_ask"] == ["Note that a customer was reminded, after you say yes"]
    assert "Priya" not in owner.team()

    # A double click, and one more in another window
    approved = at_once(app, owner.company_id, uuid.UUID(card["id"]), ["approve"] * 2)
    assert approved == ["approved"] * 2
    assert owner.decide(card)["status"] == "approved"

    priya = owner.team()["Priya"]
    assert priya["status"] == "probation"
    assert len(owner.team()) == {"product_maker": 7, "generic_business": 5}[template_of(owner)]
    done = owner.call("GET", f"/tasks/{task['id']}")
    assert (done["status"], done["headline"]) == (
        "done",
        "Priya joined the team as Helping Hand, on probation.",
    )

    # The first work of the new employee asks, whatever the rules say
    owner.call("PUT", "/policies", {"tool_key": "fin_note_reminders", "rule": "allow"})
    owner.work()
    [request] = owner.waiting()
    assert request["requested_by_id"] == priya["id"]
    assert request["card"]["reminders"][0]["text"].startswith("Hello Joseph Fernandes, ₹4,194")
    outcome = owner.decide(request)["outcome"]
    assert outcome["headline"] == "1 reminder is ready. Copy the text and send it yourself."

    owner.call("POST", f"/tasks/{request['task_id']}/mark", {"mark": "wrong"}, 422)
    owner.call("POST", f"/tasks/{request['task_id']}/mark", {"mark": "right"})
    path = f"/members/{priya['id']}"
    supervision = owner.call("GET", path)["supervision"]
    assert supervision["evidence"]["approved"] == supervision["evidence"]["marked_right"] == 1
    assert supervision["steps"] == ["end_probation", "pause", "let_go"]
    after = owner.call("POST", f"{path}/step", {"step": "end_probation"})
    assert (after["status"], after["supervision"]["ended_on"] is not None) == ("active", True)
    owner.call("POST", f"{path}/step", {"step": "let_go"})
    assert "Priya" not in owner.team()


def test_only_the_owner_reads_the_morning_brief(app, owner):
    aditi = owner.team()["Aditi"]["id"]
    assert owner.call("GET", "/overview")["brief"] is None
    task = owner.call("POST", "/tasks", {"member_id": aditi, "type": "org.morning_brief"}, 201)
    owner.work()

    seen = owner.call("GET", "/overview")
    assert seen["brief"]["task_id"] == task["id"]
    assert seen["brief"]["headline"] and seen["brief"]["advice"]
    assert seen["next_brief_at"] is not None

    make_staff(app, owner.company_id)
    owner.client = app.test_client()
    login(owner.client, "staff@example.com")
    seen = owner.call("GET", "/overview")
    assert (seen["brief"], seen["next_brief_at"]) == (None, None)
    detail = owner.call("GET", f"/tasks/{task['id']}")
    assert (detail["result"], detail["headline"]) == (None, None)


def template_of(owner) -> str:
    return owner.call("GET", "")["template_key"]


def test_a_refusal_through_the_api(owner):
    owner.office.reads = [reading(forbidden="move_money")]
    task = owner.call("POST", "/hires", {"wish": "Someone who pays my bills"}, 201)
    owner.work()

    result = owner.call("GET", f"/tasks/{task['id']}")["result"]

    assert result["reason"] == "No AI employee moves money. You pay yourself, from your own bank."
    assert owner.waiting() == []


ROUTES = [
    ("GET", "/hiring", None),
    ("POST", "/hires", {"wish": "Someone for the money"}),
    ("POST", "/members/{member}/step", {"step": "pause"}),
    ("POST", "/tasks/{member}/mark", {"mark": "right"}),
]


@pytest.fixture
def stranger(app, client, sent_jobs, monkeypatch) -> tuple[Owner, str]:
    """Bob's browser, pointed at Alice's company."""
    company_id = make_company(app, make_user(app, "alice@example.com"))
    owner = Owner(app, client, company_id, sent_jobs, monkeypatch)
    isha = owner.inside(lambda: str(owner.office.member("inventory_manager").id))
    return owner, isha


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_another_company_answers_404(app, client, stranger, method, path, body):
    bobs = make_company(app, make_user(app, "bob@example.com"), name="Bob's")
    login(client, "bob@example.com")
    owner, isha = stranger

    answer = owner.call(method, path.format(member=isha), body, 404)
    assert answer["error"]["code"] == "company_not_found"

    # Nor through his own company
    if "{member}" in path:
        owner.company_id = bobs
        owner.call(method, path.format(member=isha), body, 404)


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_staff_cannot_hire_or_decide_about_employees(app, client, stranger, method, path, body):
    owner, isha = stranger
    make_staff(app, owner.company_id)
    login(client, "staff@example.com")

    owner.call(method, path.format(member=isha), body, 403)


def test_staff_see_the_profile_without_the_evidence(app, client, stranger):
    owner, isha = stranger
    make_staff(app, owner.company_id)
    login(client, "staff@example.com")

    profile = owner.call("GET", f"/members/{isha}")

    assert (profile["status"], profile["supervision"]) == ("active", None)
