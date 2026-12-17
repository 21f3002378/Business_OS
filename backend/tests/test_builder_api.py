"""S6-04, S6-08, S6-12: the whole story through the API, and who may take part in it."""

import uuid

import pytest
from plans import DANCE, DANCE_SAID, POTTERY, POTTERY_SAID, Aditi, said

from app.cli.builder import load_businesses
from app.extensions import db
from app.models.company import Company
from app.packs.inventory.reconcile import check_records
from app.services.execution import execute_task
from conftest import csrf_headers, login, make_staff, make_user

API = "/api/v1"
BUSINESSES = load_businesses()


class Browser:
    """What the page does: look, answer, create, and let the worker run in between."""

    def __init__(self, client, sent_jobs) -> None:
        self.client = client
        self.sent_jobs = sent_jobs

    def send(self, method: str, path: str, body=None):
        send = getattr(self.client, method)
        return send(f"{API}{path}", json=body, headers=csrf_headers(self.client))

    def start(self, text=POTTERY, **more) -> dict:
        response = self.send("post", "/company-drafts", {"text": text} | more)
        assert response.status_code == 201, response.get_json()
        return response.get_json()

    def work(self, app) -> None:
        with app.app_context():
            while self.sent_jobs:
                execute_task(self.sent_jobs.pop(0)[0])
            db.session.remove()

    def plan(self, company_id: str) -> dict:
        return self.client.get(f"{API}/companies/{company_id}/plan").get_json()

    def proposal(self, app, text: str, *yes: str) -> dict:
        """From the text to the proposal, with these questions answered with yes."""
        company_id = self.start(text)["company_id"]
        self.work(app)
        plan = self.plan(company_id)
        if plan["state"] == "questions":
            asked = {question["key"] for question in plan["questions"]}
            answers = {key: True for key in yes if key in asked}
            path = f"/companies/{company_id}/plan/answers"
            plan = self.send("post", path, {"answers": answers}).get_json()
        assert plan["state"] == "proposal", plan
        return plan

    def create(self, plan: dict, **changes):
        proposal = plan["proposal"]
        body = {
            "company_name": proposal["company_name"] or "My Company",
            "departments": [d["key"] for d in proposal["departments"] if d["included"]],
            "people": proposal["people"],
        }
        return self.send("post", f"/companies/{plan['company_id']}/plan/create", body | changes)


@pytest.fixture
def aditi(app, client, monkeypatch) -> Aditi:
    return Aditi(make_user(app), monkeypatch)


@pytest.fixture
def browser(client, aditi, sent_jobs) -> Browser:
    login(client)
    return Browser(client, sent_jobs)


def test_from_a_text_to_a_company_with_stock(app, browser):
    plan = browser.proposal(app, POTTERY, "department:inventory")
    assert plan["head_name"] == "Aditi"
    # The page can say which limit comes with a department that the owner adds
    brought = {
        d["key"]: [limit["key"] for limit in d["limits"]] for d in plan["proposal"]["departments"]
    }
    assert brought["compliance"] == ["licence"]
    assert brought["sales"] == []
    response = browser.create(plan, company_name="Mitti Studio", names={"ceo": "Asha"})
    company = response.get_json()

    assert response.status_code == 200
    assert (company["name"], company["packs"]) == ("Mitti Studio", ["inventory"])
    base = f"{API}/companies/{company['id']}"
    graph = browser.client.get(f"{base}/org/graph").get_json()
    assert {"Classes", "Production"} <= {d["name"] for d in graph["departments"]}
    assert "Asha" in {m["display_name"] for m in graph["members"]}
    # The same stock page as in every product business, only empty
    assert browser.client.get(f"{base}/inventory/items").get_json()["items"] == []
    # A second click gives the same company
    again = browser.create(plan, company_name="Another")
    assert (again.status_code, again.get_json()["name"]) == (200, "Mitti Studio")
    me = browser.client.get(f"{API}/me").get_json()
    assert ([m["company_name"] for m in me["memberships"]], me["drafts"]) == (["Mitti Studio"], [])


