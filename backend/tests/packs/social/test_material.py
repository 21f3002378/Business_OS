"""S46-04: what Zoya may use and the slots of the month, both by code; no model is called."""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta

import pytest
from social_data import (
    SETTINGS,
    final_cut,
    finished,
    media,
    pack,
    social_on,
    video_order,
    words_on,
)
from studio import USER

from app.core.errors import ValidationFailedError
from app.extensions import db
from app.models.history import AuditEntry, Event
from app.packs.client_work.enquiries import make_internal_order
from app.packs.inventory.items import create_item
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import create_sales_order
from app.packs.social import material
from app.packs.social import settings as social_settings
from app.packs.social.platforms import DAYS, platforms
from app.packs.video import posts_material as video_material
from conftest import csrf_headers, login, make_company, make_staff, make_user


def _keys(found) -> list[str]:
    return [each.key for each in found]


def test_client_work_is_material_only_after_may_post(studio):
    enquiry_id = finished(studio)
    everything = material.all_material(studio.company_id, studio.day)
    assert [(each.type, each.client_work, each.may_post) for each in everything] == [
        ("order", True, False)
    ]
    assert material.allowed(studio.company_id, studio.day) == []

    material.set_may_post(studio.company_id, enquiry_id, True, actor=USER)
    db.session.commit()
    assert _keys(material.allowed(studio.company_id, studio.day)) == [f"order:{enquiry_id}"]
    entry = db.session.scalars(
        db.select(AuditEntry).where(
            AuditEntry.company_id == studio.company_id, AuditEntry.action == material.MAY_POST_SET
        )
    ).one()
    assert entry.details == {"enquiry_id": str(enquiry_id), "value": True}

    # Off again at any time
    material.set_may_post(studio.company_id, enquiry_id, False, actor=USER)
    db.session.commit()
    assert material.allowed(studio.company_id, studio.day) == []
    # An order that is no order of this company is not found
    with pytest.raises(Exception, match="could not find|not found|no order"):
        material.set_may_post(studio.company_id, studio.company_id, True, actor=USER)


def test_internal_work_is_material_by_default(studio):
    pack(studio.company_id, "video")
    made = make_internal_order(studio.company_id, {"title": "Our studio tour"}, {"run_id": "r"})
    enquiry_id = uuid.UUID(made["enquiry_id"])
    final_cut(studio.company_id, enquiry_id, title="A walk through our studio")
    db.session.commit()

    found = material.allowed(studio.company_id, studio.day)
    assert [(each.key, each.client_work, each.title) for each in found] == [
        (f"order:{enquiry_id}", False, "A walk through our studio")
    ]
    assert found[0].kind == "video" and found[0].shape == "16:9" and found[0].file_ids
    material.set_may_post(studio.company_id, enquiry_id, False, actor=USER)
    db.session.commit()
    assert material.allowed(studio.company_id, studio.day) == []


def test_material_names_no_client_no_contact_and_no_amount(studio):
    social_on(studio.company_id)
    pack(studio.company_id, "video")
    linked = finished(studio, days_ago=5, link="https://example.com/green-leaf-cafe")
    filmed = finished(studio, days_ago=3)
    video_order(studio.company_id, filmed)
    # A title with the client's name in it is no title
    final_cut(studio.company_id, filmed, title="Green Leaf Cafe opening film")
    for enquiry_id in (linked, filmed):
        material.set_may_post(studio.company_id, enquiry_id, True, actor=USER)
    db.session.commit()

    given = material.month_given(studio.company_id, date(2027, 1, 1), studio.day)
    assert len(given["material"]) == 2
    for_the_model = json.dumps(
        {key: given[key] for key in ("goals", "facts", "slots", "material")}
    ).casefold()
    page = json.dumps(material.page_of(studio.company_id, studio.day)).casefold()
    for text in (for_the_model, page):
        for never in ("green leaf", "farah", "cafe", "12,000", "12000", "₹", "example.com"):
            assert never not in text, never
    lines = [each["text"] for each in given["material"]]
    assert any("delivered as a link" in line for line in lines)
    assert any("finished work" in line for line in lines)


