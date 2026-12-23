"""S46-01: the social media team, version 2, is proposed again, also to a seller of products, and
Zoya leads its work without being somebody the owner asks."""

from __future__ import annotations

from datetime import timedelta

from studio import USER

from app.extensions import db
from app.packs.client_work.models import Delivery
from app.packs.inventory.orders import Line
from app.packs.inventory.sales import create_sales_order
from app.services.company import management, posts, team_health, teams
from app.services.company.companies import get_company, today_in
from app.services.work import tasks


def _finished(studio, count: int = 5) -> None:
    for _ in range(count):
        quote = studio.says(studio.quote())
        db.session.add(
            Delivery(
                company_id=studio.company_id,
                quote_id=quote.id,
                round=1,
                text="Here it is.",
                state="ok",
                sent_on=studio.day - timedelta(days=3),
                answered_on=studio.day - timedelta(days=2),
                data_origin="generated",
            )
        )
    db.session.commit()


def _cards(company_id) -> list[management.Candidate]:
    week = team_health.health_of_week(company_id)
    return management.candidates(company_id, week["facts"], week["signals"])


def _said(company_id, card) -> list[str]:
    week = team_health.health_of_week(company_id)
    said = {fact["id"]: fact["text"] for fact in week["facts"]}
    return sorted(said[key] for key in card.facts)


def test_a_company_that_set_up_version_one_gets_the_card_again(studio):
    _finished(studio)
    # Version 1: a marketing lead and a writer, both people; Marketing is there
    posts.mark_person(studio.company_id, "marketing_lead", name="Meera", actor=USER)
    posts.mark_person(studio.company_id, "social_writer", name="Ravi", actor=USER)
    db.session.commit()
    assert not teams.team_state(studio.company_id, "social_media").set_up

    social = [each for each in _cards(studio.company_id) if each.target == "social_media"]
    assert len(social) == 1
    assert social[0].about.startswith("An AI manager who plans the month's posts")
    assert _said(studio.company_id, social[0]) == ["Orders finished in the last 90 days: 5."]


def test_a_seller_of_products_gets_the_card(shop):
    today = today_in(get_company(shop.company_id))
    assert "social_media" not in {each.target for each in _cards(shop.company_id)}
    create_sales_order(
        shop.company_id,
        customer_id=shop.customer,
        channel="whatsapp",
        lines=[Line(shop.candle, 25)],
        on=today,
        actor=USER,
    )
    db.session.commit()

    found = _cards(shop.company_id)
    social = [each for each in found if each.target == "social_media"]
    # Two rules point to the team; the candidates keep one card for it
    assert len(social) == 1
    assert social[0].kind == "add_team"
    assert any("25" in line for line in _said(shop.company_id, social[0]))
    assert len({each.target for each in found}) == len(found)


def test_the_candidates_keep_one_card_per_target(studio, monkeypatch):
    _finished(studio)
    week = team_health.health_of_week(studio.company_id)
    # Both social rules hold: one card only
    real = management.rules

    def doubled():
        found = real()
        social = [each for each in found if each.kind == "add_team" and each.team == "social_media"]
        return [*found, *social]

    monkeypatch.setattr(management, "rules", doubled)
    found = management.candidates(studio.company_id, week["facts"], week["signals"])
    assert [each.target for each in found].count("social_media") == 1


def test_zoya_may_lead_the_teams_workflows_without_owner_contact(studio, monkeypatch):
    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    zoya = posts.add_ai_post(studio.company_id, "social_manager", name=None, actor=USER)
    db.session.commit()
    assert not zoya.owner_contact
    assert tasks.why_not(zoya, "social.lead") is None
    assert tasks.why_not(zoya, "ab.pick_posts.month") is None
    # Something not in her job is still refused
    assert tasks.why_not(zoya, "ab.write.post") is not None