def test_from_a_text_to_a_company_without_stock(app, browser, aditi):
    aditi.says = DANCE_SAID
    company = browser.create(browser.proposal(app, DANCE)).get_json()

    assert company["packs"] == []
    response = browser.client.get(f"{API}/companies/{company['id']}/inventory/items")
    assert response.status_code == 404


def test_a_draft_is_listed_and_can_be_continued_or_thrown_away(app, browser):
    started = browser.start()
    me = browser.client.get(f"{API}/me").get_json()
    assert me["memberships"] == []
    assert [draft["company_id"] for draft in me["drafts"]] == [started["company_id"]]
    assert started["state"] == "reading"

    # The same text again is the same draft
    again = browser.send("post", "/company-drafts", {"text": POTTERY})
    assert (again.status_code, again.get_json()["company_id"]) == (200, started["company_id"])

    path = f"/companies/{started['company_id']}/plan/throw-away"
    assert browser.send("post", path).status_code == 204
    assert browser.client.get(f"{API}/me").get_json()["drafts"] == []


def test_nothing_but_the_builder_answers_for_a_draft(app, browser):
    company_id = browser.start()["company_id"]
    paths = {
        rule.rule.replace("<uuid:company_id>", company_id)
        for rule in app.url_map.iter_rules()
        if rule.arguments == {"company_id"} and "GET" in rule.methods
    }
    plan = f"{API}/companies/{company_id}/plan"
    assert plan in paths
    assert len(paths) > 10
    for path in paths - {plan}:
        response = browser.client.get(path)
        assert response.status_code == 409, path
        assert response.get_json()["error"]["code"] == "company_is_draft"


def test_only_the_owner_gets_to_a_plan(app, client, browser):
    company_id = browser.start()["company_id"]
    make_user(app, "bob@example.com")
    make_staff(app, company_id)
    routes = [
        ("get", "", None),
        ("post", "/description", {"text": DANCE}),
        ("post", "/by-hand", None),
        ("post", "/answers", {"answers": {}}),
        ("post", "/create", {"company_name": "Mine", "departments": []}),
        ("post", "/throw-away", None),
    ]
    for email, status in (("bob@example.com", 404), ("staff@example.com", 403)):
        other = app.test_client()
        login(other, email)
        for method, path, body in routes:
            send = getattr(other, method)
            options = {"json": body} if body else {}
            response = send(
                f"{API}/companies/{company_id}/plan{path}", headers=csrf_headers(other), **options
            )
            assert response.status_code == status, (email, path)
    assert browser.plan(company_id)["state"] == "reading"


@pytest.mark.parametrize(
    "changes",
    [
        {"department_names": {"service": "Workshops"}},
        {"limits": []},
        {"departments": [{"key": "service", "name": "Workshops"}]},
        {"company_name": " "},
    ],
)
def test_names_of_departments_and_limits_cannot_be_sent(app, browser, changes):
    plan = browser.proposal(app, POTTERY)
    response = browser.create(plan, **changes)

    assert response.status_code == 422
    with app.app_context():
        assert db.session.get(Company, plan["company_id"]).draft


def test_a_real_company_is_made_by_ticking(app, browser, aditi):
    plan = browser.start(is_sample=False)
    assert (plan["state"], plan["by_hand"], plan["ai_may_read"]) == ("questions", True, False)

    answers = {"line:classes": True, "department:service": False}
    path = f"/companies/{plan['company_id']}/plan/answers"
    plan = browser.send("post", path, {"answers": answers}).get_json()
    service = next(d for d in plan["proposal"]["departments"] if d["key"] == "service")
    assert service["included"]
    company = browser.create(plan).get_json()

    assert not company["is_sample"]
    assert aditi.asked == []


