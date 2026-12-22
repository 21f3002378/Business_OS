"""S41-09: the picture gate. Pictures go only to a service that can see them (never Gemini or LM
Studio), for a sample company, or a real one whose owner agreed to the text that names pictures
(D68, D166). Without that yes, code picks the picture and no model is asked."""

import json

import pytest
from pydantic import ValidationError

from app.cli.trial import ask_once
from app.core.history import Actor
from app.engine import gateway
from app.engine.abilities.pick_picture import NOT_ALLOWED, PickPictureSettings, run
from app.engine.catalog.paths import catalog_dir
from app.engine.gateway.adapters.claude import build_body
from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.routes import Provider, load_routes, routes_for
from app.engine.gateway.types import ModelRequest, Picture, UserPictures
from app.extensions import db
from app.models.company import Company
from app.services.accounts.agreement import agree, agreement_of
from app.services.company.hiring import who_hires
from conftest import make_company, make_user

ME = Actor(kind="user", id="1")
TERMS = {
    "version": 1,
    "service": "Helper",
    "company": "Helper Inc",
    "promises": ["It is deleted soon."],
    "links": [{"label": "Terms", "url": "https://example.com/terms"}],
}
PICTURES_LINE = ["Single pictures taken from your videos, to choose a thumbnail."]
GIVEN = {
    "pictures": [
        {"id": f"C{n}", "path": f"pictures/shorts_editor/p01_C{n}.jpg", "sharpness": n * 10}
        for n in (1, 2, 3)
    ],
    "texts": ["Grow tomatoes"],
}


@pytest.fixture
def use(app, tmp_path, monkeypatch):
    """The stand-in model as a service that asks the owner first, with the terms given."""

    def install(policy="owner_agrees", **changes):
        routes = json.loads((catalog_dir("models") / "fake_routes.json").read_text("utf-8"))
        routes["providers"]["fake"]["terms"] = TERMS | changes
        path = tmp_path / f"routes_{len(list(tmp_path.iterdir()))}.json"
        path.write_text(json.dumps(routes), "utf-8")
        monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(path))
        monkeypatch.setitem(app.config, "FAKE_DATA_POLICY", policy)

    install()
    return install


@pytest.fixture
def asked(monkeypatch) -> list:
    found = []

    def answer(request, route):
        found.append(request)
        return {"picture": "C1", "text": "T1", "why": "sharp"}

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
    return found


@pytest.fixture
def real(app, ctx, use):
    return make_company(app, make_user(app), template_key="service_firm", is_sample=False)


def pick(company_id):
    company = db.session.get(Company, company_id)
    done = ask_once(
        company,
        who_hires(company_id),
        lambda context: run(context, PickPictureSettings(rules="thumbnail"), GIVEN),
        title="Check",
        input={},
    )
    return done.found


def test_the_text_for_claude_names_pictures_and_only_claude_sees_them():
    models = catalog_dir("models")
    claude = load_routes(models / "claude_routes.json").providers["claude"]
    assert claude.sees_pictures and claude.terms.version == 2
    assert claude.terms.also_sends == PICTURES_LINE
    assert not load_routes(models / "routes.json").providers["gemini"].sees_pictures
    for provider in load_routes(models / "lm_studio_routes.json").providers.values():
        assert not provider.sees_pictures
    with pytest.raises(ValidationError, match="cannot send pictures"):
        Provider(adapter="gemini", sees_pictures=True)


def test_a_real_company_without_the_yes_to_pictures_sends_none_and_code_picks(real, use, asked):
    agree(real, 1, actor=ME)
    # A yes to a text without the line about pictures: words may go, pictures may not
    assert gateway.some_model_may_read(real, "standard")
    assert not gateway.some_model_may_see_pictures(real, "standard")
    result = pick(real)
    assert (result["by_model"], result["reason"], result["picture"]) == (False, NOT_ALLOWED, "C3")
    assert asked == []

    # The new text names pictures: the owner is asked again, and a yes opens it
    use(version=2, also_sends=PICTURES_LINE)
    assert agreement_of(real).terms.also_sends == PICTURES_LINE
    assert not agreement_of(real).agreed
    assert not gateway.some_model_may_see_pictures(real, "standard")
    agree(real, 2, actor=ME)
    assert gateway.some_model_may_see_pictures(real, "standard")
    result = pick(real)
    assert result["by_model"] and len(asked) == 1
    assert isinstance(asked[0].messages[0], UserPictures)


def test_the_setting_all_never_sends_a_real_company_s_pictures(real, use):
    use(policy="all", version=2, also_sends=PICTURES_LINE)
    assert gateway.some_model_may_read(real, "standard")
    assert not gateway.some_model_may_see_pictures(real, "standard")


def test_a_sample_company_may_send_pictures(app, ctx, use, asked):
    sample = make_company(app, make_user(app))
    assert gateway.some_model_may_see_pictures(sample, "standard")
    assert pick(sample)["by_model"]


def test_gemini_routes_never_get_pictures(app, ctx, monkeypatch):
    sample = make_company(app, make_user(app))
    for name in ("routes.json", "lm_studio_routes.json"):
        monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", str(catalog_dir("models") / name))
        assert not gateway.some_model_may_see_pictures(sample, "standard")
        assert not any(route.provider.sees_pictures for route in routes_for("standard"))


def test_claude_gets_image_blocks_and_the_record_keeps_only_the_labels(app, ctx, monkeypatch):
    claude_file = str(catalog_dir("models") / "claude_routes.json")
    monkeypatch.setitem(app.config, "MODEL_ROUTES_FILE", claude_file)
    claude = routes_for("standard")[0]
    message = UserPictures("Pick one.", (Picture("C1", "image/jpeg", b"\xff\xd8\xffabc"),))
    request = ModelRequest(tier="standard", system="s", messages=(message,))
    blocks = build_body(request, claude)["messages"][0]["content"]
    assert [each["type"] for each in blocks] == ["text", "text", "image"]
    assert blocks[1]["text"] == "C1:"
    assert blocks[2]["source"] == {"type": "base64", "media_type": "image/jpeg", "data": "/9j/YWJj"}
    brief = gateway._brief(request)
    assert brief["messages"] == [{"text": "Pick one.", "pictures": ["C1"]}]
    assert "/9j/" not in json.dumps(brief)
    assert gateway._characters(request) >= gateway.PICTURE_CHARACTERS


def test_the_agreement_page_shows_what_else_is_sent(owner_client, app, use, owner_id):
    use(version=2, also_sends=PICTURES_LINE)
    owned = make_company(app, owner_id, is_sample=False)
    shown = owner_client.get(f"/api/v1/companies/{owned}/ai-agreement").get_json()
    assert shown["terms"]["also_sends"] == PICTURES_LINE and shown["terms"]["version"] == 2