def test_a_talk_can_give_clips_only_with_a_final_cut_and_words(studio):
    pack(studio.company_id, "video")
    talk = finished(studio)
    video_order(studio.company_id, talk)
    main = media(studio.company_id, talk, role="main")
    db.session.commit()
    assert not video_material.can_give_clips(studio.company_id, talk)

    final_cut(studio.company_id, talk)
    db.session.commit()
    assert not video_material.can_give_clips(studio.company_id, talk)

    words_on(studio.company_id, main)
    db.session.commit()
    assert video_material.can_give_clips(studio.company_id, talk)
    material.set_may_post(studio.company_id, talk, True, actor=USER)
    db.session.commit()
    (found,) = material.allowed(studio.company_id, studio.day)
    assert found.can_give_clips and "can give clips" in material.line_of(found, studio.day, [])

    # An order of short clips gives no clips of its own
    clips = finished(studio)
    video_order(studio.company_id, clips, kind="shorts")
    words_on(studio.company_id, media(studio.company_id, clips, role="main"))
    final_cut(studio.company_id, clips, size=(1080, 1920))
    db.session.commit()
    assert not video_material.can_give_clips(studio.company_id, clips)


def _photo(company_id, item_id):
    return media(
        company_id, item_id, role="other", kind="picture", owner_type="item", seconds=None,
        size=(1080, 1080),
    )  # fmt: skip


def test_a_product_without_photo_or_stock_is_left_out(shop):
    shop.stock(shop.candle, "12")
    _photo(shop.company_id, shop.candle)
    _photo(shop.company_id, shop.gift_box)  # a photo, but none in stock
    db.session.commit()
    plain = create_item(shop.company_id, kind="product", name="Tea light", unit="pcs", actor=USER)
    shop.stock(plain.id, "40")  # in stock, but no photo
    create_sales_order(
        shop.company_id,
        customer_id=shop.customer,
        channel="whatsapp",
        lines=[Line(shop.candle, 3)],
        on=date.today(),
        actor=USER,
    )
    db.session.commit()

    everything = {each.title: each for each in material.all_material(shop.company_id, date.today())}
    assert set(everything) == {"Rose candle", "Gift box", "Tea light"}
    (found,) = material.allowed(shop.company_id, date.today())
    assert found.title == "Rose candle" and found.shape == "1:1" and found.sold == 3
    line = material.line_of(found, date.today(), [])
    assert "3 sold in 30 days" in line and "₹" not in line and "450" not in line

    material.set_about(shop.company_id, shop.candle, "Poured by hand in small batches.", actor=USER)
    db.session.commit()
    (found,) = material.allowed(shop.company_id, date.today())
    assert found.about == "Poured by hand in small batches."
    with pytest.raises(ValidationFailedError):
        material.set_about(shop.company_id, shop.candle, "x" * 201, actor=USER)


def test_slots_fall_on_usual_days_and_not_before_the_day_after_tomorrow():
    settings = {"platforms": {"youtube": 2, "instagram": 4, "linkedin": 2}}
    month = date(2027, 1, 1)
    slots = material.slots_of(settings, month, today=date(2026, 12, 25))
    assert len(slots) == 8
    assert [each.id for each in slots] == [f"S{number}" for number in range(1, 9)]
    assert [each.day for each in slots] == sorted(each.day for each in slots)
    known = platforms()
    for slot in slots:
        assert DAYS[slot.day.weekday()] in known[slot.platform].usual_days
        assert slot.day.month == 1 and slot.at == known[slot.platform].usual_time
    assert sorted({each.platform for each in slots}) == ["instagram", "linkedin", "youtube"]

    # Planned late in the month: nothing before the day after tomorrow
    today = date(2027, 1, 20)
    late = material.slots_of(settings, month, today)
    assert late and all(each.day >= today + timedelta(days=2) for each in late)
    # At most 12 slots, whatever the owner chose
    many = {"platforms": {"youtube": 12, "instagram": 12, "linkedin": 12}}
    assert len(material.slots_of(many, month, date(2026, 12, 25))) == 12
    # A photo slot says what it takes in code's words
    instagram = next(each for each in slots if each.platform == "instagram")
    assert (
        material.takes_text(instagram)
        == "takes short clip (upright) or photo (square/tall/upright)"
    )


