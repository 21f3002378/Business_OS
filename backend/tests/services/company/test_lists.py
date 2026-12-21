"""Sprint 27: a list is proposed by the Tool maker, checked by code, and made by the owner's yes."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import func, select
from talking import Browser

from app.core.errors import ValidationFailedError
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter, fill
from app.extensions import db
from app.models.control import Approval
from app.models.lists import CustomList, CustomRow
from app.services.accounts import data_export
from app.services.company import posts
from app.services.company.companies import get_company, today_in
from app.services.records import list_check, lists
from app.services.work import approvals, tasks
from conftest import make_company, make_staff


def vendors(**more):
    return {
        "name": "Vendors",
        "purpose": "Who we buy from.",
        "fields": [
            {"label": "Vendor", "kind": "text", "options": []},
            {"label": "GST number", "kind": "text", "options": []},
            {"label": "Phone", "kind": "phone", "options": []},
            {"label": "Next visit", "kind": "date", "options": []},
            {"label": "Yearly fee", "kind": "money", "options": []},
        ],
        "title_field": "Vendor",
        "reminder": {"field": "Next visit", "days_before": 2},
        "see": [],
        "change": [],
    } | more


@pytest.mark.parametrize(
    "label",
    ["Password", "Card number", "OTP", "Aadhaar no", "UPI PIN", "bank_login", "CVV"],
)
def test_secret_fields_are_refused(label):
    proposal = vendors()
    proposal["fields"].append({"label": label, "kind": "text", "options": []})
    checked = list_check.check(proposal, set())
    assert checked.definition is None
    assert "refused" in checked.refusals[0]


@pytest.mark.parametrize("label", ["Shipping", "Opening day", "Spinning speed", "Pincode"])
def test_ordinary_words_that_contain_pin_are_fine(label):
    proposal = vendors()
    proposal["fields"].append({"label": label, "kind": "text", "options": []})
    assert list_check.check(proposal, set()).definition is not None


def test_only_known_choices_are_read():
    proposal = vendors(see=["ceo", "made_up"], script="alert(1)")
    proposal["fields"].append({"label": "Formula", "kind": "formula"})
    checked = list_check.check(proposal, {"ceo"}).definition
    assert checked["see"] == ["ceo"]
    assert "script" not in checked
    assert "Formula" not in [field["label"] for field in checked["fields"]]


def test_too_many_fields_are_refused():
    proposal = vendors(
        fields=[{"label": f"Field {n}", "kind": "text", "options": []} for n in range(21)]
    )
    assert list_check.check(proposal, set()).definition is None


def test_a_reminder_needs_a_date_field_and_a_known_number_of_days():
    for reminder in (
        {"field": "Phone", "days_before": 2},
        {"field": "Next visit", "days_before": 5},
    ):
        assert list_check.check(vendors(reminder=reminder), set()).definition["reminder"] is None


@pytest.fixture()
def shop(app, ctx, owner_id):
    company = make_company(app, owner_id)
    actor = Actor(kind="user", id=str(owner_id))
    return company, actor, owner_id


def _script(monkeypatch, answer):
    def said(request, route):
        if "title_field" in (request.output_schema or {}).get("properties", {}):
            return answer
        return fill(request.output_schema)

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(said))


def _ask(company, actor, **more):
    member = posts.holder_of(company, "tool_maker") or posts.add_ai_post(
        company, "tool_maker", name=None, actor=actor
    )
    task, _ = tasks.create_task(
        company,
        type="tech.design_list",
        title="A new list",
        member=member,
        actor=actor,
        input={"words": "I need a list of my vendors"} | more,
    )
    db.session.commit()
    execute_task(task.id)
    db.session.expire_all()
    return task.id


def _waiting(company):
    return db.session.scalars(
        select(Approval).where(Approval.company_id == company, Approval.status == "pending")
    ).one_or_none()


def test_nothing_exists_before_the_yes_and_the_practice_saves_nothing(shop, monkeypatch, sent_jobs):
    company, actor, _ = shop
    _script(monkeypatch, vendors())
    _ask(company, actor)
    request = _waiting(company)
    assert request.summary == "Make a list: Vendors"
    assert len(request.card["list_proposal"]["rows"]) == 3
    assert db.session.scalar(select(func.count()).select_from(CustomList)) == 0
    assert db.session.scalar(select(func.count()).select_from(CustomRow)) == 0


def test_approving_twice_makes_one_list(shop, monkeypatch, sent_jobs):
    company, actor, _ = shop
    _script(monkeypatch, vendors())
    _ask(company, actor)
    request = _waiting(company)
    approvals.decide(company, request.id, "approve", actor=actor)
    approvals.decide(company, request.id, "approve", actor=actor)
    assert db.session.scalar(select(func.count()).select_from(CustomList)) == 1


def test_no_to_the_proposal_makes_nothing(shop, monkeypatch, sent_jobs):
    company, actor, _ = shop
    _script(monkeypatch, vendors())
    _ask(company, actor)
    approvals.decide(company, _waiting(company).id, "reject", actor=actor)
    assert db.session.scalar(select(func.count()).select_from(CustomList)) == 0


def test_a_proposal_with_a_card_number_never_reaches_the_owner(shop, monkeypatch, sent_jobs):
    company, actor, _ = shop
    bad = vendors()
    bad["fields"].append({"label": "Card number", "kind": "text", "options": []})
    _script(monkeypatch, bad)
    task_id = _ask(company, actor)
    assert _waiting(company) is None
    task = tasks.get_task(company, task_id)
    assert task.status == "needs_help"
    assert "Card number" in task.status_reason


def test_a_change_is_a_new_version_and_keeps_the_values(shop, monkeypatch, sent_jobs):
    company, actor, owner_id = shop
    owner = lists.Viewer(company, owner_id, owner=True)
    definition = list_check.check(vendors(), set()).definition
    found = lists.save(company, definition, actor=actor)
    keys = {f["label"]: f["key"] for f in found.definition["fields"]}
    lists.save_row(company, found.id, {keys["Phone"]: "98765"}, owner, actor=actor)

    smaller = vendors(reminder={"field": "", "days_before": 0})
    smaller["fields"] = [f for f in smaller["fields"] if f["label"] != "Phone"]
    smaller["fields"].append({"label": "City", "kind": "text", "options": []})
    _script(monkeypatch, smaller)
    _ask(company, actor, list_id=str(found.id))
    approvals.decide(company, _waiting(company).id, "approve", actor=actor)
    db.session.expire_all()

    found = lists.get_list(company, found.id, owner)
    assert found.version == 2
    by_label = {f["label"]: f for f in found.definition["fields"]}
    assert by_label["Phone"]["archived"] is True
    assert by_label["Vendor"]["key"] == keys["Vendor"]
    assert by_label["City"]["key"] not in keys.values()
    row = db.session.scalars(select(CustomRow)).one()
    assert row.data == {keys["Phone"]: "98765"}


@pytest.mark.parametrize(
    ("label", "value"),
    [
        ("Next visit", "soon"),
        ("Yearly fee", -1),
        ("Yearly fee", 1.5),
        ("Phone", 12),
        ("Vendor", "x" * 201),
    ],
)
def test_a_wrong_value_is_refused(shop, label, value):
    company, actor, owner_id = shop
    owner = lists.Viewer(company, owner_id, owner=True)
    found = lists.save(company, list_check.check(vendors(), set()).definition, actor=actor)
    key = next(f["key"] for f in found.definition["fields"] if f["label"] == label)
    with pytest.raises(ValidationFailedError):
        lists.save_row(company, found.id, {key: value}, owner, actor=actor)


def test_reminders_come_two_days_before_and_stop_after_the_day(shop):
    company, actor, owner_id = shop
    owner = lists.Viewer(company, owner_id, owner=True)
    found = lists.save(company, list_check.check(vendors(), set()).definition, actor=actor)
    keys = {f["label"]: f["key"] for f in found.definition["fields"]}
    today = today_in(get_company(company))
    for name, days in (("Soon", 2), ("Today", 0), ("Later", 3), ("Gone", -1)):
        data = {keys["Vendor"]: name, keys["Next visit"]: (today + timedelta(days)).isoformat()}
        lists.save_row(company, found.id, data, owner, actor=actor)
    assert [each["what"] for each in lists.due(company, owner)] == ["Today", "Soon"]


def test_lists_are_in_the_export():
    names = {table.name for table in data_export.exported_tables()}
    assert {"custom_lists", "custom_rows"} <= names


def test_asking_without_a_tool_maker_names_the_post(app, owner_id, ctx):
    company = make_company(app, owner_id)
    response = Browser(app).post(
        f"/api/v1/companies/{company}/lists/ask", {"words": "a list of vendors"}
    )
    assert response.status_code == 409
    assert "Tool maker" in response.get_json()["error"]["message"]


def test_staff_see_a_list_only_with_their_post_and_never_an_amount(app, shop):
    company, actor, owner_id = shop
    staff_id = make_staff(app, company)
    posts.mark_person(company, "delivery_person", name="Helper", actor=actor)
    member = posts.holder_of(company, "delivery_person")
    member.user_id = staff_id
    db.session.commit()
    owner = lists.Viewer(company, owner_id, owner=True)
    closed = lists.save(company, list_check.check(vendors(), set()).definition, actor=actor)
    shared = lists.save(
        company,
        list_check.check(
            vendors(name="Visits", see=["delivery_person"]), {"delivery_person"}
        ).definition,
        actor=actor,
    )
    fee = next(f["key"] for f in shared.definition["fields"] if f["kind"] == "money")
    lists.save_row(company, shared.id, {fee: 123456}, owner, actor=actor)
    closed_id, shared_id = closed.id, shared.id
    db.session.commit()

    client = Browser(app, "staff@example.com")
    base = f"/api/v1/companies/{company}/lists"
    assert [each["name"] for each in client.get(base).get_json()["lists"]] == ["Visits"]
    assert client.get(f"{base}/{closed_id}").status_code == 404
    body = client.get(f"{base}/{shared_id}").get_json()
    assert "Yearly fee" not in [f["label"] for f in body["fields"]]
    assert "123456" not in str(body)
    refused = client.post(f"{base}/{shared_id}/rows", {"data": {}})
    assert refused.status_code == 403


@pytest.mark.parametrize(
    "words",
    [
        "customers with credit card numbers and CVV",
        "staff bank account numbers and passwords",
        "a list of clients with their Aadhaar number",
        "my UPI PIN and OTP for each shop",
        "ग्राहकों के कार्ड नंबर",
    ],
)
def test_a_request_that_names_a_secret_is_refused_before_any_task_or_model(
    app, shop, words, monkeypatch
):
    from sqlalchemy import select

    from app.models.history import AuditEntry
    from app.models.work import Task

    company, actor, _ = shop
    posts.add_ai_post(company, "tool_maker", name=None, actor=actor)
    db.session.commit()
    calls = []
    monkeypatch.setattr(
        FakeAdapter, "script", staticmethod(lambda request, route: calls.append(1) or {})
    )
    response = Browser(app).post(f"/api/v1/companies/{company}/lists/ask", {"words": words})
    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "secret_refused"
    assert db.session.scalars(select(Task).where(Task.type == "tech.design_list")).all() == []
    assert calls == []
    rows = db.session.scalars(select(AuditEntry).where(AuditEntry.action == "list.refused")).all()
    assert len(rows) == 1
    assert words not in str(rows[0].__dict__)


def test_a_postal_pin_code_is_allowed_in_a_request(app, shop):
    from sqlalchemy import select

    from app.models.work import Task

    company, actor, _ = shop
    posts.add_ai_post(company, "tool_maker", name=None, actor=actor)
    db.session.commit()
    response = Browser(app).post(
        f"/api/v1/companies/{company}/lists/ask",
        {"words": "vendors with phone, PIN code and the next visit"},
    )
    assert response.status_code == 201
    assert len(db.session.scalars(select(Task).where(Task.type == "tech.design_list")).all()) == 1


def test_example_lines_follow_the_label_of_the_field():
    """S29-13: an "Email" column said "First example"."""
    from app.workforce.tool_maker import practice_rows

    rows = practice_rows(
        {
            "fields": [
                {"label": "Email", "kind": "text"},
                {"label": "Vendor name", "kind": "text"},
                {"label": "Delivery notes", "kind": "text"},
            ]
        }
    )

    assert rows[0][0] == "asha@example.com"
    assert rows[0][1] == "Asha Traders" and rows[1][1] == "Ravi Stores"
    assert rows[0][2] == "Delivery notes 1" and rows[2][2] == "Delivery notes 3"
    assert all("First example" not in str(each) for row in rows for each in row)
