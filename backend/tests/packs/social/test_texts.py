"""S46-08: Nikhil's texts of one post, through his event rule and the receiver ``social.texts``.
Code gives the facts, the platform's layout and never-say words and the owner's hashtags; the
stand-in model writes; code keeps the texts by label. No real model is called."""

from __future__ import annotations

import json
import uuid

import pytest
from social_data import a_plan, dispatch, final_cut, finished, pack, social_on, with_team
from studio import USER

from app.engine.gateway.adapters.fake import FakeAdapter
from app.engine.gateway.types import UserText
from app.extensions import db
from app.models.history import AuditEntry
from app.packs.inventory.models import Item
from app.packs.social import material, plans, texts, week
from app.packs.social.models import SocialPost

SETTINGS = {
    "platforms": {"youtube": 2, "instagram": 4},
    "goal": "show_work",
    "tags": ["#design", "#studio", "#branding"],
    "contact_line": "Write to us on our website.",
}


class Nikhil:
    """The stand-in writer: answers each ask with the next text of the list (the last again)."""

    def __init__(self, monkeypatch, *answers: str) -> None:
        self.answers = list(answers)
        self.asked: list[dict] = []
        monkeypatch.setattr(FakeAdapter, "script", staticmethod(self.answer))

    def answer(self, request, route):
        first = next(each for each in request.messages if isinstance(each, UserText))
        self.asked.append(json.loads(first.text.split("The facts:\n", 1)[1]))
        return {"text": self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]}


@pytest.fixture
def team(studio, monkeypatch):
    social_on(studio.company_id, SETTINGS)
    with_team(studio.company_id, monkeypatch)
    return studio


def _ask(studio, post: SocialPost) -> None:
    post = db.session.get(SocialPost, post.id)
    week.ask_texts(studio.company_id, post)
    db.session.commit()


def _post(post_id) -> SocialPost:
    db.session.expire_all()
    return db.session.get(SocialPost, post_id)


CLIP_ROW = {
    "platform": "instagram",
    "format": "clip",
    "material": {
        "kind": "clip",
        "title": "Three tips for a good logo",
        "about": "Keep it simple.",
        "text": "short clip, 'Three tips for a good logo'",
        "source": {"type": "clip", "id": str(uuid.uuid4()), "file_ids": [str(uuid.uuid4())]},
    },
}
VIDEO_ROW = {
    "platform": "youtube",
    "format": "video",
    "material": {
        "kind": "video",
        "title": "A talk about light",
        "about": "",
        "text": "video, 'A talk about light'",
        "source": {"type": "order", "id": str(uuid.uuid4()), "file_ids": [], "link": None},
    },
}
GOOD_CLIP = (
    "Caption: A short clip with three tips for a good logo. Keep it simple. "
    "Write to us on our website.\nHashtags: #design #branding #studio"
)
GOOD_VIDEO = (
    "Title: A talk about light\nDescription: Our new video is a talk about light. "
    "Write to us on our website.\nHashtags: #design #studio"
)


def test_texts_are_kept_within_the_platforms_limits(team, monkeypatch):
    nikhil = Nikhil(monkeypatch, GOOD_CLIP, GOOD_VIDEO)
    _, (clip, video) = a_plan(team.company_id, [CLIP_ROW, VIDEO_ROW])
    _ask(team, clip)
    dispatch(team)
    _ask(team, video)
    dispatch(team)

    clip, video = _post(clip.id), _post(video.id)
    assert clip.texts == {
        "Caption": "A short clip with three tips for a good logo. Keep it simple. "
        "Write to us on our website.",
        "Hashtags": "#design #branding #studio",
    }
    # The clip post has its file: ready; the video has neither file nor link: written
    assert (clip.state, clip.texts_plain) == ("ready", False)
    assert video.state == "written"
    # JSONB keeps no order: the page and the pack show the labels in the platform's order
    assert list(plans.post_out(video)["texts"]) == ["Title", "Description", "Hashtags"]
    given = nikhil.asked[0]
    assert [line["label"] for line in given["layout"]] == ["Caption", "Hashtags"]
    assert given["layout"][1]["copy_from"] == "tags" and "guaranteed" in given["never_say"]
    facts = given["facts"]
    assert facts["what"] == "short clip 'Three tips for a good logo'"
    assert facts["tags"] == "#design #studio #branding" and "label_lines" not in facts
    assert facts["platform"] == "Instagram" and facts["business"].startswith("Banyan Studio")
    entry = db.session.query(AuditEntry).filter_by(action=texts.READY).first()
    assert entry is not None and entry.details["state"] == "ready"


