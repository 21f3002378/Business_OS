"""S17-02, S17-03, S17-09: how strong the AI of one employee is, and what it costs."""

import json

import pytest
from sqlalchemy import select
from test_gateway import context, fake  # noqa: F401  (the fixtures of the gateway tests)

from app.engine import gateway
from app.engine.catalog.paths import catalog_dir
from app.engine.gateway.routes import RoutesFile, levels_offered, load_routes, routes_for
from app.engine.gateway.types import ModelRequest, UserText
from app.extensions import db
from app.models.org import Member
from app.services.work import credits

FAST = ModelRequest(tier="fast", system="You help.", messages=(UserText("Hello?"),))


def level(context, value):  # noqa: F811
    db.session.execute(
        Member.__table__.update().where(Member.id == context.member_id).values(model_level=value)
    )
    db.session.commit()


@pytest.mark.parametrize(
    ("value", "model"),
    [
        (None, "fake-small"),
        ("light", "fake-small"),
        ("normal", "fake-small"),
        ("strong", "fake-large"),
    ],
)
def test_each_level_picks_its_model(context, fake, value, model):  # noqa: F811
    level(context, value)
    asked = fake(lambda request, route: "Hello.")

    gateway.complete(FAST, context)

    assert asked == [model]


def test_a_file_without_levels_ignores_a_level(app, ctx, tmp_path, monkeypatch):
    assert levels_offered() == ["light", "normal", "strong"]
    routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
    routes.pop("levels")
    path = tmp_path / "routes.json"
    path.write_text(json.dumps(routes), "utf-8")
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))

    assert levels_offered() == []
    assert [r.model for r in routes_for("fast", "strong")] == ["fake-small"]


def test_a_level_must_have_every_tier():
    routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
    routes["levels"]["strong"].pop("fast")
    with pytest.raises(ValueError, match="fast"):
        RoutesFile.model_validate(routes)


def test_strong_costs_three_times_and_no_level_costs_the_price(app, ctx):
    assert credits.price_for("cw.quote") == credits.price_of("cw.quote")
    assert credits.price_for("cw.quote", "light") == credits.price_of("cw.quote")
    assert credits.price_for("cw.quote", "strong") == 3 * credits.price_of("cw.quote")


@pytest.mark.parametrize("name", ["routes", "claude_routes", "fake_routes"])
def test_every_routes_file_is_whole(name):
    path = catalog_dir("models") / f"{name}.json"
    data = load_routes(path)
    assert all(model.prices for model in data.models.values())


def test_the_owner_chooses_a_level_and_sees_the_price(app, client, owner_id):
    from conftest import csrf_headers, login, make_company, make_staff

    company_id = make_company(app, owner_id)
    with app.app_context():
        member_id = db.session.scalar(
            select(Member.id).where(
                Member.company_id == company_id, Member.role_key == "inventory_manager"
            )
        )
    url = f"/api/v1/companies/{company_id}/members/{member_id}/model-level"
    login(client)
    found = client.get(url).get_json()
    assert [each["level"] for each in found["options"]] == ["light", "normal", "strong"]
    prices = {each["level"]: each["credits"] for each in found["options"]}
    assert prices["strong"] == 3 * prices["light"] > 0

    answer = client.put(url, json={"level": "strong"}, headers=csrf_headers(client))
    assert answer.get_json()["level"] == "strong"
    bad = client.put(url, json={"level": "huge"}, headers=csrf_headers(client))
    assert bad.status_code == 422
    with app.app_context():
        assert db.session.get(Member, member_id).model_level == "strong"

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, company_id)
    login(client, "staff@example.com")
    assert client.get(url).status_code == 403


@pytest.mark.parametrize("policy", ["sample_only", "owner_agrees"])
def test_the_data_rule_holds_for_every_route_of_every_level(app, owner_id, monkeypatch, policy):
    """A real company that has not agreed is never read by any model of any level (D27, D68);
    a made-up one may be."""
    from app.engine.gateway import _may_read
    from app.models.company import Company
    from conftest import make_company

    monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", policy)
    real_id = make_company(app, owner_id)
    with app.app_context():
        db.session.execute(
            Company.__table__.update().where(Company.id == real_id).values(is_sample=False)
        )
        db.session.commit()
        sample_id = make_company(app, owner_id, name="Sample")
        db.session.execute(
            Company.__table__.update().where(Company.id == sample_id).values(is_sample=True)
        )
        db.session.commit()
        for level in (None, "light", "normal", "strong"):
            for tier in ("fast", "standard", "reasoning"):
                for route in routes_for(tier, level):
                    assert not _may_read(route, real_id), (level, tier, route.model)
                    assert _may_read(route, sample_id), (level, tier, route.model)
