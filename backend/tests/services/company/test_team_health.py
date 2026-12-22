"""S45-03: the week's numbers and the health of each team, by code. No model, no name, no amount."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime

from sqlalchemy import select, update
from studio import USER

import app as app_package
from app.core.history import Actor
from app.engine.gateway.adapters.fake import FakeAdapter
from app.extensions import db
from app.models.analysis import AnalysisResult
from app.models.company import CompanyPack
from app.models.credits import CreditEntry
from app.models.org import Department, Member
from app.models.work import Task
from app.packs.client_work import pieces
from app.packs.client_work.models import Delivery, JobPiece
from app.packs.video.models import VideoCut
from app.services.company import people, team_health, teams
from app.services.company.companies import get_company
from app.services.records import ledger
from app.services.work import credits, tasks
from conftest import make_company


def _department(company_id, key) -> Department:
    return db.session.scalar(
        select(Department).where(Department.company_id == company_id, Department.key == key)
    )


def _member(company_id, role) -> Member:
    return db.session.scalar(
        select(Member).where(Member.company_id == company_id, Member.role_key == role)
    )


def _needs_help(company_id, role):
    task, _ = tasks.create_task(
        company_id,
        type="cw.quote",
        title="A quote",
        member=_member(company_id, role),
        actor=Actor.system(),
    )
    db.session.execute(update(Task).where(Task.id == task.id).values(status="needs_help"))
    db.session.commit()


def _accepted_with_pieces(studio, due_days: list[date]):
    quote = studio.quote()
    studio.says(quote)
    editor = people.add_person(
        studio.company_id,
        name="Ravi Kumar",
        title="Editor",
        department_id=_department(studio.company_id, "service").id,
        reports_to_id=None,
        skills=[],
        actor=USER,
    )
    plan = pieces.save_plan(
        studio.company_id,
        quote.id,
        [pieces.Wanted(f"Piece {n}", 1) for n in range(len(due_days))],
        created_by="user:1",
        actor=USER,
    )
    for piece, day in zip(plan, due_days, strict=True):
        db.session.execute(
            update(JobPiece).where(JobPiece.id == piece.id).values(due_on=day, person_id=editor.id)
        )
    db.session.commit()
    return quote


def test_each_reader_counts_only_its_own_company(app, ctx, owner_id):
    mine = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    other = make_company(app, owner_id, name="Other firm", template_key="service_firm")
    _needs_help(mine, "sales_manager")
    _needs_help(mine, "finance_manager")

    found = {
        (each["key"], each["department_key"]): each["count"]
        for each in team_health.week_signals(mine)
    }
    assert found[("needs_help", "sales")] == 1 and found[("needs_help", "finance")] == 1
    assert not [each for each in team_health.week_signals(other) if each["key"] == "needs_help"]
    # Every reader ran, the packs' too: the client work reader counts the finished orders
    assert ("finished_90d", None) in found


def test_late_pieces_rounds_and_red_checks_become_facts_with_last_weeks_number(studio):
    # Studio's day is Monday 14 December: this week is 8 to 14, the week before 1 to 7
    quote = _accepted_with_pieces(
        studio, [date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12), date(2026, 12, 3)]
    )
    db.session.add(
        Delivery(
            company_id=studio.company_id,
            quote_id=quote.id,
            round=quote.rounds_included + 1,
            text="Here it is.",
            state="sent",
            sent_on=date(2026, 12, 12),
            data_origin="generated",
        )
    )
    db.session.add(
        CompanyPack(
            company_id=studio.company_id, pack_key="video", version=1, data_origin="generated"
        )
    )
    on = datetime(2026, 12, 12, 8, tzinfo=UTC)
    db.session.add(
        VideoCut(
            company_id=studio.company_id,
            enquiry_id=quote.enquiry_id,
            checks=[{"key": "loud", "ok": False, "reason": "Too loud."}],
            created_at=on,
            updated_at=on,
            data_origin="generated",
        )
    )
    db.session.commit()

    week = team_health.health_of_week(studio.company_id)
    texts = [fact["text"] for fact in week["facts"]]
    assert week["week_of"] == "2026-12-14"
    assert "Projects: 3 of 3 pieces of work were late this week (last week: 1)." in texts
    assert (
        "Projects: 1 of 1 deliveries went beyond the rounds of changes in the quote"
        " (last week: 0)." in texts
    )
    assert "Projects: 1 of 1 checked pieces had a check that failed this week (last week: 0)." in (
        texts
    )
    # What got worse comes first, and every fact has its number
    assert week["facts"][0]["rank"] == 0
    assert [fact["id"] for fact in week["facts"]] == [f"F{n}" for n in range(1, len(texts) + 1)]


def test_credits_against_the_team_plan_and_the_budget(app, ctx, owner_id):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    task, _ = tasks.create_task(
        company_id,
        type="cw.quote",
        title="A quote",
        member=_member(company_id, "sales_manager"),
        actor=Actor.system(),
    )
    wallet = credits.wallet_of(owner_id)
    db.session.add(
        CreditEntry(
            wallet_id=wallet.id, kind="booked", credits=-30, task_id=task.id, company_id=company_id
        )
    )
    company = get_company(company_id)
    company.settings = company.settings | {"budget": {"monthly_credits": 35}}
    db.session.commit()

    plan = teams.credits_a_month(company_id, "sales")
    texts = [fact["text"] for fact in team_health.health_of_week(company_id)["facts"]]
    assert f"Sales used 30 of about {plan} credits planned this month." in texts
    assert "The company used 30 of its budget of 35 credits this month." in texts
    budget = next(
        fact for fact in team_health.health_of_week(company_id)["facts"] if "budget" in fact["text"]
    )
    # 30 of 35 is near the end of the budget: it needs the owner
    assert budget["rank"] == 1


def test_facts_name_no_client_no_person_and_no_amount(app, studio, owner_id, monkeypatch):
    _accepted_with_pieces(studio, [date(2026, 12, 10), date(2026, 12, 3)])
    _needs_help(studio.company_id, "sales_manager")
    for day, amount in ((date(2026, 11, 24), 1_234_567), (date(2026, 12, 2), 2_345_678)):
        ledger.record_income(
            studio.company_id, amount, category="sales", on=day, description="Paid", actor=USER
        )
    db.session.commit()
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(_no_model))

    facts = (
        team_health.health_of_week(studio.company_id)["facts"]
        + team_health.numbers_of_week(studio.company_id)["facts"]
    )
    said = " ".join(fact["text"] for fact in facts)
    assert facts
    for name in ("Green Leaf", "Farah", "Ravi", "Kumar", "₹", "Rs"):
        assert name not in said
    for digits in ("12345", "12,345", "23456", "23,456", "1234567", "2345678"):
        assert digits not in said.replace(" ", "")
    assert not re.search(r"\d{4,}", said)


def _no_model(request, route):
    raise AssertionError("no model may be asked for the week's numbers")


def test_numbers_without_tara_run_the_weekly_analyses_by_code_and_call_no_model(
    app, ctx, owner_id, monkeypatch
):
    company_id = make_company(app, owner_id, name="Banyan Studio", template_key="service_firm")
    monkeypatch.setattr(FakeAdapter, "script", staticmethod(_no_model))
    assert team_health.numbers_of_week(company_id)["from"] == "code"

    db.session.add(
        AnalysisResult(
            company_id=company_id,
            question="How much money came in over the last 8 weeks?",
            asked_by="schedule",
            dataset="money",
            function="trend",
            state="answered",
            table_rows=[
                {"label": "30 Nov", "value": 40_000},
                {"label": "7 Dec", "value": 60_000},
                {"label": "14 Dec", "value": 1_000, "so_far": True},
            ],
            data_origin="generated",
        )
    )
    db.session.commit()
    week = team_health.numbers_of_week(company_id)
    assert week["from"] == "kept"
    assert [fact["text"] for fact in week["facts"]] == [
        "Money in last week was 50% more than the week before."
    ]
    assert week["facts"][0]["id"] == "F1"


def test_at_most_twelve_facts_worse_first(app):
    with app.app_context():
        facts = [
            {"team": "company", "signal": "x", "text": f"Fact {n}.", "rank": 3} for n in range(14)
        ]
        facts.append({"team": "sales", "signal": "y", "text": "Worse.", "rank": 0})
        facts.append({"team": "sales", "signal": "z", "text": "Owner.", "rank": 1})
        found = team_health.numbered(facts)
        assert len(found) == 12
        assert [each["text"] for each in found[:2]] == ["Worse.", "Owner."]
        assert [each["id"] for each in found] == [f"F{n}" for n in range(1, 13)]
        # Numbered again as one list when the numbers and the health come together
        both = team_health.facts_of_week(
            found[:3], [{"id": "F1", "team": "c", "signal": "s", "text": "T.", "rank": 0}]
        )
        assert [each["id"] for each in both] == ["F1", "F2", "F3", "F4"]
        assert both[0]["text"] == "Worse." and both[1]["text"] == "T."


def test_engine_and_services_import_no_pack():
    root = __import__("pathlib").Path(app_package.__file__).parent
    found = [
        f"{path.relative_to(root).as_posix()}: {line.strip()}"
        for folder in ("engine", "services", "core")
        for path in sorted((root / folder).rglob("*.py"))
        for line in path.read_text(encoding="utf-8").splitlines()
        if re.match(r"\s*(from|import) app\.packs\b", line)
    ]
    assert found == []