def test_a_hashtag_of_his_own_is_refused_then_codes_plain_text_stands(team, monkeypatch):
    own = GOOD_CLIP.replace("#branding", "#viral")
    nikhil = Nikhil(monkeypatch, own, own)
    _, (clip,) = a_plan(team.company_id, [CLIP_ROW])
    _ask(team, clip)
    dispatch(team)
    clip = _post(clip.id)
    assert len(nikhil.asked) == 2  # one call and its correction round
    assert clip.texts_plain is True and "#viral" not in json.dumps(clip.texts)
    assert clip.texts["Hashtags"] == "#design #studio #branding"
    assert clip.texts["Caption"].startswith("New short clip: Three tips for a good logo.")


def test_still_wrong_keeps_codes_plain_text(team, monkeypatch):
    Nikhil(monkeypatch, "Caption: Guaranteed the best in town!\nHashtags: #design")
    _, (video,) = a_plan(team.company_id, [VIDEO_ROW])
    _ask(team, video)
    dispatch(team)
    video = _post(video.id)
    assert video.texts_plain is True
    assert video.texts["Title"] == "A talk about light"
    assert "guaranteed" not in json.dumps(video.texts).casefold()


def test_a_skipped_post_keeps_no_text(team, monkeypatch):
    nikhil = Nikhil(monkeypatch, GOOD_CLIP)
    _, (clip,) = a_plan(team.company_id, [CLIP_ROW])
    _ask(team, clip)
    week.skip(team.company_id, clip.id, actor=USER)
    db.session.commit()
    dispatch(team)
    clip = _post(clip.id)
    assert clip.state == "skipped" and clip.texts == {} and nikhil.asked == []


def test_a_price_is_a_fact_only_when_the_owner_ticked_it(studio, monkeypatch):
    from app.packs.inventory.items import create_item

    pack(studio.company_id, "inventory")
    social_on(studio.company_id, SETTINGS)
    with_team(studio.company_id, monkeypatch)
    item = create_item(
        studio.company_id, kind="product", name="Gift box", unit="pcs", actor=USER,
        sale_price_minor=120000,
    )  # fmt: skip
    db.session.commit()
    row = {
        "material": {
            "kind": "photo",
            "title": "Gift box",
            "about": "Three pieces in a paper box.",
            "text": "photo, 'Gift box'",
            "source": {"type": "item", "id": str(item.id), "file_ids": [str(uuid.uuid4())]},
        }
    }
    _, (post,) = a_plan(studio.company_id, [row])
    assert "price" not in texts.given_for(studio.company_id, _post(post.id))["facts"]
    nikhil = Nikhil(
        monkeypatch,
        "Caption: A photo of our Gift box, three pieces in a paper box, for ₹1,200. "
        "Write to us on our website.\nHashtags: #design #studio #branding",
    )
    week.set_show_price(studio.company_id, post.id, True, actor=USER)
    db.session.commit()
    dispatch(studio)
    assert nikhil.asked[0]["facts"]["price"] == "₹1,200"
    post = _post(post.id)
    assert post.show_price and "₹1,200" in post.texts["Caption"] and not post.texts_plain
    # Only a product's post can show a price
    _, (video,) = a_plan(studio.company_id, [VIDEO_ROW])
    with pytest.raises(Exception, match="product"):
        week.set_show_price(studio.company_id, video.id, True, actor=USER)
    db.session.rollback()
    assert db.session.get(Item, item.id) is not None


def test_a_client_name_never_reaches_the_facts(team, monkeypatch):
    """Finished client work named after its client: the facts of its post do not name them."""
    enquiry_id = finished(team)
    final_cut(team.company_id, enquiry_id, title="Green Leaf Cafe opening film")
    pack(team.company_id, "video")
    material.set_may_post(team.company_id, enquiry_id, True, actor=USER)
    db.session.commit()
    (found,) = [
        each for each in material.allowed(team.company_id, team.day) if each.type == "order"
    ]
    row = {
        "platform": "youtube",
        "format": "video",
        "material": {
            "kind": found.kind,
            "title": material.title_of(found),
            "about": found.about,
            "text": "x",
            "source": found.source(),
        },
    }
    _, (post,) = a_plan(team.company_id, [row])
    facts = texts.given_for(team.company_id, _post(post.id))["facts"]
    assert "green leaf" not in json.dumps(facts).casefold()
    assert "cafe" not in json.dumps(facts).casefold()


def test_write_again_asks_once_while_he_is_at_it(team, monkeypatch):
    Nikhil(monkeypatch, GOOD_CLIP)
    _, (clip,) = a_plan(team.company_id, [CLIP_ROW])
    _ask(team, clip)
    dispatch(team)
    assert week.write_again(team.company_id, clip.id, actor=USER) is True
    db.session.commit()
    assert week.write_again(team.company_id, clip.id, actor=USER) is False
    db.session.commit()
    dispatch(team)
    clip = _post(clip.id)
    assert clip.attributes[week.WRITTEN] == 2 and clip.state == "ready"
