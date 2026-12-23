"""S46-13: the samples for the Posts page. The studio's finished work that may be posted and its
settings, the candle maker's products with their "about" lines and its settings for photo posts,
made-up product photos; no model is called and no plan is made while a sample is made."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import func, select

from app.cli.demo import make_orders_sample
from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.company import CompanyPack
from app.models.org import Member
from app.models.work import Task
from app.packs.inventory.models import Item
from app.packs.social import material
from app.packs.social import settings as social_settings
from app.packs.social.models import SocialPlan
from app.packs.social.readers import ABOUT
from app.scenarios import client_orders
from app.scenarios.loader import load_scenario
from app.scenarios.spec import load_spec
from app.services.company.companies import today_in

SAMPLES = Path(__file__).resolve().parents[3] / "scripts" / "samples"
UNTIL = date(2025, 12, 13)


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, SAMPLES / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _social_work(company_id) -> int:
    """Plans made, and tasks of the social team or of its abilities."""
    plans = db.session.scalar(
        select(func.count()).select_from(SocialPlan).where(SocialPlan.company_id == company_id)
    )
    tasks = db.session.scalar(
        select(func.count())
        .select_from(Task)
        .where(
            Task.company_id == company_id,
            Task.type.like("social.%")
            | Task.type.like("ab.pick_posts%")
            | Task.type.like("ab.write.post%"),
        )
    )
    return plans + tasks


def test_studio_sample_has_material_that_may_be_posted(app, ctx, owner_id):
    company = make_orders_sample(owner_id, "studio")
    data = client_orders.read("studio")
    allowed = material.allowed(company.id, today_in(company))
    shown = sum(bool(job.get("may_post")) for job in data["past"]["jobs"])
    assert shown == 5
    assert [each.type for each in allowed] == ["order"] * shown
    assert all(each.client_work and each.may_post for each in allowed)
    # The client's name is never the title of the material
    names = {client["client"] for client in data["past"]["jobs"]}
    assert not any(name in material.title_of(each) for each in allowed for name in names)

    settings = social_settings.get_settings(company.id)
    assert settings["platforms"] == {"youtube": 2, "instagram": 4, "linkedin": 2}
    assert settings["goal"] == "new_clients" and len(settings["tags"]) == 8
    month = date(today_in(company).year, today_in(company).month, 1)
    slots = material.slots_of(settings, material.first_of_next(month), today_in(company))
    assert len(slots) == 8 and {slot.platform for slot in slots} == {
        "youtube", "instagram", "linkedin",
    }  # fmt: skip
    # Zoya and Nikhil are not there: the owner adds the team through its card
    roles = db.session.scalars(select(Member.role_key).where(Member.company_id == company.id))
    assert not {"social_manager", "post_writer"} & set(roles)
    assert _social_work(company.id) == 0


def test_candle_sample_has_photo_slots_and_products(ctx, owner_id, monkeypatch):
    def no_model(request, route):
        raise AssertionError("The sample may not call a model")

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(no_model))
    loaded = load_scenario(owner_id, "candle_studio", actor=Actor.system(), days=20, until=UNTIL)
    company_id = loaded.company.id
    spec, _ = load_spec("candle_studio")
    items = {
        item.name: item
        for item in db.session.scalars(select(Item).where(Item.company_id == company_id))
    }
    for product in spec.products:
        assert items[product.name].attributes[ABOUT] == product.about
    settings = social_settings.get_settings(company_id)
    assert settings["platforms"] == {"instagram": 8} and settings["goal"] == "sell_product"
    goal = next(each for each in spec.products if each.key == spec.social.goal_product)
    assert settings["goal_item_id"] == str(items[goal.name].id)
    slots = material.slots_of(settings, date(2026, 1, 1), UNTIL)
    assert len(slots) == 8 and {slot.platform for slot in slots} == {"instagram"}
    assert all("photo" in {each["kind"] for each in slot.takes} for slot in slots)
    pack = db.session.scalar(
        select(CompanyPack).where(
            CompanyPack.company_id == company_id, CompanyPack.pack_key == "social"
        )
    )
    assert pack.data_origin == "generated"
    assert _social_work(company_id) == 0


def test_sample_makes_no_model_call(app, ctx, owner_id, monkeypatch):
    """The settings and the work that may be posted are written with no model call; the studio's
    own orders of today ask the stand-in, as before, and nothing of the Posts page runs."""
    calls: list[int] = []

    def counted(request, route):
        calls.append(1)
        return None

    real = social_settings.sample_settings

    def settings_once(*args, **kwargs):
        before = FakeAdapter.script
        FakeAdapter.script = staticmethod(counted)  # type: ignore[assignment]
        try:
            return real(*args, **kwargs)
        finally:
            FakeAdapter.script = before  # type: ignore[assignment]

    monkeypatch.setattr(social_settings, "sample_settings", settings_once)
    company = make_orders_sample(owner_id, "studio")
    assert calls == []
    assert _social_work(company.id) == 0
    assert social_settings.get_settings(company.id) is not None


def test_made_up_product_photos(ctx, tmp_path):
    made = _script("make_product_photos").write(tmp_path / "photos")
    spec, _ = load_spec("candle_studio")
    assert len(made) == len(spec.products)
    for path in made:
        picture = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        assert picture.shape == (1350, 1080, 3), path.name