def test_too_short_a_text_is_a_friendly_error(browser):
    response = browser.send("post", "/company-drafts", {"text": "A shop"})
    assert response.status_code == 422
    assert "two or three sentences" in response.get_json()["error"]["message"]


def _perfect(business: dict) -> dict:
    """A model that finds everything, and shows it with the first words of the text."""
    proof = " ".join(business["description"].split()[:6])
    kinds = {
        "classes": "classes",
        "shop": "resells",
        "projects for companies": "projects",
        "health": "visits",
        "by appointment": "visits",
        "service at the customer's home": "visits",
    }
    return said(
        lines=[(kinds.get(business["kind"], "makes"), "")],
        yes={key: proof for key in business["must_have"]},
        no={key: proof for key in business["must_not_have"]},
    )


@pytest.mark.parametrize("business", BUSINESSES, ids=lambda each: each["key"])
def test_every_test_business_becomes_a_valid_company(app, browser, aditi, business):
    aditi.says = _perfect(business)
    plan = browser.proposal(app, business["description"])
    departments = {d["key"] for d in plan["proposal"]["departments"] if d["included"]}

    assert set(business["must_have"]) <= departments
    assert not departments & set(business["must_not_have"])
    assert browser.create(plan).status_code == 200


@pytest.mark.parametrize(
    ("text", "says", "yes", "asks_for"),
    [
        (POTTERY, POTTERY_SAID, "department:inventory", "inv.restock"),
        (DANCE, DANCE_SAID, "", "fin.payment_reminders"),
    ],
)
def test_the_whole_story(app, browser, aditi, sent_jobs, text, says, yes, asks_for):
    """Text, answers, create, records, first day, and a request that the owner approves."""
    aditi.says = says
    company_id = browser.create(browser.proposal(app, text, yes)).get_json()["id"]
    base = f"/companies/{company_id}"
    sent_jobs.clear()

    def get(path):
        return browser.client.get(f"{API}{base}{path}").get_json()

    assert get("/hiring")["can_hire"]
    assert get("/made-up-records") == {"possible": True}
    assert browser.send("post", f"{base}/made-up-records").status_code == 201
    browser.work(app)
    assert get("/made-up-records") == {"possible": False}
    done = {task["type"] for task in get("/tasks")["tasks"] if task["status"] == "done"}
    assert {"org.fill_records", "fin.money_report", "org.morning_brief"} <= done

    if asks_for == "inv.restock":
        head = get("/org/graph")["members"][0]["id"]
        asked = browser.send("post", f"{base}/tasks", {"member_id": head, "type": asks_for})
        assert asked.status_code == 201
        browser.work(app)
    requests = get("/approvals?status=pending")["approvals"]
    asked_by = {get(f"/tasks/{each['task_id']}")["type"] for each in requests}
    assert asks_for in asked_by
    for request in requests:
        path = f"{base}/approvals/{request['id']}/decide"
        for _ in range(2):
            browser.send("post", path, {"decision": "approve"})
    decided = [each["status"] for each in get("/approvals")["approvals"]]
    assert decided == ["approved"] * len(requests)
    with app.app_context():
        assert [c.name for c in check_records(uuid.UUID(company_id)) if not c.ok] == []


def test_tick_boxes_without_a_text(app, browser, aditi):
    body = {"text": "", "is_sample": True, "by_hand": True}
    response = browser.send("post", "/company-drafts", body)
    assert response.status_code == 201, response.get_json()
    plan = response.get_json()
    assert (plan["state"], plan["by_hand"], plan["description"]) == ("questions", True, "")
    assert any(q["key"].startswith("limit:") for q in plan["questions"])
    assert aditi.asked == []

    again = browser.send("post", "/company-drafts", body)
    assert again.status_code == 200
    assert again.get_json()["company_id"] == plan["company_id"]

    short = browser.send("post", "/company-drafts", {"text": "short", "by_hand": False})
    assert short.status_code == 422
    assert short.get_json()["error"]["code"] == "too_short"