def test_settings_refuse_a_wrong_hashtag_and_a_promise_in_the_contact_line():
    def problems(**changes):
        with pytest.raises(ValidationFailedError) as raised:
            social_settings.check_settings(SETTINGS | changes)
        return {each["field"]: each["message"] for each in raised.value.fields}

    assert "tags" in problems(tags=["design"])
    assert "tags" in problems(tags=["#a"])
    assert "tags" in problems(tags=["#design", "#Design"])
    assert "tags" in problems(tags=[f"#tag{number}" for number in range(16)])
    assert "contact_line" in problems(contact_line="Guaranteed the best price in town.")
    assert "contact_line" in problems(contact_line="Call 12345 now.")
    assert "contact_line" in problems(contact_line="x" * 121)
    assert "platforms" in problems(platforms={"myspace": 2})
    assert "platforms" in problems(platforms={"instagram": 40})
    assert "goal" in problems(goal="get_rich")
    # Hindi hashtags and a real phone number are fine
    kept = social_settings.check_settings(
        SETTINGS | {"tags": ["#हस्तनिर्मित", "#design"], "contact_line": "Call 98765 43210."}
    )
    assert kept["tags"] == ["#हस्तनिर्मित", "#design"]
    assert list(kept["platforms"]) == ["youtube", "instagram", "linkedin"]


def test_no_settings_yet_says_choose_where_you_post_first(studio):
    social_on(studio.company_id, settings=None)
    with pytest.raises(Exception, match="Choose where you post first."):
        material.month_given(studio.company_id, date(2027, 1, 1), studio.day)


def test_the_studio_job_gives_eight_slots_on_three_platforms(studio):
    social_on(studio.company_id)
    enquiry_id = finished(studio)
    material.set_may_post(studio.company_id, enquiry_id, True, actor=USER)
    db.session.commit()

    def events():
        return db.session.scalar(
            db.select(db.func.count(Event.id)).where(Event.company_id == studio.company_id)
        )

    before = events()
    given = material.month_given(studio.company_id, date(2027, 1, 1), studio.day)
    assert events() == before
    assert len(given["slots"]) == 8
    assert {each["platform"] for each in given["slots"]} == {"youtube", "instagram", "linkedin"}
    assert [each["id"] for each in given["material"]] == ["M1"]
    assert given["goals"] == [{"id": "G1", "key": "show_work", "text": "Show finished work"}]
    assert given["code"]["material"]["M1"]["source"]["id"] == str(enquiry_id)


# --- Product photos -------------------------------------------------------------------------


def _start(client, company_id, item_id):
    return client.post(
        f"/api/v1/companies/{company_id}/media/uploads",
        json={"name": "candle.jpg", "size": 10, "owner_type": "item", "owner_id": str(item_id)},
        headers=csrf_headers(client),
    )


def test_item_photos_upload_only_for_a_product_of_this_company(app, client, owner_id):
    from shop import build_shop

    company_id = make_company(app, owner_id)
    other = make_company(app, owner_id, name="Second shop")
    with app.app_context():
        shop = build_shop(company_id)
        theirs = build_shop(other)
        db.session.commit()
    login(client)
    assert _start(client, company_id, shop.candle).status_code == 200
    # A material is no product, and another company's product is not found here
    assert _start(client, company_id, shop.wax).status_code == 404
    assert _start(client, company_id, theirs.candle).status_code == 404
    listed = client.get(
        f"/api/v1/companies/{company_id}/media/files?owner_type=item&owner_id={theirs.candle}",
        headers=csrf_headers(client),
    )
    assert listed.status_code == 404

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_staff(app, company_id)
    login(client, "staff@example.com")
    assert _start(client, company_id, shop.candle).status_code == 404

    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    make_user(app, "other@example.com")
    login(client, "other@example.com")
    assert _start(client, company_id, shop.candle).status_code == 404
