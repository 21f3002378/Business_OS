"""S7-02 to S7-11 through the API: who may see it, and what the page gets."""

import uuid

import pytest
from sqlalchemy import select
from studio import CAFE_READING, CAFE_WRITES, PRICES, Studio

from app.engine.execution import execute_task
from app.extensions import db
from app.models.company import Company
from app.services.work.tasks import FINISHED
from conftest import csrf_headers, login, make_company, make_staff, make_user


@pytest.fixture
def firm(app, owner_client, owner_id, sent_jobs, monkeypatch) -> uuid.UUID:
    """A service firm with a price list, seen through the browser of its owner."""
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    with app.app_context():
        Studio(company_id, sent_jobs, monkeypatch)
        db.session.remove()
    return company_id


class Browser:
    def __init__(self, app, client, company_id, sent_jobs) -> None:
        self.app, self.client, self.sent_jobs = app, client, sent_jobs
        self.base = f"/api/v1/companies/{company_id}"

    def get(self, path, status=200):
        response = self.client.get(self.base + path)
        assert response.status_code == status, response.get_json()
        return response.get_json()

    def post(self, path, body=None, status=200, method="post"):
        send = getattr(self.client, method)
        response = send(self.base + path, json=body, headers=csrf_headers(self.client))
        assert response.status_code == status, response.get_json()
        return response.get_json()

    def enquire(self, status=201, **more):
        body = {"new_client": {"name": "Green Leaf Cafe"}, "text": CAFE_WRITES}
        body |= {"request_id": str(uuid.uuid4())} | more
        return self.post("/client-work/enquiries", body, status)

    def work(self):
        with self.app.app_context():
            while self.sent_jobs:
                execute_task(self.sent_jobs.pop(0)[0])
            db.session.remove()

    def approve(self, decision="approve", status=200):
        [request] = self.get("/approvals?status=pending")["approvals"]
        return self.post(f"/approvals/{request['id']}/decide", {"decision": decision}, status)


@pytest.fixture
def browser(app, owner_client, firm, sent_jobs):
    return Browser(app, owner_client, firm, sent_jobs)


# --- Who may see it -------------------------------------------------------------------------------

# The same for every worker that runs the tests
SOME_ID = uuid.UUID(int=7)
ROUTES = [
    ("get", "/client-work/repeating-bills", None),
    (
        "post",
        "/client-work/repeating-bills",
        {"contact_id": str(SOME_ID), "title": "X", "amount_minor": 1, "day_of_month": 1},
    ),
    ("post", f"/client-work/repeating-bills/{SOME_ID}/pause", None),
    ("get", "/client-work/follow-up-days", None),
    ("put", "/client-work/follow-up-days", {"days": 5}),
    ("get", "/client-work/price-list", None),
    ("post", "/client-work/price-list", {"name": "X", "unit": "each", "price_minor": 1}),
    ("patch", f"/client-work/price-list/{SOME_ID}", {"price_minor": 1}),
    ("get", "/client-work/enquiries", None),
    (
        "post",
        "/client-work/enquiries",
        {"new_client": {"name": "A"}, "text": "Hi", "request_id": str(SOME_ID)},
    ),
    ("get", f"/client-work/enquiries/{SOME_ID}", None),
    ("post", f"/client-work/enquiries/{SOME_ID}/quote", {}),
    ("post", f"/client-work/quotes/{SOME_ID}/answer", {"answer": "accepted"}),
    ("post", f"/client-work/parts/{SOME_ID}/done", {}),
    ("post", f"/client-work/parts/{SOME_ID}/invoice", {}),
    ("get", f"/client-work/enquiries/{SOME_ID}/delivery", None),
    ("post", f"/client-work/quotes/{SOME_ID}/deliver-now", {}),
    ("post", f"/client-work/deliveries/{SOME_ID}/sent", {}),
    ("post", f"/client-work/deliveries/{SOME_ID}/answer", {"text": "Looks good"}),
    ("post", f"/client-work/deliveries/{SOME_ID}/client-ok", {}),
    ("post", f"/client-work/deliveries/{SOME_ID}/changes", {}),
    ("get", "/client-work/support", None),
    ("post", "/client-work/support", {"contact_id": str(SOME_ID), "text": "Hello"}),
    ("post", f"/client-work/support/{SOME_ID}/mark", {"state": "done"}),
    # S45-12: the rooms of the office
    ("get", "/internal-orders", None),
]


def call(client, company_id, method, path, body):
    headers = {} if method == "get" else csrf_headers(client)
    url = f"/api/v1/companies/{company_id}{path}"
    return getattr(client, method)(url, headers=headers, **({"json": body} if body else {}))


def test_every_route_of_the_pack_is_tested_here(app):
    found = {
        rule.rule.split("<uuid:company_id>")[1].split("<")[0]
        for rule in app.url_map.iter_rules()
        if rule.endpoint.startswith("client_work.")
    }
    assert found == {path.split(str(SOME_ID))[0] for _, path, _ in ROUTES}


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_a_company_without_the_pack_answers_404(app, owner_client, owner_id, method, path, body):
    company_id = make_company(app, owner_id)
    response = call(owner_client, company_id, method, path, body)
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "pack_not_used"


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_staff_see_no_prices(app, firm, method, path, body):
    make_staff(app, firm)
    client = app.test_client()
    login(client, "staff@example.com")
    assert call(client, firm, method, path, body).status_code == 403


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_another_owner_gets_404(app, firm, method, path, body):
    make_user(app, "bob@example.com")
    client = app.test_client()
    login(client, "bob@example.com")
    response = call(client, firm, method, path, body)
    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "company_not_found"


