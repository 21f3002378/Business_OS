"""Sprint 25: the admin can switch a post off for the whole app."""

from app.core.history import Actor
from app.extensions import db
from app.services.accounts import app_settings
from app.services.company import posts, team_plan
from conftest import make_company


def switch_off(owner_id, keys):
    app_settings.put("posts_off", keys, by_id=owner_id)
    db.session.commit()


def test_a_post_that_is_off_is_in_no_catalog_and_on_no_card(app, ctx, owner_id):
    company = make_company(app, owner_id)
    switch_off(owner_id, "analyst")
    assert "analyst" not in {post.key for post in posts.catalogue(company)}
    assert team_plan.card_of(company, ["analyst"], []) is None


def test_whoever_holds_it_already_stays(app, ctx, owner_id):
    company = make_company(app, owner_id)
    posts.add_ai_post(company, "analyst", name=None, actor=Actor(kind="user", id=str(owner_id)))
    switch_off(owner_id, "analyst")
    assert posts.get_post(company, "analyst").holder == "ai"


def test_the_ceo_cannot_be_switched_off(app, ctx, owner_id):
    company = make_company(app, owner_id)
    switch_off(owner_id, "ceo")
    assert posts.get_post(company, "ceo").must
