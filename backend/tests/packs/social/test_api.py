"""S46-04, S46-06: the Posts page's routes. Owner only: a staff login is refused, another company's
owner and a company without the pack get 404. Every press calls a service; nothing is posted."""

from __future__ import annotations

import base64
import io
import uuid
import zipfile
from datetime import date, timedelta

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
    ("get", "/calendar", None),
    ("post", "/weeks/start", {}),
    ("get", "/weeks/2026-12-14", None),
    ("get", "/weeks/2026-12-14/pack.zip", None),
    ("post", f"/posts/{uuid.uuid4()}/posted", {"link": None}),
    ("post", f"/posts/{uuid.uuid4()}/skip", {}),
    ("post", f"/posts/{uuid.uuid4()}/write-again", {}),
    ("post", f"/posts/{uuid.uuid4()}/show-price", {"value": True}),
    ("post", "/exports/look", {"file_name": "a.csv", "content_base64": "YSxiCjEsMgo="}),
    ("post", "/exports/save", {"file_name": "a.csv", "content_base64": "YSxiCjEsMgo="}),
    ("get", "/numbers", None),
]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    ROUTES,
    ids=[f"{each[0]} {each[1].split('/')[1]} {n}" for n, each in enumerate(ROUTES)],
)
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


def _a_week(app, company_id) -> tuple[date, list[uuid.UUID]]:
    """An accepted plan with a post of this week with its texts, and one without."""
    monday = date.today() - timedelta(days=date.today().weekday())
    with app.app_context():
        plan = SocialPlan(
            id=uuid.uuid4(), company_id=company_id, month=monday.replace(day=1),
            goals=[{"id": "G1", "key": "show_work", "text": "Show finished work"}],
            state="accepted", data_origin="entered",
        )  # fmt: skip
        db.session.add(plan)
        db.session.flush()
        ids = []
        for number, (state, texts) in enumerate(
            (("written", {"Caption": "A new photo.", "Hashtags": "#design"}), ("planned", {}))
        ):
            post = SocialPost(
                id=uuid.uuid4(), company_id=company_id, plan_id=plan.id, platform="instagram",
                format="photo", day=monday + timedelta(days=number + 1), at="19:00",
                material={"kind": "photo", "title": "Gift box", "text": "x", "source": {}},
                because=["Show finished work"], texts=texts, state=state,
                data_origin="entered",
            )  # fmt: skip
            db.session.add(post)
            ids.append(post.id)
        db.session.commit()
        db.session.remove()
    return monday, ids


def test_the_week_the_pack_and_i_posted_it(app, client, firm):
    monday, (written, planned) = _a_week(app, firm)
    status, body = call(client, "get", url(firm, f"/weeks/{monday.isoformat()}"))
    assert status == 200 and [each["id"] for each in body["posts"]] == [str(written), str(planned)]
    first = body["posts"][0]
    assert list(first["texts"]) == ["Caption", "Hashtags"] and first["files"] == []
    assert body["too_big"] is False and body["earlier"] == []
    tuesday = (monday + timedelta(days=1)).isoformat()
    assert call(client, "get", url(firm, f"/weeks/{tuesday}"))[0] == 422

    response = client.get(url(firm, f"/weeks/{monday.isoformat()}/pack.zip"))
    assert response.status_code == 200 and response.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.data)) as made:
        assert made.namelist() == ["texts.txt"]
        assert "Caption: A new photo." in made.read("texts.txt").decode("utf-8")

    status, body = call(client, "post", url(firm, f"/posts/{written}/posted"), json={"link": "x"})
    assert status == 422
    link = "https://example.com/p/1"
    status, body = call(client, "post", url(firm, f"/posts/{written}/posted"), json={"link": link})
    assert status == 200 and body["state"] == "posted"
    status, again = call(client, "post", url(firm, f"/posts/{written}/posted"), json={})
    assert status == 200 and again["state"] == "posted"
    assert call(client, "post", url(firm, f"/posts/{planned}/posted"), json={})[0] == 409
    status, body = call(client, "post", url(firm, f"/posts/{planned}/write-again"), json={})
    assert status == 200 and body["asked"] is True and body["post"]["writing"] is True
    status, body = call(
        client, "post", url(firm, f"/posts/{planned}/show-price"), json={"value": True}
    )
    assert status == 422
    status, body = call(client, "post", url(firm, f"/posts/{planned}/skip"), json={})
    assert status == 200 and body["state"] == "skipped"
    month = (monday + timedelta(days=1)).isoformat()[:7]
    status, body = call(client, "get", url(firm, f"/calendar?month={month}"))
    # A skipped post is not on the calendar
    assert status == 200 and [each["id"] for each in body["posts"]] == [str(written)]
    # Without Zoya the week cannot be started
    status, body = call(client, "post", url(firm, "/weeks/start"), json={})
    assert status == 409 and body["error"]["code"] == "no_social_team"


def test_an_export_is_looked_at_and_saved_and_a_plain_sheet_is_refused(app, client, firm):
    plain = b"Day,Place\n2026-12-01,Market\n2026-12-08,Fair\n"
    youtube = (
        b"Content,Video title,Video publish time,Duration,Views\n"
        b"Total,,,,500\n"
        b'abc123def45,A talk,"Dec 3, 2026",480,300\n'
        b'xyz987uvw65,A tip,"Dec 5, 2026",40,200\n'
    )

    def body(content: bytes) -> dict:
        return {"file_name": "Table data.csv", "content_base64": base64.b64encode(content).decode()}

    status, answer = call(client, "post", url(firm, "/exports/look"), json=body(plain))
    assert status == 422 and answer["error"]["code"] == "not_an_export"
    status, answer = call(client, "post", url(firm, "/exports/look"), json=body(youtube))
    assert (
        status == 200 and answer["platform"] == "youtube" and answer["platform_name"] == "YouTube"
    )
    assert answer["row_count"] == 3 and answer["columns"][0]["label"] == "Content"
    status, answer = call(client, "post", url(firm, "/exports/save"), json=body(youtube))
    assert status == 201 and answer["platform"] == "youtube" and answer["row_count"] == 3
    status, answer = call(client, "get", url(firm, "/numbers"))
    # Saved, not read yet (the team reads it): no export to show, no lines
    assert status == 200 and answer["exports"] == [] and answer["lines"] == []
    assert len(answer["hints"]) == 3
