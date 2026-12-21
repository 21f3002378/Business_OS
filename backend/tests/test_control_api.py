"""S4-08, S4-09: deciding and setting rules through the API, and who sees amounts."""

import pytest

from app.core.task_kinds import TaskKind, register_task_kinds
from app.extensions import db
from conftest import csrf_headers, login, make_company, make_staff, make_user
from crew import KIND
from desk import BUY, Desk


class Web:
    """One logged-in browser and the company it looks at."""

    def __init__(self, client, company_id) -> None:
        self.client, self.base = client, f"/api/v1/companies/{company_id}"

    def call(self, method, path, body=None):
        response = self.client.open(
            self.base + path, method=method, json=body, headers=csrf_headers(self.client)
        )
        return response.status_code, response.get_json()


@pytest.fixture
def desk(app, owner_id, sent_jobs):
    """Each step in its own app context: an open one would share the login."""
    from crew import Crew

    company_id = make_company(app, owner_id)

    def step(work):
        with app.app_context():
            result = work(holder[0]) if holder else None
            db.session.remove()
        return result

    holder = []
    with app.app_context():
        holder.append(Desk(Crew(company_id, sent_jobs)))
        db.session.remove()
    step.company_id = company_id
    return step


@pytest.fixture
def waiting(desk):
    """The ids of a request that waits for the owner, and of its task."""

    def ask(open_desk):
        approval = open_desk.request()
        return str(approval.id), str(approval.task_id)

    return desk(ask)


@pytest.fixture
def browse(app):
    def open_as(email, company_id):
        client = app.test_client()
        login(client, email)
        return Web(client, company_id)

    return open_as


ROUTES = [
    ("GET", "/approvals", None),
    ("POST", "/approvals/{approval}/decide", {"decision": "approve"}),
    ("GET", "/decisions", None),
    ("GET", "/policies", None),
    ("PUT", "/policies", {"tool_key": BUY, "rule": "allow"}),
    ("POST", "/tasks/{task}/dismiss", None),
]


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_only_the_owner_decides(app, waiting, browse, desk, method, path, body):
    approval_id, task_id = waiting
    path = path.format(approval=approval_id, task=task_id)
    make_staff(app, desk.company_id)
    make_user(app, "stranger@example.com")

    assert browse("staff@example.com", desk.company_id).call(method, path, body)[0] == 403
    status, answer = browse("stranger@example.com", desk.company_id).call(method, path, body)
    assert (status, answer["error"]["code"]) == (404, "company_not_found")
    assert desk(Desk.spent) == []


def test_another_companys_request_does_not_exist(app, waiting, browse, desk):
    other = make_company(app, make_user(app, "stranger@example.com"))
    approval_id, task_id = waiting
    web = browse("stranger@example.com", other)

    decided = web.call("POST", f"/approvals/{approval_id}/decide", {"decision": "approve"})
    assert decided[1]["error"]["code"] == "approval_not_found"
    assert web.call("POST", f"/tasks/{task_id}/dismiss")[1]["error"]["code"] == "task_not_found"
    assert desk(Desk.spent) == []


def test_the_owner_decides_in_the_browser(waiting, browse, desk):
    approval_id, task_id = waiting
    web = browse("owner@example.com", desk.company_id)

    status, listed = web.call("GET", "/approvals?status=pending")
    assert (status, [a["id"] for a in listed["approvals"]]) == (200, [approval_id])
    assert web.call("GET", f"/tasks/{task_id}")[1]["approval"] == listed["approvals"][0]

    path = f"/approvals/{approval_id}/decide"
    first, again = (web.call("POST", path, {"decision": "approve"}) for _ in range(2))
    assert first[0] == again[0] == 200
    assert first[1]["status"] == again[1]["status"] == "approved"
    assert desk(Desk.spent) == [10_000]

    status, answer = web.call("POST", path, {"decision": "reject"})
    assert (status, answer["error"]["message"]) == (409, "You already approved this.")
    assert web.call("POST", path, {"decision": "maybe"})[0] == 422


def test_a_healthy_task_cannot_be_dismissed(waiting, browse, desk):
    web = browse("owner@example.com", desk.company_id)

    status, answer = web.call("POST", f"/tasks/{waiting[1]}/dismiss")
    assert (status, answer["error"]["code"]) == (409, "nothing_to_dismiss")


