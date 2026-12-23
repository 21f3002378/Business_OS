"""S1-06 and S1-07: creating a company from a template, and the company API."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.errors import ValidationFailedError
from app.core.history import Actor
from app.core.scope import scoped
from app.extensions import db
from app.models import AuditEntry, Company, CompanyPack, Department, Event, Member, Membership
from app.services.company.companies import create_company
from conftest import OWNER_EMAIL, csrf_headers, make_company

# --- The service -----------------------------------------------------------------------


def test_creating_a_company_copies_the_template(ctx, owner_id):
    company = create_company(
        owner_id=owner_id,
        name="  Diya Candles  ",
        template_key="product_maker",
        is_sample=False,
        actor=Actor(kind="user", id=str(owner_id)),
    )

    assert company.name == "Diya Candles"
    assert (company.template_key, company.template_version) == ("product_maker", 5)
    assert (company.currency, company.timezone) == ("INR", "Asia/Kolkata")

    departments = db.session.scalars(scoped(Department, company.id)).all()
    assert {d.key for d in departments} == {
        "leadership",
        "inventory",
        "procurement",
        "production",
        "sales",
        "finance",
    }

    members = db.session.scalars(scoped(Member, company.id)).all()
    heads = [m for m in members if m.reports_to_id is None]
    assert len(heads) == 1
    head = heads[0]
    assert head.role_key == "ceo"
    assert all(m.reports_to_id == head.id for m in members if m is not head)
    # The owner talks to the top only (D43)
    assert [m.role_key for m in members if m.owner_contact] == ["ceo"]
    assert {m.kind for m in members} == {"ai", "human"}

    membership = db.session.scalar(scoped(Membership, company.id))
    assert (membership.user_id, membership.role) == (owner_id, "owner")
    packs = db.session.scalars(scoped(CompanyPack, company.id)).all()
    assert [p.pack_key for p in packs] == ["inventory"]


def test_creation_is_recorded_with_the_employees_who_can_work(ctx, owner_id):
    company = create_company(
        owner_id=owner_id,
        name="Diya Candles",
        template_key="product_maker",
        is_sample=False,
        actor=Actor(kind="user", id=str(owner_id)),
    )

    events = db.session.scalars(scoped(Event, company.id).order_by(Event.seq)).all()
    assert [e.type for e in events] == [
        "company.created",
        *["employee.spec_installed"] * 4,
        # The restock and the weekly look (S45-02)
        "workflow.installed",
        "workflow.installed",
    ]
    assert events[0].payload["company_id"] == str(company.id)
    assert events[0].dispatched_at is None
    assert events[0].seq > 0

    entries = db.session.scalars(scoped(AuditEntry, company.id)).all()
    assert {e.action for e in entries} == {
        "company.created",
        "employee.spec_installed",
        "workflow.installed",
    }
    entries.sort(key=lambda entry: entry.action)
    assert (entries[0].actor_kind, entries[0].actor_id) == ("user", str(owner_id))
    assert entries[0].target_id == str(company.id)


def test_a_real_company_keeps_system_data_apart_from_sample_data(ctx, owner_id):
    company = create_company(
        owner_id=owner_id,
        name="Diya Candles",
        template_key="product_maker",
        is_sample=False,
        actor=Actor.system(),
    )

    assert company.is_sample is False
    assert company.data_origin == "entered"
    origins = {d.data_origin for d in db.session.scalars(scoped(Department, company.id))}
    origins |= {m.data_origin for m in db.session.scalars(scoped(Member, company.id))}
    assert origins == {"system"}


def test_every_copied_row_of_a_sample_company_is_generated(ctx, owner_id):
    company = create_company(
        owner_id=owner_id,
        name="Sitara Candles (sample)",
        template_key="product_maker",
        is_sample=True,
        actor=Actor.system(),
    )

    assert company.is_sample is True
    assert company.data_origin == "generated"
    for model in (Department, Member, CompanyPack):
        rows = db.session.scalars(scoped(model, company.id)).all()
        assert rows and {row.data_origin for row in rows} == {"generated"}, model.__name__


def test_an_unknown_template_is_refused(ctx, owner_id):
    with pytest.raises(ValidationFailedError) as error:
        create_company(
            owner_id=owner_id,
            name="Mystery",
            template_key="space_mining",
            is_sample=False,
            actor=Actor.system(),
        )

    assert error.value.code == "unknown_template"


def test_a_failed_creation_leaves_nothing_behind(ctx):
    with pytest.raises(IntegrityError):
        create_company(
            owner_id=999_999,  # no such user: the membership insert fails
            name="Ghost",
            template_key="product_maker",
            is_sample=False,
            actor=Actor.system(),
        )

    for model in (Company, Department, Member, Event, AuditEntry):
        assert db.session.scalar(select(func.count()).select_from(model)) == 0, model.__name__


# --- The API ---------------------------------------------------------------------------


def test_templates_endpoint_lists_the_templates(owner_client):
    response = owner_client.get("/api/v1/templates")

    assert response.status_code == 200
    keys = {t["key"] for t in response.get_json()["templates"]}
    assert keys == {"product_maker", "generic_business", "service_firm", "software_firm"}


def test_post_companies_creates_one_owned_by_the_caller(owner_client):
    response = owner_client.post(
        "/api/v1/companies",
        json={"name": "Diya Candles", "template_key": "product_maker", "is_sample": True},
        headers=csrf_headers(owner_client),
    )

    assert response.status_code == 201
    company = response.get_json()
    assert company["name"] == "Diya Candles"
    assert company["role"] == "owner"
    assert company["is_sample"] is True
    assert company["packs"] == ["inventory"]

    me = owner_client.get("/api/v1/me").get_json()
    assert me["user"]["email"] == OWNER_EMAIL
    assert me["memberships"] == [
        {
            "company_id": company["id"],
            "company_name": "Diya Candles",
            "role": "owner",
            "is_sample": True,
            "packs": ["inventory"],
            "archived": False,
            "speech_agreed": False,
        }
    ]


@pytest.mark.parametrize(
    "body, bad_fields",
    [
        ({}, {"name", "template_key"}),
        ({"name": "", "template_key": "product_maker"}, {"name"}),
        ({"name": "   ", "template_key": "product_maker"}, {"name"}),
        ({"name": "x" * 121, "template_key": "product_maker"}, {"name"}),
        ({"name": "Diya", "template_key": "product_maker", "extra": 1}, {"extra"}),
        ({"name": "Diya", "template_key": "product_maker", "is_sample": "maybe"}, {"is_sample"}),
    ],
)
def test_an_invalid_body_gives_422_in_the_error_format(owner_client, body, bad_fields):
    response = owner_client.post("/api/v1/companies", json=body, headers=csrf_headers(owner_client))

    assert response.status_code == 422
    error = response.get_json()["error"]
    assert error["code"] == "validation_error"
    assert error["message"] == "Some details are missing or not valid."
    assert {field["field"] for field in error["fields"]} == bad_fields


def test_an_unknown_template_gives_422(owner_client):
    response = owner_client.post(
        "/api/v1/companies",
        json={"name": "Diya", "template_key": "space_mining"},
        headers=csrf_headers(owner_client),
    )

    assert response.status_code == 422
    assert response.get_json()["error"]["code"] == "unknown_template"


def test_get_company_returns_it_with_the_callers_role(app, owner_client, owner_id):
    company_id = make_company(app, owner_id, name="Diya Candles")

    response = owner_client.get(f"/api/v1/companies/{company_id}")

    assert response.status_code == 200
    body = response.get_json()
    assert (body["id"], body["name"], body["role"]) == (str(company_id), "Diya Candles", "owner")


def test_the_org_graph_has_one_head_and_the_template_departments(app, owner_client, owner_id):
    company_id = make_company(app, owner_id)

    response = owner_client.get(f"/api/v1/companies/{company_id}/org/graph")

    assert response.status_code == 200
    graph = response.get_json()
    assert graph["company_id"] == str(company_id)
    assert [d["name"] for d in graph["departments"]] == [
        "Leadership",
        "Inventory",
        "Procurement",
        "Production",
        "Sales",
        "Finance",
    ]
    members = {m["id"]: m for m in graph["members"]}
    assert len(members) == 6
    heads = [m for m in members.values() if m["reports_to_id"] is None]
    assert [h["title"] for h in heads] == ["CEO"]
    assert len(graph["edges"]) == 5
    assert all(edge["source"] == heads[0]["id"] for edge in graph["edges"])
    kinds = {m["title"]: m["kind"] for m in members.values()}
    assert kinds["Production Lead"] == "human"
    assert kinds["Inventory Manager"] == "ai"
