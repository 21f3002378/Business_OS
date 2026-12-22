"""S4-16, the sprint's checkpoint: a sale makes a material low, and everything follows.

Through the API and the queue, with the stand-in model.
"""

import uuid

import pytest
from sqlalchemy import select
from street import Street
from test_stock_report import TODAY

from app.engine.tick import run_tick
from app.extensions import db
from app.models.history import AuditEntry
from app.models.work import Run
from app.packs.inventory import position as position_module
from app.packs.inventory import restock as restock_module
from app.packs.inventory.position import on_order
from app.services.records import finance as finance_module
from app.services.records import ledger
from conftest import csrf_headers, login, make_company, make_staff
from desk import at_once


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    for module in (position_module, restock_module, finance_module):
        monkeypatch.setattr(module, "today_in", lambda company: TODAY)


class Owner:
    """The browser of the owner. Every context is closed before a request, as in test_task_api."""

    def __init__(self, app, client, company_id, sent_jobs) -> None:
        self.app, self.client, self.company_id = app, client, company_id
        with app.app_context():
            self.street = Street(company_id, sent_jobs)
            db.session.remove()

    def inside(self, work):
        with self.app.app_context():
            result = work(self.street)
            db.session.commit()
            db.session.remove()
        return result

    def call(self, method, path, body=None, status=200):
        response = self.client.open(
            f"/api/v1/companies/{self.company_id}{path}",
            method=method,
            json=body,
            headers=csrf_headers(self.client),
        )
        assert response.status_code == status, response.get_json()
        return response.get_json()

    def sell(self) -> dict:
        """One sale, one minute of the clock, and the worker. Returns the one request."""
        self.inside(lambda street: street.large_order())
        self.inside(lambda street: run_tick())
        self.inside(lambda street: street.work())
        [request] = self.call("GET", "/approvals?status=pending")["approvals"]
        return request

    def decide(self, request, decision, status=200, **more):
        body = {"decision": decision, **more}
        return self.call("POST", f"/approvals/{request['id']}/decide", body, status)

    def bought(self):
        return self.inside(lambda street: street.bought())


@pytest.fixture
def owner(app, owner_client, owner_id, sent_jobs) -> Owner:
    return Owner(app, owner_client, make_company(app, owner_id), sent_jobs)


def test_a_sale_leads_to_one_request_and_approving_orders_exactly_that(owner):
    assert owner.call("GET", "/approvals?status=pending")["approvals"] == []

    request = owner.sell()

    assert owner.bought() == (0, 0, 0)
    assert request["amount_minor"] == 151_500
    assert [
        (order["supplier_name"], [(line["name"], line["quantity"]) for line in order["lines"]])
        for order in request["card"]["orders"]
    ] == [("Deccan Glass", [("Jar", "101")]), ("Paper House", [("Box", "101")])]

    owner.decide(request, "approve")

    assert owner.bought() == (2, 2, 151_500)
    money = owner.inside(lambda street: ledger.totals(street.company_id))
    assert (money.cash_minor, money.promised_minor) == (2_000_000, 151_500)
    coming = owner.inside(
        lambda street: {
            name: on_order(street.company_id)[street.ids[name]].quantity for name in ("Jar", "Box")
        }
    )
    assert coming == {"Jar": 101, "Box": 101}
    entry = owner.inside(
        lambda street: db.session.scalars(
            select(AuditEntry.details).where(AuditEntry.action == "approval.approved")
        ).one()
    )
    assert entry["amount_minor"] == 151_500
    assert entry["outcome"]["total_minor"] == 151_500
    task = owner.call("GET", f"/tasks/{request['task_id']}")
    assert (task["status"], task["headline"]) == (
        "done",
        "Ordered 2 items from 2 suppliers for ₹1,515.",
    )
    assert [part["title"] for part in task["parts"]] == [
        "Stock report",
        "Purchase plan",
        "Funds check",
    ]
    assert {part["status"] for part in task["parts"]} == {"done"}
    # Each colleague ran once; Aditi once to hand out the work and once to recommend
    runs = owner.inside(lambda street: len(db.session.scalars(select(Run)).all()))
    assert runs == 5


def test_approving_twice_orders_once(owner):
    request = owner.sell()

    first = owner.decide(request, "approve")
    second = owner.decide(request, "approve")

    assert (first["status"], second["status"]) == ("approved", "approved")
    assert owner.bought() == (2, 2, 151_500)
    assert owner.decide(request, "reject", 409)["error"]["code"] == "already_decided"


def test_approving_at_the_same_moment_orders_once(app, owner):
    request = owner.sell()

    answers = at_once(app, owner.company_id, uuid.UUID(request["id"]), ["approve"] * 4)

    assert answers == ["approved"] * 4
    assert owner.bought() == (2, 2, 151_500)


