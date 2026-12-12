"""S1-05: a company is visible only to its members; every company route is guarded."""

import uuid

import pytest
from flask import Flask, g
from flask_security import auth_required
from werkzeug.routing import UUIDConverter

from app import create_app
from app.core.scope import company_access, has_company_access, scoped
from app.extensions import db
from app.models.company import Membership
from app.models.org import Department
from conftest import REPO_DIR, csrf_headers, login, make_company, make_user


def company_route_problems(app: Flask) -> list[str]:
    problems = []
    for rule in app.url_map.iter_rules():
        if "company_id" not in rule.arguments:
            continue
        if not has_company_access(app.view_functions[rule.endpoint]):
            problems.append(f"{rule.rule} lacks @company_access")
        if not isinstance(rule._converters.get("company_id"), UUIDConverter):
            problems.append(f"{rule.rule} must use <uuid:company_id>")
    return problems


def test_every_company_route_has_company_access(app):
    assert company_route_problems(app) == []


def test_the_route_audit_catches_an_unguarded_route():
    other = Flask("audit-check")

    @other.get("/api/v1/companies/<company_id>/leak")
    def leak(company_id):
        return {}

    assert company_route_problems(other) == [
        "/api/v1/companies/<company_id>/leak lacks @company_access",
        "/api/v1/companies/<company_id>/leak must use <uuid:company_id>",
    ]


def test_a_member_reads_their_company(app, client):
    alice = make_user(app, "alice@example.com")
    company_id = make_company(app, alice)
    login(client, "alice@example.com")

    assert client.get(f"/api/v1/companies/{company_id}").status_code == 200
    assert client.get(f"/api/v1/companies/{company_id}/org/graph").status_code == 200


@pytest.mark.parametrize("path", ["", "/org/graph"])
def test_another_company_answers_404(app, client, path):
    alice = make_user(app, "alice@example.com")
    make_user(app, "bob@example.com")
    alices_company = make_company(app, alice)
    login(client, "bob@example.com")

    response = client.get(f"/api/v1/companies/{alices_company}{path}")

    assert response.status_code == 404
    assert response.get_json()["error"]["code"] == "company_not_found"


def test_another_company_looks_exactly_like_a_missing_one(app, client):
    alice = make_user(app, "alice@example.com")
    make_user(app, "bob@example.com")
    alices_company = make_company(app, alice)
    login(client, "bob@example.com")

    hidden = client.get(f"/api/v1/companies/{alices_company}")
    missing = client.get(f"/api/v1/companies/{uuid.uuid4()}")

    assert hidden.status_code == missing.status_code == 404
    assert hidden.get_json() == missing.get_json()


def test_a_malformed_company_id_is_404(owner_client):
    response = owner_client.get("/api/v1/companies/not-a-uuid")

    assert response.status_code == 404
    assert response.is_json


def test_a_staff_member_cannot_use_owner_only_routes(app, clean_db):
    guarded = create_app("testing", overrides={"FRONTEND_DIST_DIR": str(REPO_DIR / "no-dist")})

    @guarded.post("/api/v1/companies/<uuid:company_id>/owner-only")
    @auth_required()
    @company_access(role="owner")
    def owner_only(company_id):
        return {"company_id": str(g.company_id)}

    owner = make_user(app, "owner@example.com")
    staff = make_user(app, "staff@example.com")
    company_id = make_company(app, owner)
    with app.app_context():
        db.session.add(Membership(company_id=company_id, user_id=staff, role="staff"))
        db.session.commit()
        db.session.remove()

    client = guarded.test_client()
    login(client, "staff@example.com")
    refused = client.post(
        f"/api/v1/companies/{company_id}/owner-only", headers=csrf_headers(client)
    )
    assert refused.status_code == 403
    assert refused.get_json()["error"]["code"] == "forbidden"

    client = guarded.test_client()
    login(client, "owner@example.com")
    allowed = client.post(
        f"/api/v1/companies/{company_id}/owner-only", headers=csrf_headers(client)
    )
    assert allowed.status_code == 200
    assert allowed.get_json() == {"company_id": str(company_id)}


def test_scoped_refuses_to_run_without_a_company(ctx):
    with pytest.raises(RuntimeError, match="needs a company"):
        scoped(Department)


def test_scoped_returns_only_that_companys_rows(app, ctx):
    owner = make_user(app)
    first = make_company(app, owner, name="First")
    second = make_company(app, owner, name="Second")

    first_departments = db.session.scalars(scoped(Department, first)).all()

    assert first_departments
    assert {d.company_id for d in first_departments} == {first}
    assert second not in {d.company_id for d in first_departments}
