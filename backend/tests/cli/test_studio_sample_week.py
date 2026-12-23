"""S45-13: the sample studio has late work and a round beyond the quote this week, the weekly look
finds the social media team in it, and Vikram and Pooja join it. Making the sample asks no real
model and does not run the weekly look: the owner presses Look now (stand-in model only)."""

from __future__ import annotations

from sqlalchemy import select

from app.cli.demo import demo_fresh_command, make_orders_sample
from app.core.history import Actor
from app.engine.execution import execute_task
from app.engine.gateway import adapters
from app.extensions import db
from app.models.company import Company, Membership
from app.models.management import ManagementProposal
from app.models.org import Member
from app.models.work import RunStep, Task
from app.services.company import management, team_health
from app.workforce import management as weekly

STUDIO = "Frame Forward Studio (sample)"
SOCIAL_MEDIA = "Add the social media team"


def _signal(entries: list[dict], key: str) -> dict:
    return next(each for each in entries if each["key"] == key)


def _cards(company_id) -> list[ManagementProposal]:
    return list(
        db.session.scalars(
            select(ManagementProposal)
            .where(ManagementProposal.company_id == company_id)
            .execution_options(populate_existing=True)
        )
    )


def test_studio_sample_health_has_late_work_and_a_round_over(app, ctx, owner_id, sent_jobs):
    company = make_orders_sample(owner_id, "studio")
    week = team_health.week_signals(company.id)

    # Three pieces were handed in after their last day this week, by the editor in Projects
    late = _signal(week, "late_pieces")
    assert late["department_key"] == "service"
    assert 3 <= late["count"] <= late["of"]
    # One delivery went a round beyond the two rounds of its quote
    over = _signal(week, "rounds_over")
    assert over["count"] == 1 < over["of"]
    texts = [fact["text"] for fact in team_health.health_of_week(company.id)["facts"]]
    assert any("pieces of work were late this week" in text for text in texts)
    assert any("went beyond the rounds of changes" in text for text in texts)

    # Look now, with the stand-in model: the owner gets the card of the social media team
    sent_jobs.clear()
    lead, created = weekly.start_now(company.id, actor=Actor(kind="user", id=str(owner_id)))
    db.session.commit()
    assert created
    while sent_jobs:
        execute_task(sent_jobs.pop(0)[0])
    lead = db.session.get(Task, lead.id, populate_existing=True)
    assert lead.status == "done", lead.status_reason
    titles = {card.title for card in _cards(company.id) if card.state == "open"}
    assert SOCIAL_MEDIA in titles


def test_studio_sample_candidates_hold_the_social_media_team(app, ctx, owner_id):
    company = make_orders_sample(owner_id, "studio")
    health = team_health.health_of_week(company.id)
    numbers = team_health.numbers_of_week(company.id)
    facts = team_health.facts_of_week(numbers["facts"], health["facts"])
    found = management.candidates(company.id, facts, health["signals"])

    social = next(each for each in found if each.title == SOCIAL_MEDIA)
    assert social.kind == "add_team" and social.target == "social_media"
    cited = {fact["text"] for fact in facts if fact["id"] in social.facts}
    # Finished work is the rule; the missing department is shown as a reason too (found live)
    assert any(text.startswith("Orders finished in the last 90 days:") for text in cited)
    assert "The company has no Marketing department." in cited
    finished = _signal(team_health.week_signals(company.id), "finished_90d")
    assert finished["count"] > 4


def test_sample_makes_no_model_call(app, owner_id, monkeypatch):
    from conftest import OWNER_EMAIL as EMAIL

    real: list[str] = []
    for key in ("claude", "gemini", "lm_studio"):
        made = adapters._adapters[key]

        def refuse(self, request, route, *, seconds, key=key):
            real.append(key)
            raise AssertionError(f"The sample asked a real model ({key}).")

        monkeypatch.setattr(made, "answer", refuse)

    with app.app_context():
        done = app.test_cli_runner().invoke(demo_fresh_command, [EMAIL, "--template", "studio"])
        assert done.exit_code == 0, done.output
        assert real == []
        company = db.session.scalars(
            select(Company)
            .join(Membership, Membership.company_id == Company.id)
            .where(Membership.user_id == owner_id, Company.name == STUDIO)
        ).one()

        # Every call went to the stand-in, and none of them was the weekly look
        providers = set(
            db.session.scalars(
                select(RunStep.provider).where(
                    RunStep.company_id == company.id, RunStep.kind == "model"
                )
            )
        )
        assert providers <= {"fake"}
        kinds = set(db.session.scalars(select(Task.type).where(Task.company_id == company.id)))
        assert not kinds & {weekly.KEY, weekly.WORK, weekly.NUMBERS, weekly.HEALTH}
        assert _cards(company.id) == []
        # The look is there for the owner's press Look now
        assert weekly.has_weekly_look(company.id)

        # Vikram and Pooja work in the sample as AI employees, now that their exams are saved
        kinds_of = {
            member.title: member.kind
            for member in db.session.scalars(select(Member).where(Member.company_id == company.id))
        }
        assert kinds_of.get("Researcher") == "ai"
        assert kinds_of.get("HR manager") == "ai"
