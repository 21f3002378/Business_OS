"""The monthly price check (S44-13): a card for each active service, the verdict by code,
Tara's reason checked like every answer, and no price changed without the owner's press."""

from datetime import timedelta

import pytest
from analysis_data import add_job, tara_passes_her_exam
from sqlalchemy import select
from studio import TODAY, USER

from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.analysis import AnalysisResult
from app.packs.client_work.models import PriceItem
from app.packs.client_work.prices import add_price_item, change_price_item
from app.services.company import posts
from app.services.work import tasks
from app.workforce.price_check import proposed_price

CARD_KEYS = {
    "price_item_id",
    "service",
    "unit",
    "price_minor",
    "jobs",
    "average_price_minor",
    "rounds",
    "days",
    "hours",
    "an_hour_minor",
    "verdict",
    "proposed_minor",
    "sentences",
    "plain",
}


@pytest.fixture(autouse=True)
def passed(monkeypatch):
    tara_passes_her_exam(monkeypatch)


def say(monkeypatch, sentences):
    """The stand-in model answers every reason with these sentences."""
    asked = []

    def answer(request, route):
        asked.append(request)
        return {"sentences": list(sentences)}

    monkeypatch.setattr(FakeAdapter, "script", staticmethod(answer))
    return asked


def run_check(company_id, owner_id):
    actor = Actor(kind="user", id=str(owner_id))
    member = posts.holder_of(company_id, "analyst") or posts.add_ai_post(
        company_id, "analyst", name=None, actor=actor
    )
    task, _ = tasks.create_task(
        company_id, type="an.price_check", title="Prices", member=member, actor=actor
    )
    db.session.commit()
    assert execute_task(task.id) == "done"
    db.session.expire_all()
    return tasks.get_task(company_id, task.id).result


def jobs(company_id, service, count, *, price, hours=None, rounds=1):
    for each in range(count):
        add_job(
            company_id,
            lines={service: (1, price)},
            asked=TODAY - timedelta(days=40 + each),
            delivered=TODAY - timedelta(days=30),
            rounds=rounds,
            hours=hours,
        )


def cards_of(result):
    return {card["service"]: card for card in result["cards"]}


def test_each_active_service_gets_a_card(studio, owner_id, monkeypatch):
    company_id = studio.company_id
    jobs(company_id, "Logo", 3, price=12_000_00, hours=10, rounds=2)
    jobs(company_id, "Website page", 3, price=7_000_00, hours=2)
    old = add_price_item(
        company_id, name="Old service", unit="each", price_minor=5_000_00, actor=USER
    )
    jobs(company_id, "Old service", 3, price=5_000_00, hours=1)
    change_price_item(company_id, old.id, actor=USER, status="archived")
    db.session.commit()
    say(monkeypatch, ["Across all of them together: ₹1,583 an hour."])

    result = run_check(company_id, owner_id)

    # Social media has no job, the old service is put away: no card for either
    found = cards_of(result)
    assert set(found) == {"Logo", "Website page"}
    assert set(result) >= {"period", "average_an_hour_minor", "cards", "note"}
    assert result["period"] == "last_90_days"
    assert all(set(card) == CARD_KEYS for card in result["cards"])
    logo = found["Logo"]
    assert logo["jobs"] == 3 and logo["average_price_minor"] == 12_000_00
    assert logo["hours"] == 30 and logo["an_hour_minor"] == 1_200_00 and logo["rounds"] == 2
    assert logo["price_item_id"] == str(studio.items["Logo"]) and logo["unit"] == "each"
    kept = db.session.scalars(select(AnalysisResult).order_by(AnalysisResult.seq)).all()
    assert len(kept) == 2
    assert {row.asked_by for row in kept} == {"schedule"}
    assert {row.function for row in kept} == {"earnings_an_hour"}
    assert {row.question for row in kept} == {
        "Why this verdict for Logo?",
        "Why this verdict for Website page?",
    }