def test_records_of_another_company_do_not_exist_here(app, browser, owner_id):
    """Both companies belong to the same owner, so only the query can keep them apart."""
    enquiry = browser.enquire()
    item = browser.get("/client-work/price-list")["items"][0]
    browser.post(f"/client-work/enquiries/{enquiry['id']}/quote", {}, 201)
    browser.work()
    browser.approve()
    quote = browser.get(f"/client-work/enquiries/{enquiry['id']}")["quote"]

    other = make_company(app, owner_id, name="Other", template_key="service_firm")
    there = Browser(app, browser.client, other, [])
    there.get(f"/client-work/enquiries/{enquiry['id']}", 404)
    there.post(f"/client-work/enquiries/{enquiry['id']}/quote", {}, 404)
    there.post(f"/client-work/quotes/{quote['id']}/answer", {"answer": "accepted"}, 404)
    there.post(f"/client-work/parts/{quote['parts'][0]['id']}/done", None, 404)
    there.post(f"/client-work/parts/{quote['parts'][0]['id']}/invoice", None, 404)
    there.post(f"/client-work/price-list/{item['id']}", {"price_minor": 1}, 404, method="patch")
    there.enquire(404, new_client=None, contact_id=enquiry["contact_id"])
    assert there.get("/client-work/enquiries")["enquiries"] == []


# --- The price list -------------------------------------------------------------------------------


def test_the_price_list_is_kept_through_the_api(browser):
    body = {"name": " Photo shoot ", "unit": "day", "price_minor": 15_000_00}
    item = browser.post("/client-work/price-list", body, 201)
    assert item["name"] == "Photo shoot"
    path = f"/client-work/price-list/{item['id']}"
    assert browser.post(path, {"price_minor": 5}, method="patch")["price_minor"] == 5
    assert browser.post(path, {"status": "archived"}, method="patch")["status"] == "archived"

    shown = browser.get("/client-work/price-list")
    assert shown["currency"] == "INR"
    assert {each["name"] for each in shown["items"]} == {*PRICES, "Photo shoot"}
    again = browser.post("/client-work/price-list", body | {"name": "logo"}, 409)
    assert again["error"]["code"] == "name_taken"


@pytest.mark.parametrize(
    "wrong", [{"price_minor": 0}, {"price_minor": 10.5}, {"name": " "}, {"unit": "x" * 21}]
)
def test_a_wrong_line_is_refused(browser, wrong):
    body = {"name": "X", "unit": "each", "price_minor": 1} | wrong
    browser.post("/client-work/price-list", body, 422)


# --- Enquiries ------------------------------------------------------------------------------------


def test_an_enquiry_twice_is_one(browser):
    request_id = str(uuid.uuid4())
    first = browser.enquire(request_id=request_id)
    assert browser.enquire(200, request_id=request_id)["id"] == first["id"]
    shown = browser.get("/client-work/enquiries")
    assert [each["id"] for each in shown["enquiries"]] == [first["id"]]
    assert shown["ai_reads"] is True
    assert (first["stage"], first["client"], first["quote"]) == ("new", "Green Leaf Cafe", None)


def test_the_client_is_either_new_or_known(browser):
    browser.enquire(422, new_client=None)
    browser.enquire(422, contact_id=str(uuid.uuid4()))
    known = browser.enquire()
    again = browser.enquire(new_client=None, contact_id=known["contact_id"])
    assert again["contact_id"] == known["contact_id"]


def test_a_real_company_is_told_to_choose_the_lines(app, browser, firm):
    with app.app_context():
        db.session.get_one(Company, firm).is_sample = False
        db.session.commit()
    enquiry = browser.enquire()
    assert browser.get("/client-work/enquiries")["ai_reads"] is False

    logo = next(i for i in browser.get("/client-work/price-list")["items"] if i["name"] == "Logo")
    path = f"/client-work/enquiries/{enquiry['id']}/quote"
    twice = [{"item_id": logo["id"], "quantity": 1}] * 2
    assert browser.post(path, {"lines": twice}, 409)["error"]["code"] == "line_twice"
    browser.post(path, {"lines": [{"item_id": logo["id"], "quantity": "1.234"}]}, 422)

    started = browser.post(path, {"lines": [{"item_id": logo["id"], "quantity": 2}]}, 201)
    assert started["stage"] == "preparing"
    browser.work()
    assert browser.get(f"/client-work/enquiries/{enquiry['id']}")["stage"] == "to_approve"


def test_the_ceo_cannot_be_asked_for_a_quote_about_nothing(app, browser):
    from app.models.org import Member

    with app.app_context():
        head = db.session.scalar(select(Member.id).where(Member.role_key == "ceo"))
    answer = browser.post("/tasks", {"member_id": str(head), "type": "cw.quote"}, 409)
    assert answer["error"]["code"] == "cannot_run"


def test_the_whole_list_shows_every_stage(browser, sent_jobs):
    first = browser.enquire()
    browser.post(f"/client-work/enquiries/{first['id']}/quote", {}, 201)
    shown = browser.get("/client-work/enquiries")["enquiries"][0]
    assert shown["stage"] == "preparing" and shown["task_id"]
    browser.work()
    browser.approve()
    shown = browser.get("/client-work/enquiries")["enquiries"][0]
    assert shown["stage"] == "quoted"
    quote = shown["quote"]
    assert quote["total_minor"] == 1_15_000_00 and not quote["too_old"]
    assert [line["quantity"] for line in quote["lines"]] == ["1", "7", "3"]
    assert [part["is_next"] for part in quote["parts"]] == [False, False, False]
    assert CAFE_READING["no_price"][0] in quote["letter"]
    assert "waiting_approval" not in FINISHED
