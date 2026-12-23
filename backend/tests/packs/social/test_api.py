"""S46-04, S46-06: the Posts page's routes. Owner only: a staff login is refused, another company's
owner and a company without the pack get 404. Every press calls a service; nothing is posted."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from social_data import SETTINGS

from app.extensions import db
from app.models.company import CompanyPack
from app.packs.social import material
from app.packs.social.models import SocialPlan, SocialPost
from conftest import csrf_headers, login, make_company, make_staff, make_user


@pytest.fixture
def firm(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    with app.app_context():
        db.session.add(
            CompanyPack(company_id=company_id, pack_key="social", version=1, data_origin="entered")
        )
        db.session.commit()
        db.session.remove()
    login(client)
    return company_id


def url(company_id, path=""):
    return f"/api/v1/companies/{company_id}/social{path}"


def call(client, method, path, **more):
    response = getattr(client, method)(path, headers=csrf_headers(client), **more)
    return response.status_code, response.get_json()


def _a_plan(app, company_id) -> tuple[uuid.UUID, list[uuid.UUID]]:
    """A proposed plan of two posts, as the receiver keeps it."""
    with app.app_context():
        plan = SocialPlan(
            id=uuid.uuid4(), company_id=company_id, month=material.first_of_next(date.today()),
            goals=[{"id": "G1", "key": "show_work", "text": "Show finished work"}],
            state="proposed", data_origin="entered",
        )  # fmt: skip
        db.session.add(plan)
        db.session.flush()
        ids = []
        for day in (6, 9):
            post = SocialPost(
                id=uuid.uuid4(), company_id=company_id, plan_id=plan.id, platform="instagram",
                format="photo", day=plan.month.replace(day=day), at="19:00",
                material={"kind": "photo", "title": "Gift box", "text": "photo, 'Gift box'"},
                because=["Show finished work"], state="proposed", data_origin="entered",
            )  # fmt: skip
            db.session.add(post)
            ids.append(post.id)
        plan_id = plan.id
        db.session.commit()
        db.session.remove()
    return plan_id, ids


def test_settings_are_read_and_saved_by_the_owner(app, client, firm):
    status, body = call(client, "get", url(firm, "/settings"))
    assert status == 200 and body["settings"] is None
    choices = body["choices"]
    assert [each["key"] for each in choices["platforms"]] == ["youtube", "instagram", "linkedin"]
    assert {"key": "clip", "label": "Reel"} in choices["platforms"][1]["formats"]
    assert choices["per_month"] == {"fewest": 1, "most": 12}

    status, body = call(client, "put", url(firm, "/settings"), json=SETTINGS)
    assert status == 200 and body["settings"]["platforms"] == SETTINGS["platforms"]
    status, body = call(
        client, "put", url(firm, "/settings"), json=SETTINGS | {"tags": ["no hash"]}
    )
    assert status == 422 and body["error"]["fields"][0]["field"] == "tags"
    # Hindi words for a Hindi reader
    response = client.get(
        url(firm, "/settings"), headers=csrf_headers(client) | {"Accept-Language": "hi"}
    )
    assert response.get_json()["choices"]["platforms"][1]["name"] == "इंस्टाग्राम"


def test_plan_the_month_needs_settings_and_the_team(app, client, firm):
    status, body = call(client, "post", url(firm, "/plans/start"), json={})
    assert status == 409 and body["error"]["message"] == "Choose where you post first."
    call(client, "put", url(firm, "/settings"), json=SETTINGS)
    status, body = call(client, "post", url(firm, "/plans/start"), json={})
    assert status == 409 and body["error"]["code"] == "no_social_team"


def test_plans_are_listed_and_use_this_plan_moves_the_ticked_posts(app, client, firm):
    plan_id, (first, second) = _a_plan(app, firm)
    with app.app_context():
        month = db.session.get(SocialPlan, plan_id).month.isoformat()[:7]
    status, body = call(client, "get", url(firm, f"/plans?month={month}"))
    assert status == 200 and body["month"] == month and not body["planning"]
    (plan,) = body["plans"]
    assert plan["state"] == "proposed" and plan["state_label"] == "Waits for your OK"
    assert [each["format_label"] for each in plan["posts"]] == ["Photo post", "Photo post"]

    status, body = call(
        client, "post", url(firm, f"/plans/{plan_id}/accept"), json={"post_ids": [str(first)]}
    )
    assert status == 200 and body["state"] == "accepted"
    assert [each["state"] for each in body["posts"]] == ["planned", "skipped"]
    status, body = call(
        client, "post", url(firm, f"/plans/{plan_id}/accept"), json={"post_ids": [str(first)]}
    )
    assert status == 409 and body["error"]["message"] == "This plan was answered already."
    status, _ = call(client, "post", url(firm, f"/plans/{plan_id}/accept"), json={"post_ids": []})
    assert status == 422
    status, _ = call(
        client, "post", url(firm, f"/plans/{uuid.uuid4()}/accept"), json={"post_ids": [str(first)]}
    )
    assert status == 404


def test_material_lists_and_the_switch_of_an_order(app, client, firm):
    status, body = call(client, "get", url(firm, "/material"))
    assert status == 200 and body == {"work": [], "clips": [], "products": []}
    status, _ = call(
        client, "post", url(firm, f"/material/orders/{uuid.uuid4()}/may-post"), json={"value": True}
    )
    assert status == 404
    # The studio sells no products: About this product is not found
    status, _ = call(
        client, "put", url(firm, f"/material/items/{uuid.uuid4()}/about"), json={"text": "Hi."}
    )
    assert status == 404


ROUTES = [
    ("get", "/settings", None),
    ("put", "/settings", SETTINGS),
    ("get", "/material", None),
    ("post", f"/material/orders/{uuid.uuid4()}/may-post", {"value": True}),
    ("put", f"/material/items/{uuid.uuid4()}/about", {"text": "Hi."}),
    ("post", "/plans/start", {}),
    ("get", "/plans", None),
    ("post", f"/plans/{uuid.uuid4()}/accept", {"post_ids": [str(uuid.uuid4())]}),
]


@pytest.mark.parametrize(("method", "path", "body"), ROUTES, ids=lambda each: str(each)[:30])
def test_staff_are_refused_and_another_company_sees_nothing(app, client, firm, method, path, body):
    more = {"json": body} if body is not None else {}
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, firm)
    login(client, "staff@example.com")
    assert call(client, method, url(firm, path), **more)[0] == 403

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    assert call(client, method, url(firm, path), **more)[0] == 404


def test_a_company_without_the_pack_gets_404(app, client, owner_id):
    company_id = make_company(app, owner_id, name="Plain firm", template_key="generic_business")
    login(client)
    for method, path, body in ROUTES:
        more = {"json": body} if body is not None else {}
        assert call(client, method, url(company_id, path), **more)[0] == 404, path