def test_rules_can_be_read_and_replaced(waiting, browse, desk):
    web = browse("owner@example.com", desk.company_id)
    assert web.call("GET", "/policies")[1]["policies"] == []

    for limit in (5_000, 7_000):
        rule = {"tool_key": BUY, "rule": "report", "limit_amount_minor": limit}
        assert web.call("PUT", "/policies", rule)[0] == 200

    [saved] = web.call("GET", "/policies")[1]["policies"]
    assert (saved["rule"], saved["applies_to"], saved["limit_amount_minor"]) == (
        "report",
        "all",
        7_000,
    )


@pytest.mark.parametrize(
    ("wrong", "status"),
    [
        ({"tool_key": "nothing"}, 404),
        ({"applies_to": "role", "target": "ghost"}, 404),
        ({"applies_to": "member", "target": "not-an-id"}, 404),
        ({"target": "ceo"}, 422),
        ({"rule": "maybe"}, 422),
        ({"limit_amount_minor": -1}, 422),
        ({"limit_quantities": {"x": "many"}}, 422),
    ],
)
def test_a_rule_that_makes_no_sense_is_refused(waiting, browse, desk, wrong, status):
    web = browse("owner@example.com", desk.company_id)

    assert web.call("PUT", "/policies", {"tool_key": BUY, "rule": "ask"} | wrong)[0] == status
    assert web.call("GET", "/policies")[1]["policies"] == []


def test_staff_see_the_work_but_no_amount(app, waiting, browse, desk, staff_sees_all):
    approval_id, task_id = waiting
    desk(lambda d: register_task_kinds(TaskKind(KIND, d.crew._run, owner_only=True)))
    make_staff(app, desk.company_id)
    owner = browse("owner@example.com", desk.company_id)
    body = {"decision": "reject", "reason": "₹100 is too much"}
    assert owner.call("POST", f"/approvals/{approval_id}/decide", body)[0] == 200

    web = browse("staff@example.com", desk.company_id)
    status, task = web.call("GET", f"/tasks/{task_id}")
    assert (status, task["status"]) == (200, "cancelled")
    for hidden in ("result", "headline", "status_reason", "approval"):
        assert task[hidden] is None
    [listed] = web.call("GET", "/tasks")[1]["tasks"]
    assert (listed["headline"], listed["status_reason"]) == (None, None)

    seen = owner.call("GET", f"/tasks/{task_id}")[1]
    assert seen["headline"] == "I recommend 10 boxes."
    assert seen["approval"]["amount_minor"] == 10_000


def test_past_decisions_come_newest_first_with_the_owners_words(desk, browse):
    def three(open_desk):
        return [str(open_desk.request().id) for _ in range(3)]

    first, second, third = desk(three)
    web = browse("owner@example.com", desk.company_id)
    assert web.call("GET", "/decisions")[1] == {"decisions": [], "next_cursor": None}

    web.call("POST", f"/approvals/{third}/decide", {"decision": "approve"})
    web.call("POST", f"/approvals/{first}/decide", {"decision": "reject", "reason": "Too much"})

    page = web.call("GET", "/decisions?limit=1")[1]
    assert [(each["id"], each["reason"]) for each in page["decisions"]] == [(first, "Too much")]
    rest = web.call("GET", f"/decisions?cursor={page['next_cursor']}")[1]
    assert [(each["id"], each["status"]) for each in rest["decisions"]] == [(third, "approved")]
    assert rest["decisions"][0]["outcome"]["headline"]
    # The one that still waits is not a decision yet
    assert second not in str(page) + str(rest)


@pytest.mark.parametrize(
    ("template", "actions"),
    [
        (
            "product_maker",
            {"inv_order_supplies": ("Order supplies", True), "fin_note_reminders": ()},
        ),
        ("generic_business", {"fin_note_reminders": ("Note that customers are reminded", False)}),
    ],
)
def test_rules_can_be_made_for_what_the_company_uses(app, owner_id, browse, template, actions):
    company_id = make_company(app, owner_id, template_key=template)

    seen = browse("owner@example.com", company_id).call("GET", "/policies")[1]

    found = {a["tool_key"]: (a["label"], a["costs_money"]) for a in seen["actions"]}
    ours = {key: value for key, value in found.items() if key in actions}
    assert ours.keys() == actions.keys()
    assert all(not value or ours[key] == value for key, value in actions.items())
    # Hiring is always asked, so it is not in the list
    assert "org_hire" not in found
    assert seen["currency"] == "INR"
    if template == "generic_business":
        assert "inv_order_supplies" not in found