@pytest.mark.parametrize(
    ("decision", "reason"), [("reject", None), ("reject", "Too much"), ("change", "Only the jars")]
)
def test_a_rejected_or_changed_request_does_nothing(owner, decision, reason):
    request = owner.sell()

    owner.decide(request, decision, reason=reason)

    assert owner.bought() == (0, 0, 0)
    owner.decide(request, "approve", 409)
    assert owner.bought() == (0, 0, 0)
    # The stock is still low, but nothing new starts by itself today
    owner.inside(lambda street: run_tick())
    assert owner.bought() == (0, 0, 0)


def test_the_restock_says_which_colleague_is_held_up_and_until_when(owner, app, monkeypatch):
    monkeypatch.setitem(app.config, "LIMIT_CALLS_PER_DAY", 0)
    owner.inside(lambda street: street.large_order())
    ceo = member_id(owner, "ceo")
    task = owner.call("POST", "/tasks", {"member_id": ceo, "type": "inv.restock"}, 201)
    assert task["held_up"] is None

    owner.inside(lambda street: street.work())

    listed = {each["type"]: each for each in owner.call("GET", "/tasks?view=today")["tasks"]}
    held_up = listed["inv.restock"]["held_up"]
    assert listed["inv.restock"]["status"] == "waiting_children"
    assert held_up["member_id"] == member_id(owner, "inventory_manager")
    assert held_up["status"] == "retry_scheduled"
    assert held_up["status_reason"].startswith("The limit of 0 AI calls per day is reached.")
    assert held_up["next_attempt_at"] is not None
    assert listed["inv.restock_plan"]["held_up"] is None
    assert owner.call("GET", f"/tasks/{task['id']}")["held_up"] == held_up


def test_staff_see_who_works_but_no_amount(app, owner, client, staff_sees_all):
    request = owner.sell()
    make_staff(app, owner.company_id)
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    login(client, "staff@example.com")

    owner.call("GET", "/approvals?status=pending", status=403)
    owner.decide(request, "approve", 403)
    seen = [owner.call("GET", f"/tasks/{request['task_id']}")]
    seen += [owner.call("GET", f"/tasks/{part['id']}") for part in seen[0]["parts"]]

    assert [task["title"] for task in seen] == [
        "Restock",
        "Stock report",
        "Purchase plan",
        "Funds check",
    ]
    assert "₹" not in str(seen)
    assert "minor" not in str(seen)


# --- S4-23: the owner talks to the top ----------------------------------------------------------


def member_id(owner, role) -> str:
    return str(owner.inside(lambda street: street.member(role).id))


def test_the_owner_asks_the_ceo_for_a_restock(owner):
    owner.inside(lambda street: street.large_order())
    ceo = member_id(owner, "ceo")

    task = owner.call("POST", "/tasks", {"member_id": ceo, "type": "inv.restock"}, 201)
    again = owner.call("POST", "/tasks", {"member_id": ceo, "type": "inv.restock"})

    assert again["id"] == task["id"]
    owner.inside(lambda street: street.work())
    [request] = owner.call("GET", "/approvals?status=pending")["approvals"]
    assert request["task_id"] == task["id"]


def test_the_ceo_passes_work_on_and_the_others_cannot_be_asked(owner):
    ceo, isha = member_id(owner, "ceo"), member_id(owner, "inventory_manager")
    report = {"type": "inv.stock_report"}

    error = owner.call("POST", "/tasks", report | {"member_id": isha}, 409)["error"]
    assert error["code"] == "ask_the_contact"
    assert error["message"] == "Please ask Aditi (CEO). Isha gets work from Aditi."
    assert owner.call("GET", "/tasks")["tasks"] == []

    task = owner.call("POST", "/tasks", report | {"member_id": ceo}, 201)
    assert (task["member_id"], task["contact_id"]) == (isha, ceo)


def test_the_profile_says_whom_to_ask_and_for_what(owner):
    ceo, isha = member_id(owner, "ceo"), member_id(owner, "inventory_manager")

    top = owner.call("GET", f"/members/{ceo}")
    below = owner.call("GET", f"/members/{isha}")

    assert [(r["button"], r["done_by_id"]) for r in top["requests"]] == [
        ("Prepare a restock", ceo),
        ("Write the brief now", ceo),
        ("Check stock now", isha),
    ]
    assert (top["contact_id"], below["contact_id"]) == (ceo, ceo)
    assert below["requests"] == []
    assert "Order supplies, after you say yes" in top["may_use"]


def test_another_contact_is_asked_for_the_work_below(owner):
    """A template can mark more contacts; then the nearest one is asked and tells."""
    isha = member_id(owner, "inventory_manager")

    def mark(street):
        street.member("inventory_manager").owner_contact = True

    owner.inside(mark)

    task = owner.call("POST", "/tasks", {"member_id": isha, "type": "inv.stock_report"}, 201)

    assert task["contact_id"] == isha
    top = owner.call("GET", f"/members/{member_id(owner, 'ceo')}")
    assert [r["button"] for r in top["requests"]] == ["Prepare a restock", "Write the brief now"]