def test_a_service_below_the_average_gets_a_raise_capped_and_rounded(studio, owner_id, monkeypatch):
    company_id = studio.company_id
    jobs(company_id, "Logo", 3, price=12_000_00, hours=10)
    jobs(company_id, "Website page", 3, price=7_000_00, hours=2)
    say(monkeypatch, ["Across all of them together: ₹1,583 an hour."])

    result = run_check(company_id, owner_id)

    # (3 × ₹12,000 + 3 × ₹7,000) ÷ (30 + 6) hours
    assert result["average_an_hour_minor"] == 1_583_33
    found = cards_of(result)
    logo, page = found["Logo"], found["Website page"]
    # ₹1,200 an hour is below 85% of the average: ₹15,833 would close the gap, 20% is the most
    assert logo["verdict"] == "raise" and logo["proposed_minor"] == 14_400_00
    assert page["verdict"] == "keep" and page["proposed_minor"] is None
    # Not capped: ₹7,450 × 890 ÷ 800 = ₹8,288.13, rounded to ₹100
    assert proposed_price(7_450_00, 800_00, 890_00) == 8_300_00
    # Rounded, never above the cap of ₹8,940
    assert proposed_price(7_450_00, 100_00, 1_000_00) == 8_900_00
    # A rise that rounds to nothing is no rise
    assert proposed_price(50_00, 80_00, 100_00) is None


def test_too_few_jobs_or_no_hours_is_not_enough(studio, owner_id, monkeypatch):
    company_id = studio.company_id
    jobs(company_id, "Logo", 2, price=12_000_00, hours=1)
    jobs(company_id, "Website page", 3, price=7_000_00)
    say(monkeypatch, ["Across all of them together: ₹12,000 an hour."])

    result = run_check(company_id, owner_id)

    found = cards_of(result)
    assert found["Logo"]["verdict"] == "not_enough" and found["Logo"]["jobs"] == 2
    assert found["Website page"]["verdict"] == "not_enough"
    assert found["Website page"]["an_hour_minor"] is None and found["Website page"]["hours"] is None
    assert all(card["proposed_minor"] is None for card in result["cards"])
    assert "3 records had no hours" in result["note"]


def test_the_reason_is_checked_and_falls_back_to_plain(studio, owner_id, monkeypatch):
    company_id = studio.company_id
    jobs(company_id, "Logo", 3, price=12_000_00, hours=10)
    jobs(company_id, "Website page", 3, price=7_000_00, hours=2)
    asked = say(monkeypatch, ["Across all of them together: ₹1,583 an hour."])

    good = cards_of(run_check(company_id, owner_id))

    assert good["Logo"]["plain"] is False
    assert good["Logo"]["sentences"] == ["Across all of them together: ₹1,583 an hour."]
    told = " ".join(request.messages[0].text for request in asked)
    assert "Why this verdict for Logo?" in told and "Green Leaf Cafe" not in told

    # A number that no fact line holds: one correction, then code's plain reason
    say(monkeypatch, ["Logo earns ₹99,999 an hour, so raise it."])
    plain = cards_of(run_check(company_id, owner_id))
    logo = plain["Logo"]
    assert logo["plain"] is True
    assert "₹99,999" not in " ".join(logo["sentences"])
    assert logo["sentences"][0].startswith("Logo earns ₹1,200 an hour")
    assert len(logo["sentences"]) <= 2


def test_nothing_changes_a_price_without_the_press(studio, owner_id, monkeypatch):
    company_id = studio.company_id
    jobs(company_id, "Logo", 3, price=12_000_00, hours=10)
    jobs(company_id, "Website page", 3, price=7_000_00, hours=2)
    say(monkeypatch, ["Across all of them together: ₹1,583 an hour."])

    def prices():
        rows = db.session.scalars(select(PriceItem).order_by(PriceItem.name)).all()
        return [(r.id, r.name, r.unit, r.price_minor, r.status, r.updated_at) for r in rows]

    before = prices()
    result = run_check(company_id, owner_id)
    assert cards_of(result)["Logo"]["verdict"] == "raise"
    assert prices() == before


def test_a_company_without_jobs_gets_a_plain_note(company_id, owner_id, monkeypatch):
    say(monkeypatch, ["x"])
    result = run_check(company_id, owner_id)
    assert result["cards"] == [] and result["note"]
    assert db.session.scalars(select(AnalysisResult)).all() == []
